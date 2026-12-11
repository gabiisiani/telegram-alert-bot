"""Turns a user's message into a reply. Pure functions: easy to test and to extend for a client."""
from .checker import describe

MENU = [
    ("add", "New alert, e.g. /add AAPL above 200"),
    ("list", "Your alerts (tap to remove)"),
    ("count", "How many alerts you have"),
    ("remove", "Remove an alert by number"),
    ("price", "Current price, e.g. /price BTC-USD"),
    ("news", "Keyword news alerts: /news add Tesla"),
    ("help", "How to use this bot"),
]

HELP = """🔔 Price & news alert bot

Price alerts
/add AAPL above 200 – tell me when AAPL is at or above 200
/add BTC-USD below 40000 – crypto works too
/add TSLA move 5 – tell me when TSLA moves 5% in a day
Add the word repeat at the end to keep the alert after it fires.

/list – your alerts, with a button to remove each
/count – how many alerts you have
/remove 3 – remove alert number 3
/price NVDA – current price

News alerts
/news add Nvidia – new headlines mentioning Nvidia
/news list · /news remove 2"""

KINDS = {"above", "below", "move"}


class Reply:
    def __init__(self, text: str, buttons: list[list[tuple[str, str]]] | None = None):
        self.text, self.buttons = text, buttons

    def __repr__(self):
        return f"Reply({self.text!r})"


def _number(s: str) -> float | None:
    try:
        return float(s.replace(",", "").rstrip("%"))
    except ValueError:
        return None


def parse(text: str) -> tuple[str, list[str]]:
    parts = text.strip().split()
    if not parts or not parts[0].startswith("/"):
        return "", []
    return parts[0][1:].split("@")[0].lower(), parts[1:]


def handle(store, provider, chat_id: str, text: str) -> Reply | None:
    cmd, args = parse(text)
    if not cmd:
        return None

    if cmd in ("start", "help"):
        return Reply(HELP)

    if cmd == "add":
        repeat = bool(args) and args[-1].lower() == "repeat"
        if repeat:
            args = args[:-1]
        if len(args) != 3 or args[1].lower() not in KINDS or _number(args[2]) is None:
            return Reply("Format: /add SYMBOL above|below|move NUMBER [repeat]\nExample: /add AAPL above 200")
        symbol, kind, value = args[0].upper(), args[1].lower(), _number(args[2])
        if value <= 0:
            return Reply("The number must be above 0.")
        if not provider.quotes([symbol]):
            return Reply(f"I can't find a price for {symbol}. Stocks: AAPL. Crypto: BTC-USD.")
        alert_id = store.add_alert(chat_id, symbol, kind, value, repeat)
        return Reply(f"✅ Alert #{alert_id}: {symbol} {describe(kind, value)}"
                     + (" (repeats)" if repeat else " (one-time)"))

    if cmd == "count":
        n = len(store.alerts(chat_id))
        return Reply(f"You have {n} alert(s).")

    if cmd == "list":
        rows = store.alerts(chat_id)
        if not rows:
            return Reply("No alerts yet. Try /add AAPL above 200")
        lines = ["Your alerts:"] + [f"#{a['id']} {a['symbol']} {describe(a['kind'], a['value'])}"
                                    + (" 🔁" if a["repeat"] else "") for a in rows]
        buttons = [[(f"❌ Remove #{a['id']} {a['symbol']}", f"rm:{a['id']}")] for a in rows]
        return Reply("\n".join(lines), buttons)

    if cmd == "remove":
        if not args or not args[0].lstrip("#").isdigit():
            return Reply("Format: /remove 3   (numbers are in /list)")
        n = int(args[0].lstrip("#"))
        return Reply(f"🗑 Removed alert #{n}." if store.remove_alert(chat_id, n) else f"No alert #{n} in your list.")

    if cmd == "price":
        if not args:
            return Reply("Format: /price AAPL")
        q = provider.quotes([args[0].upper()]).get(args[0].upper())
        if not q:
            return Reply(f"No price for {args[0].upper()}.")
        ch = f" ({q.change_pct:+.2f}% today)" if q.change_pct is not None else ""
        return Reply(f"{args[0].upper()}: {q.price:,.2f}{ch}")

    if cmd == "news":
        sub = args[0].lower() if args else "list"
        if sub == "add" and len(args) > 1:
            kw = " ".join(args[1:])
            return Reply(f"📰 Watching news for “{kw}”." if store.add_news(chat_id, kw)
                         else f"Already watching “{kw}”.")
        if sub == "remove" and len(args) > 1 and args[1].lstrip("#").isdigit():
            n = int(args[1].lstrip("#"))
            return Reply("🗑 Removed." if store.remove_news(chat_id, n) else f"No keyword #{n}.")
        rows = store.news(chat_id)
        if not rows:
            return Reply("No news keywords yet. Try /news add Nvidia")
        return Reply("News keywords:\n" + "\n".join(f"#{r['id']} {r['keyword']}" for r in rows))

    return Reply("Unknown command. Send /help")


def handle_button(store, chat_id: str, data: str) -> str:
    """Inline button presses: 'rm:<id>' removes an alert."""
    if data.startswith("rm:") and data[3:].isdigit():
        n = int(data[3:])
        return f"🗑 Removed alert #{n}." if store.remove_alert(chat_id, n) else f"Alert #{n} was already removed."
    return "Unknown button."
