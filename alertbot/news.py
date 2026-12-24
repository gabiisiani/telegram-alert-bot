import re
"""Keyword news alerts from Google News RSS. Each chat gets each headline once.
Georgian users search Google News Georgia (Georgian-language sources). "bm.ge" follows Business Media Georgia."""
import xml.etree.ElementTree as ET
from urllib.parse import quote

import requests

from . import net
from .i18n import ALIASES, t


def split_source(title: str, source: str = "") -> tuple[str, str]:
    """Google News titles end in ' - Source'; show the source on its own line instead."""
    if " - " in title:
        head, tail = title.rsplit(" - ", 1)
        if not source or tail.strip() == source.strip():
            return head.strip(), tail.strip()
    return title, source


# Readable names for symbols, so "why did it move" searches find real articles
_NAMES: dict[str, str] = {}
for _k, _v in ALIASES.items():
    if _k.isascii() and len(_k) > 3:
        _NAMES.setdefault(_v, _k)                          # first spelling wins: AAPL → apple, not appl


def why(symbol: str, lang: str = "en", fetch_fn=None) -> dict | None:
    """The latest headline about a symbol, to explain a price alert. English news has the most coverage."""
    name = _NAMES.get(symbol, symbol.replace("-USD", "").replace(".L", ""))
    query = name if symbol.endswith("-USD") or symbol.endswith("=F") else f"{name} stock"
    items = (fetch_fn or fetch)(query, "en", 1)
    if not items:
        return None
    title, source = split_source(items[0]["title"], items[0].get("source", ""))
    return {"title": title, "source": source, "link": items[0]["link"]}


def _published(text: str | None) -> float | None:
    from email.utils import parsedate_to_datetime
    try:
        return parsedate_to_datetime(text).timestamp() if text else None
    except (TypeError, ValueError):
        return None


def parse(xml_text: str, n: int = 100) -> list[dict]:
    root = ET.fromstring(xml_text)
    return [{"title": (i.findtext("title") or "").strip(), "link": (i.findtext("link") or "").strip(),
             "source": (i.findtext("source") or "").strip(), "published": _published(i.findtext("pubDate"))}
            for i in root.findall("channel/item")[:n]]


def newest(items: list[dict], n: int, max_age_hours: float | None = None, now: float | None = None) -> list[dict]:
    """Newest first, one copy of each story, optionally only those from the last max_age_hours.
    Google News sorts by relevance, so without this a week-old article can come first."""
    import time
    now = now or time.time()
    seen, out = set(), []
    for it in sorted(items, key=lambda i: i.get("published") or 0, reverse=True):
        key = it.get("link") or it.get("title")
        if key in seen:
            continue
        seen.add(key)
        if max_age_hours is not None and it.get("published") and now - it["published"] > max_age_hours * 3600:
            continue
        out.append(it)
    return out[:n]


# Shortcuts for whole sites: /news add bm.ge → every new BM.ge headline
SITES = {"bm.ge": "site:bm.ge", "bm": "site:bm.ge", "bmg": "site:bm.ge", "ბმ": "site:bm.ge"}
EDITIONS = {"en": "hl=en-US&gl=US&ceid=US:en", "ka": "hl=ka&gl=GE&ceid=GE:ka"}


_FILLER = re.compile(
    r"^(?:news|headlines|latest|any)\s+(?:news\s+)?|^(?:on|about|for|regarding)\s+|"
    r"\s+(?:news|headlines|updates?)$|\s+(?:this|last|past)\s+(?:week|weekend|month)$|"
    r"\s+(?:today|right now|now|lately)$|"
    r"\s+(?:შესახებ|დღეს|ამ კვირაში|სიახლეები|ახალი ამბები)$", re.I)


def clean(keyword: str) -> str:
    """Drops chat filler so '/news on traffic this weekend' searches 'traffic'."""
    k, prev = keyword.strip(" ?!.,"), None
    while k != prev:
        prev, k = k, _FILLER.sub("", k).strip(" ?!.,")
    return k or keyword.strip()


def query_for(keyword: str) -> str:
    k = clean(keyword)
    return SITES.get(k.lower(), k)


def _georgian(text: str) -> bool:
    return any("\u10d0" <= ch <= "\u10ff" for ch in text)


def _get(q: str, edition: str, days: int) -> list[dict]:
    url = f"https://news.google.com/rss/search?q={quote(q)}+when:{days}d&{EDITIONS[edition]}"
    return parse(net.call(lambda: requests.get(url, timeout=20), tries=2).text)


def fetch(keyword: str, lang: str = "en", n: int = 5) -> list[dict]:
    """The n newest headlines on a keyword, from the last 24 hours (3 days if there's nothing newer).
    Worldwide (English) news for Latin keywords; Georgian news for Georgian words and BM.ge;
    Georgian users get both for Latin keywords."""
    q = query_for(keyword)
    if q.startswith("site:bm.ge") or _georgian(q):
        editions = ["ka"]
    else:
        editions = ["en", "ka"] if lang == "ka" else ["en"]
    ok, last_err = False, None
    for days in (1, 3, 7):
        items = []
        for ed in editions:
            try:
                items += _get(q, ed, days)
                ok = True
            except Exception as e:
                last_err = e
                print(f"[warn] news ({ed}) failed for {keyword}: {e}")
        fresh = newest(items, n, max_age_hours=24 * days)
        if fresh:
            return fresh
    if not ok and last_err:
        raise last_err     # couldn't reach Google News at all: say so, don't pretend there's no news
    return []


def run(store, send, fetch_fn=fetch, first_run_silent: bool = True) -> int:
    """Sends unseen headlines. On a keyword's first check, existing headlines are only marked as seen."""
    sent = 0
    for row in store.news():
        try:
            items = fetch_fn(row["keyword"], store.lang(row["chat_id"]) or "en")
        except Exception as e:
            print(f"[warn] news failed for {row['keyword']}: {e}")
            continue
        fresh = [i for i in items if i["link"] and not store.seen(row["chat_id"], i["link"])]
        silent = first_run_silent and not row["primed"]   # don't flood a new keyword with old headlines
        for i in fresh:
            store.mark_seen(row["chat_id"], i["link"])
            if not silent:
                title, source = split_source(i["title"], i.get("source", ""))
                lang = store.lang(row["chat_id"]) or "en"
                send(row["chat_id"], f"📰 {row['keyword']}\n{title}" + (f"\n— {source}" if source else ""),
                     [[(t(lang, "read"), i["link"])]])
                sent += 1
        if not row["primed"]:
            store.mark_primed(row["id"])
    return sent
