"""Main loop: answer commands, check prices every CHECK_INTERVAL, check news every NEWS_INTERVAL."""
import logging
import time

import requests

from . import checker, commands, digest, menu, news, webhook
from .config import Config, load
from .prices import default_provider
from .store import Store
from .i18n import t
from .telegram import Telegram

log = logging.getLogger("alertbot")


GROUP_KINDS = ("group", "supergroup")
# In groups anyone may read; changing alerts or settings is for admins
READ_ONLY = {"price", "convert", "list", "count", "help", "start", "menu", "id", "stats", "whatif", "feedback"}


def _is_admin(tg, chat: dict, user: dict) -> bool:
    try:
        return tg.is_admin(chat["id"], user.get("id"))
    except Exception as e:                                   # can't check: play safe
        log.warning("admin check failed in %s: %s", chat.get("id"), e)
        return False


def _added_to_group(u: dict, store, tg, default_lang: str = "en") -> None:
    """The bot was just added to a group: say hello and explain how admins set it up."""
    m = u["my_chat_member"]
    chat, new = m.get("chat", {}), (m.get("new_chat_member") or {}).get("status")
    if chat.get("type") not in GROUP_KINDS or new not in ("member", "administrator"):
        return
    chat_id = str(chat["id"])
    if store.lang(chat_id) is None:
        ka = (m.get("from") or {}).get("language_code") == "ka" or default_lang == "ka"
        store.set_lang(chat_id, "ka" if ka else "en")
    store.touch(chat_id, chat["type"], chat.get("title", ""))
    tg.send(chat_id, t(store.lang(chat_id) or "en", "group_welcome"))


def process_update(u: dict, store, provider, tg, allowed: set[str], tz: str = "Asia/Tbilisi",
                   owners: set[str] = frozenset(), default_lang: str = "en") -> None:
    if "my_chat_member" in u:
        if not allowed or str(u["my_chat_member"].get("chat", {}).get("id")) in allowed:
            _added_to_group(u, store, tg, default_lang)
        return
    if "callback_query" in u:
        cq = u["callback_query"]
        chat = cq["message"]["chat"]
        chat_id = str(chat["id"])
        if allowed and chat_id not in allowed:
            return
        data = cq.get("data", "")
        store.touch(chat_id, chat.get("type", "private"), chat.get("title", ""))
        reading = data == "x" or data.startswith("cmd:/price")
        if chat.get("type") in GROUP_KINDS and not reading and not _is_admin(tg, chat, cq.get("from") or {}):
            tg.answer_callback(cq["id"], t(store.lang(chat_id) or "en", "admins_only")[:190])
            return
        if data.startswith("cmd:"):                          # "Did you mean…" button: run the corrected command
            tg.answer_callback(cq["id"])
            _reply(tg, chat_id, commands.handle(store, provider, chat_id, data[4:], tz=tz))
            return
        if not data.startswith("rm:"):                      # menu buttons
            tg.answer_callback(cq["id"])
            _reply(tg, chat_id, menu.tap(store, provider, chat_id, data))
            return
        result = commands.handle_button(store, chat_id, data)
        tg.answer_callback(cq["id"], result)
        tg.send(chat_id, result)
        return

    msg = u.get("message") or {}
    chat = msg.get("chat", {})
    chat_id = str(chat.get("id", ""))
    text = msg.get("text", "")
    if not chat_id or not text:
        return
    if allowed and chat_id not in allowed:
        log.info("ignored chat %s", chat_id)
        return
    kind = chat.get("type", "private")
    if store.lang(chat_id) is None:                         # first contact: Georgian app or DEFAULT_LANG=ka → Georgian
        ka = (msg.get("from") or {}).get("language_code") == "ka" or default_lang == "ka"
        store.set_lang(chat_id, "ka" if ka else "en")
    store.touch(chat_id, kind, chat.get("title", ""))       # after the language check: touch creates the row
    lang = store.lang(chat_id) or "en"
    cmd, args = commands.parse(text)
    if cmd == "id":
        tg.send(chat_id, t(lang, "your_id", id=chat_id))
        return
    if cmd == "feedback":
        note = text.split(None, 1)[1].strip() if len(text.split(None, 1)) > 1 else ""
        if not note:
            tg.send(chat_id, t(lang, "feedback_format"))
            return
        who = (msg.get("from") or {})
        label = chat.get("title") or (("@" + who["username"]) if who.get("username") else who.get("first_name", ""))
        for o in owners:
            try:
                tg.send(o, f"💬 Feedback from {label} ({chat_id}):\n{note[:3500]}")
            except Exception as e:
                log.warning("feedback to %s failed: %s", o, e)
        log.info("feedback from %s: %s", chat_id, note[:200])
        tg.send(chat_id, t(lang, "feedback_thanks"))
        return
    if cmd == "stats":
        if chat_id in owners:
            tg.send(chat_id, stats_text(store))
        return                                              # strangers get no answer: /stats isn't advertised
    if kind in GROUP_KINDS:
        if not cmd:
            return                                          # ordinary group chat isn't for the bot
        changes = cmd not in READ_ONLY and not (cmd == "news" and (not args or args[0].lower() == "list"))
        if changes and not _is_admin(tg, chat, msg.get("from") or {}):
            tg.send(chat_id, t(lang, "admins_only"))
            return
    _reply(tg, chat_id, commands.handle(store, provider, chat_id, text, tz=tz))


