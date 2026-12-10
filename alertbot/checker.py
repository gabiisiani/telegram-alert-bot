"""Checks every alert against fresh prices. One-shot alerts are deleted after firing;
repeat alerts fire at most once per cooldown."""
import time


def triggered(kind: str, value: float, quote) -> bool:
    if kind == "above":
        return quote.price >= value
    if kind == "below":
        return quote.price <= value
    if kind == "move":
        return quote.change_pct is not None and abs(quote.change_pct) >= value
    return False


def describe(kind: str, value: float) -> str:
    return {"above": f"above {value:,.2f}", "below": f"below {value:,.2f}",
            "move": f"moves {value:g}% in a day"}[kind]


def message(alert, quote) -> str:
    sym, kind, value = alert["symbol"], alert["kind"], alert["value"]
    ch = f" ({quote.change_pct:+.2f}% today)" if quote.change_pct is not None else ""
    head = {"above": "🔺", "below": "🔻", "move": "⚡"}[kind]
    return f"{head} {sym} is {quote.price:,.2f}{ch}\nYour alert: {describe(kind, value)}"


def run(store, provider, send, cooldown_minutes: int = 60, now: float | None = None) -> int:
    """Returns how many alerts fired. `send(chat_id, text)` delivers a message."""
    now = now or time.time()
    alerts = store.alerts()
    if not alerts:
        return 0
    quotes = provider.quotes([a["symbol"] for a in alerts])
    fired = 0
    for a in alerts:
        q = quotes.get(a["symbol"])
        if not q or not triggered(a["kind"], a["value"], q):
            continue
        if a["repeat"] and a["last_fired"] and now - a["last_fired"] < cooldown_minutes * 60:
            continue
        send(a["chat_id"], message(a, q) + ("" if a["repeat"] else "\n(one-time alert, now removed)"))
        if a["repeat"]:
            store.mark_fired(a["id"], now)
        else:
            store.delete(a["id"])
        fired += 1
    return fired
