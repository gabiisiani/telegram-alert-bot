"""Turns a user's message into a reply. Pure functions: easy to test and to extend for a client."""
import math
from datetime import datetime
from zoneinfo import ZoneInfo

from .checker import describe
from .i18n import LANGS, LARI_PAIRS, TEXT, in_gel, money, resolve, suggest, t

MENU = [
    ("menu", "Show the buttons"),
    ("add", "New alert, e.g. /add AAPL above 200"),
    ("list", "Your alerts (tap to remove)"),
    ("count", "How many alerts you have"),
    ("remove", "Remove an alert by number"),
    ("price", "Current price, e.g. /price BTC-USD"),
    ("news", "Keyword news alerts: /news add Tesla"),
    ("digest", "Morning summary: /digest on"),
    ("convert", "Currency calculator: /convert 50 eur"),
    ("whatif", "Time machine: /whatif bitcoin 2022 500"),
    ("feedback", "Tell the developer what to add"),
    ("lang", "Language: /lang ka · /lang en"),
    ("help", "How to use this bot"),
]

MENU_KA = [
    ("menu", "ღილაკების ჩვენება"),
    ("add", "ახალი შეტყობინება"),
    ("list", "შენი შეტყობინებები"),
    ("count", "რამდენი შეტყობინება გაქვს"),
    ("remove", "შეტყობინების წაშლა ნომრით"),
    ("price", "მიმდინარე ფასი ან კურსი"),
    ("news", "სიახლეები თემის მიხედვით"),
    ("digest", "დილის მიმოხილვა"),
    ("convert", "ვალუტის კალკულატორი: 50 ევრო"),
    ("whatif", "დროის მანქანა: წარსულის სიმულაცია"),
    ("feedback", "მომწერე, რა დავამატო"),
    ("lang", "ენა / Language"),
    ("help", "დახმარება"),
]

HELP = TEXT["help"]["en"]

KINDS = {"above", "below", "move"}


class Reply:
    def __init__(self, text: str, buttons: list[list[tuple[str, str]]] | None = None,
                 keyboard: list[list[str]] | None = None):
        self.text, self.buttons, self.keyboard = text, buttons, keyboard

    def __repr__(self):
        return f"Reply({self.text!r})"


def _number(s: str, decimal_comma: bool = False) -> float | None:
    """'40,000' → 40000, '2,80' → 2.8 (people in Georgia write decimals with a comma). '2,715' could be either:
    `decimal_comma` says it's 2.715, which is right for lari rates and percentages."""
    s = s.strip().strip("$₾% ").replace(" ", "")
    if 0 <= s.rfind(".") < s.find(","):                     # 1.000,50 → 1000,50
        s = s.replace(".", "")
        decimal_comma = True
    head, comma, tail = s.partition(",")
    if comma and "," not in tail and "." not in s and (decimal_comma or len(tail) != 3):
        s = f"{head}.{tail}"
    try:
        n = float(s.replace(",", ""))
    except ValueError:
        return None
    return n if math.isfinite(n) else None                  # float() also accepts "nan" and "inf"


# Georgian commands, in Georgian letters and in Latin letters (Telegram only highlights Latin ones)
COMMAND_ALIASES = {
    "ფასი": "price", "fasi": "price", "fase": "price",
    "დამატება": "add", "damateba": "add",
    "სია": "list", "sia": "list",
    "რაოდენობა": "count", "raodenoba": "count",
    "წაშლა": "remove", "washla": "remove", "tsashla": "remove",
    "სიახლეები": "news", "siakhleebi": "news",
    "ენა": "lang", "ena": "lang",
    "მიმოხილვა": "digest", "mimokhilva": "digest",
    "დროისმანქანა": "whatif",
    "გადაყვანა": "convert", "გადაცვლა": "convert", "kalkulatori": "convert", "კალკულატორი": "convert",
    "აზრი": "feedback", "uku": "feedback",
    "დახმარება": "help", "dakhmareba": "help",
    "მენიუ": "menu", "meniu": "menu",
}
# Georgian words allowed inside /add: /დამატება ბიტკოინი ქვემოთ 40000
WORD_ALIASES = {"ზემოთ": "above", "ზევით": "above", "ქვემოთ": "below", "მოძრაობა": "move",
                "ცვლილება": "move", "გამეორება": "repeat"}


