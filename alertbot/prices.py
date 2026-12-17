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

    def __init__(self, data: dict[str, Quote]):
        self.data = data

    def quotes(self, symbols: list[str]) -> dict[str, Quote]:
        return {s: self.data[s] for s in symbols if s in self.data}

    def lookup(self, name: str) -> str | None:
        return {"netflix": "NFLX"}.get(name.lower())
