"""Keyword news alerts from Google News RSS. Each chat gets each headline once.
Georgian users search Google News Georgia (Georgian-language sources). "bm.ge" follows Business Media Georgia."""
import xml.etree.ElementTree as ET
from urllib.parse import quote

import requests

from . import net


def parse(xml_text: str, n: int = 5) -> list[dict]:
    root = ET.fromstring(xml_text)
    return [{"title": (i.findtext("title") or "").strip(), "link": (i.findtext("link") or "").strip(),
             "source": (i.findtext("source") or "").strip()}
            for i in root.findall("channel/item")[:n]]


# Shortcuts for whole sites: /news add bm.ge → every new BM.ge headline
SITES = {"bm.ge": "site:bm.ge", "bm": "site:bm.ge", "bmg": "site:bm.ge", "ბმ": "site:bm.ge"}
EDITIONS = {"en": "hl=en-US&gl=US&ceid=US:en", "ka": "hl=ka&gl=GE&ceid=GE:ka"}


def query_for(keyword: str) -> str:
    return SITES.get(keyword.strip().lower(), keyword)


def fetch(keyword: str, lang: str = "en", n: int = 5) -> list[dict]:
    q = query_for(keyword)
    edition = EDITIONS["ka"] if lang == "ka" or q.startswith("site:bm.ge") else EDITIONS["en"]
    url = f"https://news.google.com/rss/search?q={quote(q)}+when:1d&{edition}"
    return parse(net.call(lambda: requests.get(url, timeout=20), tries=2).text, n)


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
                send(row["chat_id"], f"📰 {row['keyword']}: {i['title']}\n{i['link']}")
                sent += 1
        if not row["primed"]:
            store.mark_primed(row["id"])
    return sent
