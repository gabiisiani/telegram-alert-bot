"""Checks every alert against fresh prices. One-shot alerts are deleted after firing;
repeat alerts fire at most once per cooldown."""
import time

from .i18n import in_gel, money, t


def triggered(kind: str, value: float, quote) -> bool:
    if kind == "above":
        return quote.price >= value
    if kind == "below":
        return quote.price <= value
    if kind == "move":
        return quote.change_pct is not None and abs(quote.change_pct) >= value
    return False


def describe(kind: str, value: float, lang: str = "en") -> str:
    return t(lang, kind, v=f"{value:g}" if kind == "move" else money(value))


def message(alert, quote, lang: str = "en", gel: float | None = None) -> str:
    sym, kind, value = alert["symbol"], alert["kind"], alert["value"]
    ch = t(lang, "today", pct=quote.change_pct) if quote.change_pct is not None else ""
    head = {"above": "🔺", "below": "🔻", "move": "⚡"}[kind]
    price = money(quote.price) + (f" (≈ {money(gel)} ₾)" if gel else "")
    return t(lang, "fired", head=head, sym=sym, price=price, ch=ch, desc=describe(kind, value, lang))


def run(store, provider, send, cooldown_minutes: int = 60, now: float | None = None) -> int:
    """Returns how many alerts fired. `send(chat_id, text)` delivers a message."""
    now = now or time.time()
    alerts = store.alerts()
    if not alerts:
        return 0
    quotes = provider.quotes([a["symbol"] for a in alerts])
    fx = _Cached(provider)                                  # one FX lookup per run, not per alert
    fired = 0
    for a in alerts:
        q = quotes.get(a["symbol"])
        if not q or not triggered(a["kind"], a["value"], q):
            continue
        if a["repeat"] and a["last_fired"] and now - a["last_fired"] < cooldown_minutes * 60:
            continue
        lang = store.lang(a["chat_id"]) or "en"
        gel = in_gel(a["symbol"], q.price, fx) if lang == "ka" else None
        send(a["chat_id"], message(a, q, lang, gel) + ("" if a["repeat"] else t(lang, "fired_once")))
        if a["repeat"]:
            store.mark_fired(a["id"], now)
        else:
            store.delete(a["id"])
        fired += 1
    return fired


class _Cached:
    def __init__(self, provider):
        self.provider, self.memo = provider, {}

    def quotes(self, symbols):
        missing = [s for s in symbols if s not in self.memo]
        if missing:
            got = self.provider.quotes(missing)
            self.memo.update({s: got.get(s) for s in missing})
        return {s: self.memo[s] for s in symbols if self.memo.get(s)}