def stats_text(store, now: float | None = None) -> str:
    s = store.stats(now)
    top = ", ".join(f"{sym} ({n})" for sym, n in s["top"]) or "–"
    groups = "\n".join(f"  • {g}" for g in s["group_list"])
    return (f"📊 Bot stats\n\n"
            f"Chats: {s['chats']} ({s['private']} people, {s['groups']} groups)\n"
            f"New this week: {s['new_week']}\n"
            f"Active today: {s['active_day']} · this week: {s['active_week']}\n"
            f"Georgian: {s['georgian']}\n\n"
            f"Alerts: {s['alerts']} from {s['with_alerts']} chats\n"
            f"Morning digest on: {s['digest']}\n"
            f"News keywords: {s['news']}\n"
            f"Top symbols: {top}"
            + (f"\n\nGroups:\n{groups}" if groups else ""))


def _reply(tg, chat_id: str, reply) -> None:
    if not reply:
        return
    if reply.keyboard and not chat_id.startswith("-"):      # the menu keyboard is for private chats, not groups
        tg.send(chat_id, reply.text, reply.buttons, keyboard=reply.keyboard)
    else:
        tg.send(chat_id, reply.text, reply.buttons)


def deliver(tg, chat_id, text, buttons=None) -> bool:
    """False = not delivered but worth trying again later (network down, rate limit, server error).
    Permanent refusals (400, or 403 when the user blocked the bot) return True: retrying can't help."""
    try:
        tg.send(chat_id, text, buttons)
    except Exception as e:
        log.warning("send to %s failed: %s", chat_id, e)
        return getattr(getattr(e, "response", None), "status_code", None) in (400, 403)
    return True


def run(cfg: Config, provider=None) -> None:
    store, provider, tg = Store(cfg.db_path), provider or default_provider(cfg.alpaca_key, cfg.alpaca_secret, cfg.use_yahoo), Telegram(cfg.token)
    try:                                                    # for 📤 Share links: t.me/<username>
        from .i18n import BOT
        BOT["username"] = (tg.call("getMe") or {}).get("username", "")
    except requests.RequestException as e:
        log.warning("couldn't read the bot's username, sharing off: %s", e)
    tg.set_commands(commands.MENU)
    try:
        tg.set_commands(commands.MENU_KA, lang="ka")
    except requests.RequestException as e:                  # only the translated `/` menu: not worth stopping for
        log.warning("Georgian command menu not set: %s", e)
    log.info("Bot running. Send /help in Telegram. Ctrl+C to stop.")
    offset, next_price, next_news = None, 0.0, 0.0

    def send(chat_id, text, buttons=None):
        return deliver(tg, chat_id, text, buttons)

    if cfg.webhook_port:
        if not cfg.webhook_chats:
            raise SystemExit("Set WEBHOOK_CHAT_IDS in .env: the chat or channel IDs that receive webhook alerts.")
        webhook.start(cfg.webhook_port, cfg.webhook_secret,
                      lambda text: [send(c, text) for c in cfg.webhook_chats])
        log.info("Webhook listening on port %d at /tv/<secret>", cfg.webhook_port)

    while True:
        try:
            for u in tg.updates(offset, timeout=20):
                offset = u["update_id"] + 1
                try:
                    process_update(u, store, provider, tg, cfg.allowed_chats, cfg.timezone, cfg.owners, cfg.default_lang)
                except Exception as e:
                    log.exception("update failed: %s", e)
        except requests.RequestException as e:  # network or Telegram errors only; real bugs should crash loudly
            status = getattr(getattr(e, "response", None), "status_code", None)
            if status == 401:
                raise SystemExit("Telegram rejected TELEGRAM_BOT_TOKEN (401). Check .env.")
            log.warning("Telegram unreachable (%s), retrying in 15 s", status or e.__class__.__name__)
            time.sleep(15)

        now = time.time()
        if now >= next_price:
            n = checker.run(store, provider, send, cfg.cooldown_minutes, why=news.why, tz=cfg.timezone)
            if n:
                log.info("%d alert(s) fired", n)
            next_price = now + cfg.check_interval
        try:
            digest.run(store, provider, send, cfg.timezone, headline=news.why)
        except Exception as e:
            log.warning("digest failed: %s", e)
        if now >= next_news:
            news.run(store, send)
            next_news = now + cfg.news_interval


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run(load())
