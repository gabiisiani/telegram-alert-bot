"""Price providers. Swap YahooProvider for a licensed feed (Polygon, Alpaca, a broker API) for commercial use:
anything with a `quotes(symbols)` method works."""
from dataclasses import dataclass


@dataclass
class Quote:
    price: float
    prev_close: float | None = None

    @property
    def change_pct(self) -> float | None:
        if not self.prev_close:
            return None
        return (self.price / self.prev_close - 1) * 100


class YahooProvider:
    """Free, via yfinance. Stocks (AAPL), ETFs (VOO), crypto (BTC-USD). Yahoo's data is for personal use."""

    def quotes(self, symbols: list[str]) -> dict[str, Quote]:
        import yfinance as yf

        out = {}
        for s in sorted(set(symbols)):
            try:
                hist = yf.Ticker(s).history(period="5d", interval="1d")["Close"].dropna()
                if hist.empty:
                    continue
                out[s] = Quote(float(hist.iloc[-1]), float(hist.iloc[-2]) if len(hist) > 1 else None)
            except Exception as e:
                print(f"[warn] no price for {s}: {e}")
        return out


    def history(self, symbol: str, start: str) -> list[dict]:
        """Monthly bars from start (YYYY-MM-DD): [{month: 'YYYY-MM', close, low}], oldest first."""
        import yfinance as yf

        try:
            h = yf.Ticker(symbol).history(start=start, interval="1mo")
        except Exception as e:
            print(f"[warn] no history for {symbol}: {e}")
            return []
        return [{"month": idx.strftime("%Y-%m"), "close": float(r["Close"]), "low": float(r["Low"])}
                for idx, r in h.dropna(subset=["Close"]).iterrows()]

    def lookup(self, name: str) -> str | None:
        """Yahoo search: a company or coin name → its symbol (first match), or None."""
        import yfinance as yf

        try:
            hits = yf.Search(name, max_results=3, news_count=0).quotes
        except Exception as e:
            print(f"[warn] search failed for {name}: {e}")
            return None
        for h in hits:
            if h.get("symbol") and h.get("quoteType") in ("EQUITY", "ETF", "CRYPTOCURRENCY", "FUTURE", "INDEX"):
                return h["symbol"]
        return None


class FakeProvider:
    """For tests and demos."""

    def __init__(self, data: dict[str, Quote], hist: dict[str, list[dict]] | None = None):
        self.data, self.hist = data, hist or {}

    def history(self, symbol: str, start: str) -> list[dict]:
        return [b for b in self.hist.get(symbol, []) if b["month"] >= start[:7]]

    def quotes(self, symbols: list[str]) -> dict[str, Quote]:
        return {s: self.data[s] for s in symbols if s in self.data}

    def lookup(self, name: str) -> str | None:
        return {"netflix": "NFLX"}.get(name.lower())


# ---------- non-Yahoo sources ----------
# Each one answers only what it knows and stays silent otherwise, so ChainProvider can fall through.

def _get(url: str, **kw):
    import requests

    from . import net

    r = net.call(lambda: requests.get(url, timeout=15, **kw), tries=2)
    r.raise_for_status()
    return r.json()


class CoinbaseProvider:
    """Crypto like BTC-USD, ETH-USD from Coinbase's public market data. No key needed."""

    def quotes(self, symbols: list[str]) -> dict[str, Quote]:
        out = {}
        for s in sorted(set(symbols)):
            if not s.endswith("-USD"):
                continue
            try:
                st = _get(f"https://api.exchange.coinbase.com/products/{s}/stats")
                out[s] = Quote(float(st["last"]), float(st["open"]))   # change = last 24 hours
            except Exception as e:
                print(f"[warn] coinbase: no price for {s}: {e}")
        return out


