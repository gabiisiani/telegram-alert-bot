"""Time machine: what if you had put lari into something in the past? Historical prices only, no advice.

/whatif bitcoin 2022 500        500 ₾ every month since January 2022
/whatif nvidia 2021-06 1000 once 1,000 ₾ once, in June 2021
"""
import re
from datetime import date

from .i18n import fx_chain, t

MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"],
    # Georgian needs two forms: "since January" (-იდან) and "in January" (-ში); some months drop a vowel
    "ka_from": ["იანვრიდან", "თებერვლიდან", "მარტიდან", "აპრილიდან", "მაისიდან", "ივნისიდან", "ივლისიდან",
                "აგვისტოდან", "სექტემბრიდან", "ოქტომბრიდან", "ნოემბრიდან", "დეკემბრიდან"],
    "ka_in": ["იანვარში", "თებერვალში", "მარტში", "აპრილში", "მაისში", "ივნისში", "ივლისში", "აგვისტოში",
              "სექტემბერში", "ოქტომბერში", "ნოემბერში", "დეკემბერში"],
}


def when(month: str, lang: str, form: str = "in") -> str:
    """'2022-11' → 'November 2022' / '2022 წლის ნოემბერში' (form 'in') or '…ნოემბრიდან' (form 'from')."""
    y, m = int(month[:4]), int(month[5:7])
    if lang == "ka":
        return f"{y} წლის {MONTHS['ka_' + form][m - 1]}"
    return f"{MONTHS['en'][m - 1]} {y}"


def into(name: str) -> str:
    """Georgian 'into X': ბიტკოინი → ბიტკოინში, ოქრო → ოქროში, Apple → Apple-ში."""
    if name and "\u10d0" <= name[-1] <= "\u10ff":
        return (name[:-1] if name.endswith("ი") else name) + "ში"
    return name + "-ში"


def parse(args: list[str]) -> tuple[str, str, float, bool] | None:
    """(name, start 'YYYY-MM', amount ₾, monthly) or None. The name may be several words."""
    once = bool(args) and args[-1].lower() in ("once", "ერთხელ")
    if once:
        args = args[:-1]
    if len(args) < 3:
        return None
    try:
        amount = float(args[-1].replace(",", "."))
    except ValueError:
        return None
    m = re.fullmatch(r"(\d{4})(?:-(\d{1,2}))?", args[-2])
    if not m or amount <= 0 or amount != amount or amount == float("inf"):
        return None
    y, mo = int(m.group(1)), int(m.group(2) or 1)
    if not 1 <= mo <= 12:
        return None
    return " ".join(args[:-2]), f"{y:04d}-{mo:02d}", amount, not once


def compute(bars: list[dict], fx: dict[str, float], now_price: float, now_fx: float,
            amount: float, monthly: bool) -> dict | None:
    """bars: the asset's monthly {month, close, low} in dollars, oldest first. fx: lari per dollar by month.
    Buys at each month's close, converting lari at that month's rate (today's rate where unknown)."""
    if not bars:
        return None
    units = invested = 0.0
    worst = None                                            # lowest value / invested along the way
    for i, b in enumerate(bars):
        if monthly or i == 0:
            units += amount / fx.get(b["month"], now_fx) / b["close"]
            invested += amount
        value = units * b["close"] * fx.get(b["month"], now_fx)
        ratio = value / invested
        if worst is None or ratio < worst["ratio"]:
            worst = {"ratio": ratio, "month": b["month"], "invested": invested, "value": value}
    value = units * now_price * now_fx
    peak, drop = 0.0, 0.0                                   # biggest fall of the price itself, peak to low
    for b in bars:
        peak = max(peak, b["close"])
        drop = min(drop, (b["low"] / peak - 1) if peak else 0)
    return {"start": bars[0]["month"], "months": len(bars), "invested": invested, "value": value,
            "pct": (value / invested - 1) * 100, "worst": worst, "drop": drop * 100}


def gel(x: float) -> str:
    return f"{x:,.0f}"                                      # whole lari read better here than 24,000.00


def reply_text(r: dict, name: str, amount: float, monthly: bool, lang: str) -> str:
    head = t(lang, "whatif_monthly" if monthly else "whatif_once", amt=gel(amount),
             start=when(r["start"], lang, "from" if monthly else "in"),
             name=into(name) if lang == "ka" else name)
    lines = [head, "",
             t(lang, "whatif_invested", v=gel(r["invested"])),
             t(lang, "whatif_value", v=gel(r["value"]), pct=r["pct"])]
    w = r["worst"]
    if w and w["ratio"] < 1 and r["months"] > 1:
        lines.append(t(lang, "whatif_worst", when=when(w["month"], lang), inv=gel(w["invested"]),
                       val=gel(w["value"]), pct=(w["ratio"] - 1) * 100))
    if r["drop"] < -1:
        lines.append(t(lang, "whatif_drop", pct=r["drop"]))
    lines += ["", t(lang, "whatif_note")]
    return "\n".join(lines)


def run(provider, typed_name: str, symbol: str, start: str, amount: float, monthly: bool, lang: str,
        display_name: str, today: date | None = None) -> str:
    today = today or date.today()
    if start > today.strftime("%Y-%m") or start < "2000-01":
        return t(lang, "whatif_range")
    chain = fx_chain(symbol)
    if not chain or chain[0] != ["GEL=X"]:                  # only dollar-priced things: stocks, crypto, gold
        return t(lang, "whatif_nodata", sym=symbol)
    bars = [b for b in provider.history(symbol, start + "-01") if b["month"] <= today.strftime("%Y-%m")]
    q = provider.quotes([symbol, "GEL=X"])
    if not bars or symbol not in q:
        return t(lang, "whatif_nodata", sym=symbol)
    now_fx = q["GEL=X"].price if "GEL=X" in q else None
    if not now_fx:
        return t(lang, "rates_down")
    fx = {b["month"]: b["close"] for b in provider.history("GEL=X", start + "-01")}
    r = compute(bars, fx, q[symbol].price, now_fx, amount, monthly)
    return reply_text(r, display_name, amount, monthly, lang)