def parse(text: str) -> tuple[str, list[str]]:
    parts = text.strip().split()
    if not parts or not parts[0].startswith("/"):
        return "", []
    cmd = parts[0][1:].split("@")[0].lower()
    return COMMAND_ALIASES.get(cmd, cmd), [WORD_ALIASES.get(a, a) for a in parts[1:]]


def _did_you_mean(lang: str, typed: str, make_command) -> Reply | None:
    """If `typed` looks like a typo of a known name, offer buttons that re-run the command with the fix."""
    names = suggest(typed)
    if not names:
        return None
    buttons = [[(n, "cmd:" + make_command(n))] for n in names if len(("cmd:" + make_command(n)).encode()) <= 64]
    return Reply(t(lang, "did_you_mean", q=typed), buttons) if buttons else None


def _known(provider, typed: str) -> bool:
    """True if the text is a name we know or a code with a price (so it's not a typo)."""
    from .i18n import ALIASES
    key = " ".join(typed.split()).lower()
    return key in ALIASES or bool(provider.quotes([typed.strip().upper()]))


def handle(store, provider, chat_id: str, text: str, default_lang: str = "en",
           tz: str = "Asia/Tbilisi", now: datetime | None = None) -> Reply | None:
    from . import menu

    cmd, args = parse(text)
    lang = store.lang(chat_id) or default_lang
    if not cmd:
        reply = menu.typed(store, provider, chat_id, text, lang)
        if reply is None and not str(chat_id).startswith("-"):     # "50 eur" typed on its own: convert it
            reply = _convert(provider, text, lang, quiet=True)
        return reply
    store.set_pending(chat_id, None)                        # a command ends any half-finished button step

    if cmd == "start" and not str(chat_id).startswith("-") and not store.lang_chosen(chat_id):
        return Reply(TEXT["choose_lang"]["ka"], [[("🇬🇪 ქართული", "cmd:/lang ka"), ("🇬🇧 English", "cmd:/lang en")]])
    if cmd in ("start", "menu"):
        return Reply(t(lang, "welcome"), keyboard=menu.keyboard(lang))
    if cmd == "help":
        return Reply(t(lang, "help"), keyboard=menu.keyboard(lang))
    if not args and cmd in ("add", "price", "digest", "news", "lang"):     # no details typed: show the buttons
        return menu.open_screen({"add": "new", "price": "rates"}.get(cmd, cmd), store, provider, chat_id, lang)

    if cmd == "lang":
        choice = args[0].lower() if args else ""
        if choice not in LANGS:
            return Reply(t(lang, "lang_format"))
        first = not store.lang_chosen(chat_id)
        store.set_lang(chat_id, choice, chosen=True)
        follow = t(choice, "welcome") if first else t(choice, "help")      # first pick: the short welcome
        return Reply(t(choice, "lang_set") + "\n\n" + follow, keyboard=menu.keyboard(choice))

    if cmd == "add":
        repeat = bool(args) and args[-1].lower() == "repeat"
        if repeat:
            args = args[:-1]
        if len(args) < 3 or args[-2].lower() not in KINDS or _number(args[-1]) is None:
            return Reply(t(lang, "add_format"))
        name = " ".join(args[:-2])                          # names can have spaces: საქართველოს ბანკი
        if not _known(provider, name):
            rest = " ".join(args[-2:]) + (" repeat" if repeat else "")
            dym = _did_you_mean(lang, name, lambda n: f"/add {n} {rest}")
            if dym:
                return dym
        symbol, kind, value = resolve(name, provider), args[-2].lower(), _number(args[-1])
        if symbol in LARI_PAIRS or kind == "move":
            value = _number(args[-1], decimal_comma=True)
        if value <= 0:
            return Reply(t(lang, "positive"))
        q = provider.quotes([symbol]).get(symbol)
        if not q:
            return Reply(t(lang, "no_symbol", sym=symbol))
        return menu.added_reply(store, chat_id, symbol, kind, value, repeat, q.price, lang)

    if cmd == "digest":
        import re

        from . import digest
        sub = args[0].lower()

        def start_digest(hhmm: str) -> None:                # time already passed today → first one tomorrow
            local = now or datetime.now(ZoneInfo(tz))
            passed = hhmm <= local.strftime("%H:%M")
            store.set_digest(chat_id, hhmm, last=local.strftime("%Y-%m-%d") if passed else None)

        if sub in ("on", "ჩართვა"):
            hhmm = store.digest_time(chat_id)
            if not hhmm:                                    # already on: keep the time they chose
                hhmm = "09:00"
                start_digest(hhmm)
            return Reply(t(lang, "digest_on", time=hhmm))
        if re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", sub):
            hhmm = sub.zfill(5)
            start_digest(hhmm)
            return Reply(t(lang, "digest_on", time=hhmm))
        if sub in ("off", "გამორთვა"):
            store.set_digest(chat_id, None)
            return Reply(t(lang, "digest_off"))
        if sub in ("now", "ახლა"):
            return Reply(digest.build(store, provider, chat_id) or t(lang, "digest_empty"))
        return Reply(t(lang, "digest_format"))

    if cmd == "count":
        return Reply(t(lang, "count", n=len(store.alerts(chat_id))))

    if cmd == "list":
        rows = store.alerts(chat_id)
        if not rows:
            return Reply(t(lang, "list_empty"))
        lines = [t(lang, "list_head")] + [f"#{a['id']} {a['symbol']} {describe(a['kind'], a['value'], lang, a['symbol'])}"
                                          + (" 🔁" if a["repeat"] else "") for a in rows]
        buttons = [[(t(lang, "remove_btn", id=a["id"], sym=a["symbol"]), f"rm:{a['id']}")] for a in rows]
        return Reply("\n".join(lines), buttons)

    if cmd == "remove":
        if not args or not args[0].lstrip("#").isdigit():
            return Reply(t(lang, "remove_format"))
        n = int(args[0].lstrip("#"))
        return Reply(t(lang, "removed" if store.remove_alert(chat_id, n) else "not_found", n=n))

    if cmd == "convert":
        return _convert(provider, " ".join(args), lang) if args else Reply(t(lang, "convert_format"))

    if cmd == "whatif":
        from . import whatif
        from .i18n import ALIASES
        parsed = whatif.parse(args)
        if not parsed:
            return Reply(t(lang, "whatif_format"))
        typed, start, amount, monthly = parsed
        if not _known(provider, typed):
            dym = _did_you_mean(lang, typed, lambda n: f"/whatif {n} {' '.join(args[-2:] if monthly else args[-3:])}")
            if dym:
                return dym
        sym = resolve(typed, provider)
        if sym in menu.QUICK:
            shown = menu.QUICK[sym][1][lang]
        elif typed.lower() in ALIASES:
            shown = typed if not typed.isascii() else typed.title()
        else:
            shown = sym
        from .i18n import share_button
        text = whatif.run(provider, typed, sym, start, amount, monthly, lang, shown)
        btn = share_button(text, lang) if text.startswith("🕰") and "\n\n" in text else None
        return Reply(text, [btn] if btn else None)

    if cmd == "price":
        typed = " ".join(args)
        if not _known(provider, typed):
            dym = _did_you_mean(lang, typed, lambda n: f"/price {n}")
            if dym:
                return dym
        sym = resolve(typed, provider)
        q = provider.quotes([sym]).get(sym)
        if not q:
            return Reply(t(lang, "no_price", sym=sym))
        ch = t(lang, "today", pct=q.change_pct) if q.change_pct is not None else ""
        if sym in LARI_PAIRS:
            cur, name = LARI_PAIRS[sym]
            return Reply(t(lang, "lari_rate", sym=sym, name=name, cur=cur, rate=money(q.price, sym), ch=ch))
        gel = in_gel(sym, q.price, provider) if lang == "ka" else None
        return Reply(f"{sym}: {money(q.price)}{ch}" + (f"\n≈ {money(gel)} ₾" if gel else ""))

    if cmd == "news":
        sub = args[0].lower()
        if sub == "add" and len(args) > 1:
            return add_news_topics(store, chat_id, " ".join(args[1:]), lang)
        if sub == "remove" and len(args) > 1:
            if args[1].lstrip("#").isdigit():
                n = int(args[1].lstrip("#"))
            else:                                           # /news remove nvidia: by name, not only by number
                want = " ".join(args[2 - 1:]).lower()
                n = next((r["id"] for r in store.news(chat_id) if r["keyword"].lower() == want), 0)
            return Reply(t(lang, "news_removed" if n and store.remove_news(chat_id, n) else "news_missing",
                           n=n or " ".join(args[1:])))
        if sub in ("now", "ახლა") and len(args) > 1 or sub not in ("list", "add", "remove", "now", "ახლა"):
            return _news_now(" ".join(args[1:] if sub in ("now", "ახლა") else args), lang)
        rows = store.news(chat_id)
        if not rows:
            return Reply(t(lang, "news_empty"))
        return Reply(t(lang, "news_head") + "\n" + "\n".join(f"#{r['id']} {r['keyword']}" for r in rows))

    return Reply(t(lang, "unknown"))