class AlpacaProvider:
    """US stocks and ETFs (AAPL, VOO) from Alpaca market data (free IEX feed). Needs ALPACA_API_KEY/SECRET."""

    def __init__(self, key: str, secret: str):
        self.headers = {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}

    def quotes(self, symbols: list[str]) -> dict[str, Quote]:
        wanted = sorted({s for s in symbols if s.replace("-", "").replace(".", "").isalpha()
                         and not s.endswith((".L", "-USD"))})
        if not wanted:
            return {}
        try:
            snaps = _get("https://data.alpaca.markets/v2/stocks/snapshots",
                         params={"symbols": ",".join(wanted), "feed": "iex"}, headers=self.headers)
        except Exception as e:
            print(f"[warn] alpaca: {e}")
            return {}
        out = {}
        for s, snap in (snaps or {}).items():
            trade, prev = (snap or {}).get("latestTrade") or {}, (snap or {}).get("prevDailyBar") or {}
            if trade.get("p"):
                out[s] = Quote(float(trade["p"]), float(prev["c"]) if prev.get("c") else None)
        return out


class NBGProvider:
    """Official lari rates from the National Bank of Georgia. Answers USD/GEL, EUR/GEL and GBP/GEL (with the change
    since the previous official rate, so move alerts work), plus GEL=X (USD→GEL) and GBPUSD=X for conversions."""

    URL = "https://nbg.gov.ge/gw/api/ct/monetarypolicy/currencies/en/json/"
    PAIRS = {"USD/GEL": "USD", "EUR/GEL": "EUR", "GBP/GEL": "GBP"}

    def quotes(self, symbols: list[str]) -> dict[str, Quote]:
        wanted = [s for s in symbols if s in ("GEL=X", "GBPUSD=X") or s in self.PAIRS]
        if not wanted:
            return {}
        try:
            data = _get(self.URL)                           # all currencies: the API returns [] if asked for two
            cur = data[0]["currencies"]
            rates = {c["code"]: float(c["rate"]) / float(c.get("quantity") or 1) for c in cur}
            prev = {c["code"]: (float(c["rate"]) - float(c["diff"])) / float(c.get("quantity") or 1)
                    for c in cur if c.get("diff") is not None}   # diff = this rate minus the previous one
        except Exception as e:
            print(f"[warn] nbg: {e}")
            return {}
        out = {}
        for sym, code in self.PAIRS.items():
            if sym in wanted and code in rates:
                out[sym] = Quote(rates[code], prev.get(code) or None)
        if "GEL=X" in wanted and "USD" in rates:
            out["GEL=X"] = Quote(rates["USD"])
        if "GBPUSD=X" in wanted and {"USD", "GBP"} <= rates.keys():
            out["GBPUSD=X"] = Quote(rates["GBP"] / rates["USD"])
        return out


class ChainProvider:
    """Asks each source in order; later sources only get the symbols earlier ones couldn't answer.
    Name search comes from the first source that has one."""

    def __init__(self, *providers):
        self.providers = providers

    def quotes(self, symbols: list[str]) -> dict[str, Quote]:
        out, left = {}, sorted(set(symbols))
        for p in self.providers:
            if not left:
                break
            got = p.quotes(left)
            out.update(got)
            left = [s for s in left if s not in got]
        return out

    def history(self, symbol: str, start: str) -> list[dict]:
        for p in self.providers:
            if hasattr(p, "history"):
                bars = p.history(symbol, start)
                if bars:
                    return bars
        return []

    def lookup(self, name: str) -> str | None:
        for p in self.providers:
            if hasattr(p, "lookup"):
                return p.lookup(name)
        return None


def default_provider(alpaca_key: str = "", alpaca_secret: str = "", use_yahoo: bool = True):
    """Coinbase for crypto, Alpaca for US stocks (if keys are set), the National Bank of Georgia for lari,
    and Yahoo last, for whatever the others don't cover (gold, London stocks, name search)."""
    chain = [CoinbaseProvider(), NBGProvider()]
    if alpaca_key and alpaca_secret:
        chain.insert(1, AlpacaProvider(alpaca_key, alpaca_secret))
    if use_yahoo:
        chain.append(YahooProvider())
    return ChainProvider(*chain)
