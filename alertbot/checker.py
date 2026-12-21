"""Checks every alert against fresh prices. One-shot alerts are deleted after firing;
repeat alerts fire at most once per cooldown."""
import time

from .i18n import LARI_PAIRS, clock, in_gel, money, share_button, t


def triggered(kind: str, value: float, quote) -> bool:
    if kind == "above":
        return quote.price >= value
    if kind == "below":
        return quote.price <= value
    if kind == "move":
        return quote.change_pct is not None and abs(quote.change_pct) >= value
    return False


def describe(kind: str, value: float, lang: str = "en", symbol: str = "") -> str:
    return t(lang, kind, v=f"{value:g}" if kind == "move" else money(value, symbol))


def message(alert, quote, lang: str = "en", gel: float | None = None, now: float | None = None,
            tz: str = "Asia/Tbilisi") -> str:
    """'🔻 AAPL fell from 150.00 to 140.00 (-6.67%)' counted from when the alert was set
    (or last fired, for repeats). Falls back to today's change if the start price is unknown."""
    sym, kind, value = alert["symbol"], alert["kind"], alert["value"]
    keys = alert.keys() if hasattr(alert, "keys") else alert
    ref = alert["ref_price"] if "ref_price" in keys else None
    lari = f" (≈ {money(gel)} ₾)" if gel else ""
    if ref and kind != "move" and abs(quote.price / ref - 1) >= 0.0001:   # an actual move since it was set
        pct = (quote.price / ref - 1) * 100
        head = t(lang, "fell" if quote.price < ref else "rose", sym=sym, old=money(ref, sym),
                 new=money(quote.price, sym), pct=pct) + (f"\n≈ {money(gel)} ₾" if gel else "")
        start = alert["last_fired"] if alert["last_fired"] else alert["created"]
        when = "\n" + t(lang, "since", then=clock(start, tz, now), now=clock(now or time.time(), tz, now)) if start else ""
        return f"{head}{when}\n" + t(lang, "fired", head="", sym="", price="", ch="", desc=describe(kind, value, lang, sym)
                                       ).split("\n", 1)[1]
    ch = t(lang, "today", pct=quote.change_pct) if quote.change_pct is not None else ""
    head = {"above": "🔺", "below": "🔻", "move": "⚡"}[kind]
    return t(lang, "fired", head=head, sym=sym, price=money(quote.price, sym) + lari, ch=ch,
             desc=describe(kind, value, lang, sym))


def run(store, provider, send, cooldown_minutes: int = 60, now: float | None = None,
        why=None, tz: str = "Asia/Tbilisi") -> int:
    """Returns how many alerts fired. `send(chat_id, text[, buttons])` delivers a message;
    if it returns False the alert is kept and tried again on the next check.
    `why(symbol, lang)` may return the latest headline {title, source, link} to explain the move."""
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
        if a["repeat"] and a["last_fired"] and a["symbol"] in LARI_PAIRS and a["ref_price"] == q.price:
            continue                                        # official rate unchanged since the last message
        lang = store.lang(a["chat_id"]) or "en"
        gel = in_gel(a["symbol"], q.price, fx) if lang == "ka" else None
        text = message(a, q, lang, gel, now, tz) + ("" if a["repeat"] else t(lang, "fired_once"))
        story = None
        if why and a["symbol"] not in LARI_PAIRS:          # "dollar stock" finds unrelated news
            try:
                story = why(a["symbol"], lang)
            except Exception as e:
                print(f"[warn] no headline for {a['symbol']}: {e}")
        share = share_button(text.split("\nშენი პირობა")[0].split("\nYour alert")[0], lang)
        if story:
            src = f" ({story['source']})" if story.get("source") else ""
            ok = send(a["chat_id"], f"{text}\n\n{t(lang, 'why')}\n{story['title']}{src}",
                      [[(t(lang, "read"), story["link"])] + (share or [])])
        elif share:
            ok = send(a["chat_id"], text, [share])
        else:
            ok = send(a["chat_id"], text)
        if ok is False:
            continue
        if a["repeat"]:
            store.mark_fired(a["id"], now, q.price)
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
