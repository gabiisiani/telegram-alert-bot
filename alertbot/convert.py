"""Currency calculator in lari: "50 eur", "50 lari to euro", "/convert 100 usd gbp", "50 ლარი ევროში".
Uses the official National Bank of Georgia rates (USD/GEL, EUR/GEL, GBP/GEL)."""
import re

SIGN = {"GEL": "₾", "USD": "$", "EUR": "€", "GBP": "£"}
PAIR = {"USD": "USD/GEL", "EUR": "EUR/GEL", "GBP": "GBP/GEL"}
# word starts (after dropping the Georgian "-ში", "into") → currency
WORDS = [("ლარ", "GEL"), ("lari", "GEL"), ("gel", "GEL"), ("₾", "GEL"),
         ("დოლარ", "USD"), ("dollar", "USD"), ("usd", "USD"), ("$", "USD"),
         ("ევრო", "EUR"), ("euro", "EUR"), ("eur", "EUR"), ("€", "EUR"),
         ("ფუნტ", "GBP"), ("pound", "GBP"), ("gbp", "GBP"), ("sterling", "GBP"), ("£", "GBP")]
NUM = re.compile(r"\d[\d\s.,]*")


def _currency(word: str) -> str | None:
    w = word.lower().strip(".,!?:;()")
    if w.endswith("ში"):
        w = w[:-2]
    for start, code in WORDS:
        if w.startswith(start):
            return code
    return None


def parse(text: str) -> tuple[float, str, str | None] | None:
    """(amount, from, to). `to` is None when only one currency is named. None if it isn't a conversion."""
    from .commands import _number
    m = NUM.search(text)
    if not m:
        return None
    amount = _number(m.group().strip())        # "2,5" → 2.5, "1,000" → 1000
    if amount is None or amount <= 0:
        return None
    rest = text[:m.start()] + " " + text[m.end():]
    for sign in SIGN.values():                              # "$50", "50€": make the sign its own word
        rest = rest.replace(sign, f" {sign} ")
    codes = [c for c in (_currency(w) for w in rest.split()) if c]
    if not codes or len(codes) > 2:
        return None
    return amount, codes[0], codes[1] if len(codes) == 2 else None


def _fmt(x: float, code: str) -> str:
    n = f"{x:,.2f}"
    return f"{SIGN[code]}{n}" if code in ("USD", "GBP") else f"{n} {SIGN[code]}"


def run(provider, amount: float, frm: str, to: str | None, lang: str) -> str | None:
    """The answer, or None if the rates can't be fetched."""
    from .i18n import t
    q = provider.quotes(list(PAIR.values()))
    rate = {"GEL": 1.0}
    for code, pair in PAIR.items():
        if pair in q:
            rate[code] = q[pair].price
    if to is None:
        targets = ["GEL"] if frm != "GEL" else ["USD", "EUR", "GBP"]
    else:
        targets = [to]
    if frm not in rate or any(c not in rate for c in targets):
        return None
    lines = [f"{_fmt(amount, frm)} = {_fmt(amount * rate[frm] / rate[c], c)}" for c in targets if c != frm]
    if not lines:
        return None
    used = sorted({c for c in [frm, *targets] if c != "GEL"})
    rates = " · ".join(f"1 {SIGN[c]} = {rate[c]:.4f} ₾" for c in used)
    return "\n".join(lines) + "\n\n" + t(lang, "convert_note", rates=rates)
