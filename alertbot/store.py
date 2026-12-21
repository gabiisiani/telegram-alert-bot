"""SQLite storage: each chat has its own alerts and news keywords."""
import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('above', 'below', 'move')),
    value REAL NOT NULL,
    repeat INTEGER NOT NULL DEFAULT 0,
    last_fired REAL,
    created REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS news (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id TEXT NOT NULL,
    keyword TEXT NOT NULL,
    primed INTEGER NOT NULL DEFAULT 0,
    UNIQUE (chat_id, keyword)
);
CREATE TABLE IF NOT EXISTS users (
    chat_id TEXT PRIMARY KEY,
    lang TEXT NOT NULL DEFAULT 'en'
);
CREATE TABLE IF NOT EXISTS seen_news (
    chat_id TEXT NOT NULL,
    link TEXT NOT NULL,
    PRIMARY KEY (chat_id, link)
);
"""


class Store:
    def __init__(self, path: str = "data/alerts.db"):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(path)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(SCHEMA)
        for table, column in (("alerts", "ref_price REAL"), ("users", "digest_time TEXT"),
                              ("users", "digest_last TEXT"), ("users", "pending TEXT"),
                              ("users", "kind TEXT"), ("users", "title TEXT"),
                              ("users", "first_seen REAL"), ("users", "last_seen REAL"),
                              ("users", "lang_chosen INTEGER")):
            try:                                             # older databases: add new columns
                self.con.execute(f"ALTER TABLE {table} ADD COLUMN {column}")
            except sqlite3.OperationalError:
                pass

    # ---------- who uses the bot ----------
    def touch(self, chat_id: str, kind: str = "private", title: str = "", when: float | None = None) -> None:
        """Remember that a chat used the bot: for /stats. kind is private, group, supergroup or channel."""
        when = when or time.time()
        self.con.execute("INSERT INTO users (chat_id, kind, title, first_seen, last_seen) VALUES (?,?,?,?,?) "
                         "ON CONFLICT(chat_id) DO UPDATE SET kind=excluded.kind, last_seen=excluded.last_seen, "
                         "title=COALESCE(NULLIF(excluded.title,''), title), "
                         "first_seen=COALESCE(first_seen, excluded.first_seen)",
                         (str(chat_id), kind, title, when, when))
        self.con.commit()

    def stats(self, now: float | None = None) -> dict:
        now = now or time.time()
        q = lambda sql, *a: self.con.execute(sql, a).fetchone()[0]  # noqa: E731
        day, week = now - 86400, now - 7 * 86400
        return {
            "chats": q("SELECT COUNT(*) FROM users WHERE last_seen IS NOT NULL"),
            "private": q("SELECT COUNT(*) FROM users WHERE last_seen IS NOT NULL AND COALESCE(kind,'private')='private'"),
            "groups": q("SELECT COUNT(*) FROM users WHERE kind IN ('group','supergroup','channel')"),
            "new_week": q("SELECT COUNT(*) FROM users WHERE first_seen >= ?", week),
            "active_day": q("SELECT COUNT(*) FROM users WHERE last_seen >= ?", day),
            "active_week": q("SELECT COUNT(*) FROM users WHERE last_seen >= ?", week),
            "georgian": q("SELECT COUNT(*) FROM users WHERE lang='ka' AND last_seen IS NOT NULL"),
            "alerts": q("SELECT COUNT(*) FROM alerts"),
            "with_alerts": q("SELECT COUNT(DISTINCT chat_id) FROM alerts"),
            "digest": q("SELECT COUNT(*) FROM users WHERE digest_time IS NOT NULL"),
            "news": q("SELECT COUNT(*) FROM news"),
            "top": [(r[0], r[1]) for r in self.con.execute(
                "SELECT symbol, COUNT(*) n FROM alerts GROUP BY symbol ORDER BY n DESC, symbol LIMIT 5")],
            "group_list": [(r["title"] or r["chat_id"]) for r in self.con.execute(
                "SELECT chat_id, title FROM users WHERE kind IN ('group','supergroup','channel') "
                "ORDER BY last_seen DESC LIMIT 10")],
        }

    # ---------- price alerts ----------
    def add_alert(self, chat_id: str, symbol: str, kind: str, value: float, repeat: bool = False,
                  ref_price: float | None = None) -> int:
        cur = self.con.execute(
            "INSERT INTO alerts (chat_id, symbol, kind, value, repeat, created, ref_price) VALUES (?,?,?,?,?,?,?)",
            (str(chat_id), symbol.upper(), kind, value, int(repeat), time.time(), ref_price))
        self.con.commit()
        return cur.lastrowid

    def alerts(self, chat_id: str | None = None) -> list[sqlite3.Row]:
        if chat_id is None:
            return self.con.execute("SELECT * FROM alerts ORDER BY id").fetchall()
        return self.con.execute("SELECT * FROM alerts WHERE chat_id=? ORDER BY id", (str(chat_id),)).fetchall()

    def remove_alert(self, chat_id: str, alert_id: int) -> bool:
        cur = self.con.execute("DELETE FROM alerts WHERE id=? AND chat_id=?", (alert_id, str(chat_id)))
        self.con.commit()
        return cur.rowcount > 0

    def mark_fired(self, alert_id: int, when: float, price: float | None = None) -> None:
        """Repeat alerts: the next message counts from this price and time."""
        self.con.execute("UPDATE alerts SET last_fired=?, ref_price=COALESCE(?, ref_price) WHERE id=?",
                         (when, price, alert_id))
        self.con.commit()

    def delete(self, alert_id: int) -> None:
        self.con.execute("DELETE FROM alerts WHERE id=?", (alert_id,))
        self.con.commit()

    def set_repeat(self, chat_id: str, alert_id: int) -> bool:
        cur = self.con.execute("UPDATE alerts SET repeat=1 WHERE id=? AND chat_id=?", (alert_id, str(chat_id)))
        self.con.commit()
        return cur.rowcount > 0

    # ---------- button steps: what we're waiting for the user to type ----------
    def pending(self, chat_id: str) -> str | None:
        row = self.con.execute("SELECT pending FROM users WHERE chat_id=?", (str(chat_id),)).fetchone()
        return row["pending"] if row else None

    def set_pending(self, chat_id: str, what: str | None) -> None:
        if what is None:
            self.con.execute("UPDATE users SET pending=NULL WHERE chat_id=?", (str(chat_id),))
        else:
            self.con.execute("INSERT INTO users (chat_id, pending) VALUES (?,?) "
                             "ON CONFLICT(chat_id) DO UPDATE SET pending=excluded.pending", (str(chat_id), what))
        self.con.commit()

    # ---------- language ----------
    def lang(self, chat_id: str) -> str | None:
        row = self.con.execute("SELECT lang FROM users WHERE chat_id=?", (str(chat_id),)).fetchone()
        return row["lang"] if row else None

    def set_lang(self, chat_id: str, lang: str, chosen: bool = False) -> None:
        """chosen=True when the person picked it themselves (not guessed from their app)."""
        self.con.execute("INSERT INTO users (chat_id, lang, lang_chosen) VALUES (?,?,?) "
                         "ON CONFLICT(chat_id) DO UPDATE SET lang=excluded.lang, "
                         "lang_chosen=MAX(COALESCE(lang_chosen,0), excluded.lang_chosen)",
                         (str(chat_id), lang, int(chosen)))
        self.con.commit()

    def lang_chosen(self, chat_id: str) -> bool:
        row = self.con.execute("SELECT lang_chosen FROM users WHERE chat_id=?", (str(chat_id),)).fetchone()
        return bool(row and row["lang_chosen"])

    # ---------- morning digest ----------
    def digest_time(self, chat_id: str) -> str | None:
        row = self.con.execute("SELECT digest_time FROM users WHERE chat_id=?", (str(chat_id),)).fetchone()
        return row["digest_time"] if row else None

    def set_digest(self, chat_id: str, hhmm: str | None, last: str | None = None) -> None:
        """`last` = the day (YYYY-MM-DD) to count as already sent, so the first digest comes the day after."""
        self.con.execute("INSERT INTO users (chat_id) VALUES (?) ON CONFLICT(chat_id) DO NOTHING", (str(chat_id),))
        self.con.execute("UPDATE users SET digest_time=?, digest_last=? WHERE chat_id=?", (hhmm, last, str(chat_id)))
        self.con.commit()

    def digest_users(self) -> list[sqlite3.Row]:
        return self.con.execute("SELECT * FROM users WHERE digest_time IS NOT NULL").fetchall()

    def mark_digest(self, chat_id: str, day: str) -> None:
        self.con.execute("UPDATE users SET digest_last=? WHERE chat_id=?", (day, str(chat_id)))
        self.con.commit()

    # ---------- news keywords ----------
    def add_news(self, chat_id: str, keyword: str) -> bool:
        cur = self.con.execute("INSERT OR IGNORE INTO news (chat_id, keyword) VALUES (?,?)",
                               (str(chat_id), keyword.strip()))
        self.con.commit()
        return cur.rowcount > 0

    def news(self, chat_id: str | None = None) -> list[sqlite3.Row]:
        if chat_id is None:
            return self.con.execute("SELECT * FROM news ORDER BY id").fetchall()
        return self.con.execute("SELECT * FROM news WHERE chat_id=? ORDER BY id", (str(chat_id),)).fetchall()

    def remove_news(self, chat_id: str, news_id: int) -> bool:
        cur = self.con.execute("DELETE FROM news WHERE id=? AND chat_id=?", (news_id, str(chat_id)))
        self.con.commit()
        return cur.rowcount > 0

    def mark_primed(self, news_id: int) -> None:
        self.con.execute("UPDATE news SET primed=1 WHERE id=?", (news_id,))
        self.con.commit()

    def seen(self, chat_id: str, link: str) -> bool:
        return self.con.execute("SELECT 1 FROM seen_news WHERE chat_id=? AND link=?",
                                (str(chat_id), link)).fetchone() is not None

    def mark_seen(self, chat_id: str, link: str) -> None:
        self.con.execute("INSERT OR IGNORE INTO seen_news VALUES (?,?)", (str(chat_id), link))
        self.con.commit()