def _convert(provider, text: str, lang: str, quiet: bool = False) -> Reply | None:
    from . import convert
    parsed = convert.parse(text)
    if not parsed:
        return None if quiet else Reply(t(lang, "convert_format"))
    answer = convert.run(provider, *parsed, lang)
    return Reply(answer or t(lang, "rates_down"))


def add_news_topics(store, chat_id: str, text: str, lang: str) -> Reply:
    """/news add nvidia, bitcoin, gold: commas (or new lines) add several topics at once."""
    import re as _re
    kws = [k.strip() for k in _re.split(r"[,;\n،]+", text) if k.strip()]
    if len(kws) <= 1:
        kw = kws[0] if kws else text.strip()
        return Reply(t(lang, "news_added" if store.add_news(chat_id, kw) else "news_dup", kw=kw))
    added, dup = [], []
    for kw in kws:
        (added if store.add_news(chat_id, kw) else dup).append(kw)
    lines = []
    if added:
        lines.append(t(lang, "news_added_many", kws=", ".join(added)))
    if dup:
        lines.append(t(lang, "news_dup_many", kws=", ".join(dup)))
    return Reply("\n".join(lines))


def _news_now(topic: str, lang: str, fetch_fn=None) -> Reply:
    """The latest headlines on a topic, right now: /news oil or /news now anthropic."""
    from . import news
    try:
        items = (fetch_fn or news.fetch)(topic, lang, 5)
    except Exception as e:
        print(f"[warn] news now failed for {topic}: {e}")
        return Reply(t(lang, "news_now_err"))
    topic = news.clean(topic)
    if not items:
        return Reply(t(lang, "news_now_none", kw=topic))
    lines, links = [t(lang, "news_now_head", kw=topic)], []
    for i, it in enumerate(items, 1):
        title, source = news.split_source(it["title"], it.get("source", ""))
        from .i18n import ago
        lines.append(f"\n{i}. {title}" + (f" — {source}" if source else "") + ago(it.get("published"), lang))
        if it.get("link", "").startswith("http"):
            links.append((f"{i} ↗", it["link"]))
    lines.append("\n" + t(lang, "news_now_tip", kw=topic))
    return Reply("\n".join(lines), [links] if links else None)


def handle_button(store, chat_id: str, data: str) -> str:
    """Inline button presses: 'rm:<id>' removes an alert."""
    lang = store.lang(chat_id) or "en"
    if data.startswith("rm:") and data[3:].isdigit():
        n = int(data[3:])
        return t(lang, "removed" if store.remove_alert(chat_id, n) else "already_removed", n=n)
    return "Unknown button."
