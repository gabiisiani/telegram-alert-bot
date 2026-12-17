"""Morning digest: once a day, one message with the user's coins and stocks and the top headline for each."""
from datetime import datetime
from zoneinfo import ZoneInfo

from .i18n import LARI_PAIRS, in_gel, money, t


def build(store, provider, chat_id: str, headline=None) -> str | None:
    """`headline(symbol, lang)` may return {title, source, link}. None = nothing to report."""
    lang = store.lang(chat_id) or "en"
    symbols = sorted({a["symbol"] for a in store.alerts(chat_id)})
    if not symbols:
        return None
    quotes = provider.quotes(symbols)
    lines = [t(lang, "digest_head")]
    for s in symbols:
        q = quotes.get(s)
        if not q:
            continue
        arrow = "▲" if (q.change_pct or 0) > 0 else "▼" if (q.change_pct or 0) < 0 else "•"
        ch = f" {arrow} {q.change_pct:+.2f}%" if q.change_pct is not None else ""
        gel = in_gel(s, q.price, provider) if lang == "ka" else None
        lines.append(f"\n{s}: {money(q.price, s)}{ch}" + (f" (≈ {money(gel)} ₾)" if gel else ""))
        if headline and s not in LARI_PAIRS:                # no useful headlines for lari rates
            try:
                h = headline(s, lang)
            except Exception:
                h = None
            if h:
                lines.append(f"📰 {h['title']}" + (f" ({h['source']})" if h.get("source") else ""))
    return "\n".join(lines) if len(lines) > 1 else None


def due(store, tz: str, now: datetime | None = None) -> list[str]:
    """Chats whose digest time has passed today and that haven't had today's digest yet."""
    now = now or datetime.now(ZoneInfo(tz))
    today, hhmm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    return [r["chat_id"] for r in store.digest_users()
            if r["digest_time"] <= hhmm and (r["digest_last"] or "") != today]


def run(store, provider, send, tz: str = "Asia/Tbilisi", headline=None, now: datetime | None = None) -> int:
    now = now or datetime.now(ZoneInfo(tz))
    sent = 0
    for chat_id in due(store, tz, now):
        store.mark_digest(chat_id, now.strftime("%Y-%m-%d"))      # mark first: never send twice
        text = build(store, provider, chat_id, headline)
        if text:
            send(chat_id, text)
            sent += 1
    return sent
