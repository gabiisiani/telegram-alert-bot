"""Main loop: answer commands, check prices every CHECK_INTERVAL, check news every NEWS_INTERVAL."""
import logging
import time

import requests

from . import checker, commands, digest, menu, news, webhook
from .config import Config, load
from .prices import default_provider
from .store import Store
from .telegram import Telegram

log = logging.getLogger("alertbot")


def process_update(u: dict, store, provider, tg, allowed: set[str], tz: str = "Asia/Tbilisi") -> None:
    if "callback_query" in u:
        cq = u["callback_query"]
        chat_id = str(cq["message"]["chat"]["id"])
        if allowed and chat_id not in allowed:
            return
        data = cq.get("data", "")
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
    chat_id = str(msg.get("chat", {}).get("id", ""))
    text = msg.get("text", "")
    if not chat_id or not text:
        return
    if allowed and chat_id not in allowed:
        log.info("ignored chat %s", chat_id)
        return
    if store.lang(chat_id) is None and (msg.get("from") or {}).get("language_code") == "ka":
        store.set_lang(chat_id, "ka")                       # Georgian Telegram app → Georgian replies
    _reply(tg, chat_id, commands.handle(store, provider, chat_id, text, tz=tz))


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
                    process_update(u, store, provider, tg, cfg.allowed_chats, cfg.timezone)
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
