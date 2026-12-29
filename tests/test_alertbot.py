"""Offline tests: commands, alert checking, news dedupe, update routing."""
from alertbot import bot, checker, commands, news
from alertbot.prices import FakeProvider, Quote
from alertbot.store import Store

PRICES = FakeProvider({"AAPL": Quote(210.0, 200.0), "BTC-USD": Quote(39000.0, 42000.0), "TSLA": Quote(250.0, 249.0)})


def fresh():
    return Store(":memory:")


def test_add_list_remove():
    s = fresh()
    r = commands.handle(s, PRICES, "1", "/add aapl above 200")
    assert r.text == "✅ Alert #1: AAPL above 200.00 (one-time)"
    assert "repeats" in commands.handle(s, PRICES, "1", "/add BTC-USD below 40,000 repeat").text
    assert "can't find a price" in commands.handle(s, PRICES, "1", "/add NOPE above 1").text
    assert commands.handle(s, PRICES, "1", "/add AAPL sideways 5").text.startswith("Format:")
    lst = commands.handle(s, PRICES, "1", "/list")
    assert "#1 AAPL above 200.00" in lst.text and "#2 BTC-USD below 40,000.00 🔁" in lst.text
    assert lst.buttons == [[("❌ Remove #1 AAPL", "rm:1")], [("❌ Remove #2 BTC-USD", "rm:2")]]
    assert commands.handle(s, PRICES, "2", "/list").text.startswith("No alerts")       # other users see nothing
    assert commands.handle(s, PRICES, "2", "/remove 1").text == "No alert #1 in your list."
    assert commands.handle(s, PRICES, "1", "/remove #1").text == "🗑 Removed alert #1."
    assert commands.handle_button(s, "1", "rm:2") == "🗑 Removed alert #2."
    assert commands.handle(s, PRICES, "1", "hello") is None


def test_price_and_help():
    s = fresh()
    assert commands.handle(s, PRICES, "1", "/price btc-usd").text == "BTC-USD: 39,000.00 (-7.14% today)"
    assert "/add AAPL above 200" in commands.handle(s, PRICES, "1", "/help@MyBot").text


def test_checker_one_shot_and_repeat_with_cooldown():
    s, sent = fresh(), []
    s.add_alert("1", "AAPL", "above", 205)                 # fires, then deleted
    s.add_alert("1", "AAPL", "above", 300)                 # not reached
    s.add_alert("2", "BTC-USD", "below", 40000, repeat=True)
    s.add_alert("2", "TSLA", "move", 5)                    # moved only 0.4%
    send = lambda chat, text: sent.append((chat, text))  # noqa: E731

    assert checker.run(s, PRICES, send, cooldown_minutes=60, now=1000) == 2
    assert sent[0] == ("1", "🔺 AAPL is 210.00 (+5.00% today)\nYour alert: above 205.00\n(one-time alert, now removed)")
    assert sent[1][0] == "2" and "🔻 BTC-USD is 39,000.00" in sent[1][1]
    assert [a["value"] for a in s.alerts("1")] == [300]
    assert checker.run(s, PRICES, send, cooldown_minutes=60, now=1000 + 30 * 60) == 0   # inside cooldown
    assert checker.run(s, PRICES, send, cooldown_minutes=60, now=1000 + 61 * 60) == 1   # repeats after it


def test_move_alert():
    s, sent = fresh(), []
    s.add_alert("1", "BTC-USD", "move", 5)
    checker.run(s, PRICES, lambda c, t: sent.append(t), now=1)
    assert sent and sent[0].startswith("⚡ BTC-USD is 39,000.00 (-7.14% today)")


def test_news_first_check_is_silent_then_only_new_headlines():
    s, sent = fresh(), []
    assert "Watching news" in commands.handle(s, PRICES, "1", "/news add Nvidia").text
    assert "Already watching" in commands.handle(s, PRICES, "1", "/news add Nvidia").text
    feed = [[{"title": "Old A", "link": "a"}, {"title": "Old B", "link": "b"}],
            [{"title": "New C", "link": "c"}, {"title": "Old A", "link": "a"}],
            [{"title": "D", "link": "d"}, {"title": "E", "link": "e"}]]          # all-new batch must still send
    fetch = lambda kw, lang="en": feed.pop(0)  # noqa: E731
    send = lambda chat, text, buttons=None: sent.append((text, buttons))  # noqa: E731
    assert news.run(s, send, fetch) == 0
    assert news.run(s, send, fetch) == 1 and sent == [("📰 Nvidia\nNew C", [[("Read ↗", "c")]])]
    assert news.run(s, send, fetch) == 2


def test_news_rss_parse():
    xml = """<rss><channel><item><title>Big news</title><link>https://n/1</link><source>Reuters</source></item>
             </channel></rss>"""
    assert news.parse(xml) == [{"title": "Big news", "link": "https://n/1", "source": "Reuters", "published": None}]


class FakeTG:
    def __init__(self):
        self.sent, self.answers = [], []

    def send(self, chat_id, text, buttons=None):
        self.sent.append((chat_id, text, buttons))

    def answer_callback(self, cid, text=""):
        self.answers.append(text)


def test_updates_routing_and_allowlist():
    s, tg = fresh(), FakeTG()
    bot.process_update({"message": {"chat": {"id": 7}, "text": "/add AAPL below 100"}}, s, PRICES, tg, {"7"})
    bot.process_update({"message": {"chat": {"id": 8}, "text": "/help"}}, s, PRICES, tg, {"7"})   # not allowed
    assert len(tg.sent) == 1 and tg.sent[0][1].startswith("✅ Alert #1")
    bot.process_update({"callback_query": {"id": "q", "data": "rm:1", "message": {"chat": {"id": 7}}}},
                       s, PRICES, tg, {"7"})
    assert tg.answers == ["🗑 Removed alert #1."] and s.alerts("7") == []


def test_telegram_client_sends_correct_params(monkeypatch):
    """getUpdates has its own 'timeout' parameter; it must not clash with the HTTP timeout."""
    import json

    import requests

    from alertbot.telegram import Telegram

    calls = []

    class Resp:
        status_code, headers = 200, {}

        def raise_for_status(self):
            pass

        def json(self):
            return {"ok": True, "result": [{"update_id": 1}]}

    def fake_post(url, data=None, timeout=None):
        calls.append((url.rsplit("/", 1)[1], data, timeout))
        return Resp()

    monkeypatch.setattr(requests, "post", fake_post)
    tg = Telegram("T")
    assert tg.updates(5, timeout=20) == [{"update_id": 1}]
    method, data, http_timeout = calls[-1]
    assert method == "getUpdates" and data["timeout"] == 20 and data["offset"] == 5 and http_timeout == 50
    tg.send(1, "hi", [[("❌", "rm:1")]])
    assert json.loads(calls[-1][1]["reply_markup"]) == {"inline_keyboard": [[{"text": "❌", "callback_data": "rm:1"}]]}
    tg.set_commands([("add", "New alert")])
    assert calls[-1][0] == "setMyCommands"


def test_webhook_formats_and_forwards():
    import json
    import urllib.request

    from alertbot import webhook

    got = []
    srv = webhook.start(0, "s3cret", got.append)
    port = srv.server_address[1]
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # talk to localhost directly

    def post(path, body):
        req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=body.encode(), method="POST")
        try:
            return opener.open(req, timeout=5).status
        except urllib.error.HTTPError as e:
            return e.code

    try:
        assert post("/tv/s3cret", json.dumps({"ticker": "BTCUSDT", "price": "41000", "action": "buy"})) == 200
        assert post("/tv/s3cret/", "RSI crossed 30 on ETH") == 200
        assert post("/tv/wrong", "hack") == 404
    finally:
        srv.shutdown()
    assert got == ["🟢 Alert: BTCUSDT\nAction: buy\nPrice: 41000", "📈 Alert\nRSI crossed 30 on ETH"]
    assert webhook.format_alert('{"foo": 1}') == '📈 Alert\n{"foo": 1}'


def test_georgian_mode_and_lari():
    p = FakeProvider({"AAPL": Quote(210.0, 200.0), "BGEO.L": Quote(5000.0, 4900.0),
                      "GEL=X": Quote(2.7), "GBPUSD=X": Quote(1.25)})
    s, sent = fresh(), []
    assert commands.handle(s, p, "1", "/lang de").text.startswith("Format")
    r = commands.handle(s, p, "1", "/lang ka")
    assert r.text.startswith("🇬🇪 ენა: ქართული\n\n👋 გამარჯობა!")
    assert commands.handle(s, p, "1", "/price aapl").text == "AAPL: 210.00 (+5.00% დღეს)\n≈ 567.00 ₾"
    assert commands.handle(s, p, "1", "/price bgeo").text.endswith("≈ 168.75 ₾")       # 5000 pence = £50 = $62.50
    assert commands.handle(s, p, "1", "/add BGEO above 4000").text == "✅ შეტყობინება #1: BGEO.L 4,000.00-ზე მეტი (ერთჯერადი)"
    assert commands.handle(s, p, "1", "/count").text == "გაქვს 1 შეტყობინება."
    assert commands.handle(s, p, "2", "/count").text == "You have 0 alert(s)."          # others stay English
    assert commands.handle(s, p, "2", "/price aapl").text == "AAPL: 210.00 (+5.00% today)"
    checker.run(s, p, lambda c, t: sent.append((c, t)))
    assert sent == [("1", "🔺 BGEO.L: ახლა 5,000.00 (≈ 168.75 ₾) (+2.04% დღეს)\n"
                          "შენი პირობა: 4,000.00-ზე მეტი\n(ერთჯერადი შეტყობინება იყო და წაიშალა)")]


def test_georgian_telegram_app_defaults_to_georgian():
    s = fresh()

    class TG:
        def __init__(self):
            self.out = []

        def send(self, chat_id, text, buttons=None):
            self.out.append(text)

    tg = TG()
    bot.process_update({"message": {"chat": {"id": 5}, "from": {"language_code": "ka"}, "text": "/count"}},
                       s, PRICES, tg, set())
    assert tg.out == ["გაქვს 0 შეტყობინება."]


def test_names_and_lowercase_work():
    p = FakeProvider({"AAPL": Quote(210.0), "BTC-USD": Quote(43800.0), "GC=F": Quote(3640.0), "GEL=X": Quote(2.7)})
    s = fresh()
    assert commands.handle(s, p, "1", "/price aapl").text == "AAPL: 210.00"
    assert commands.handle(s, p, "1", "/price Apple").text == "AAPL: 210.00"
    assert commands.handle(s, p, "1", "/price btc").text == "BTC-USD: 43,800.00"
    commands.handle(s, p, "1", "/lang ka")
    assert commands.handle(s, p, "1", "/price ბიტკოინი").text == "BTC-USD: 43,800.00\n≈ 118,260.00 ₾"
    assert commands.handle(s, p, "1", "/price ოქრო").text == "GC=F: 3,640.00\n≈ 9,828.00 ₾"
    assert commands.handle(s, p, "1", "/add bitcoin below 40000").text.startswith("✅ შეტყობინება #1: BTC-USD")


def test_georgian_company_names_and_search():
    p = FakeProvider({"MSFT": Quote(480.0), "BGEO.L": Quote(5000.0), "NFLX": Quote(900.0)})
    s = fresh()
    assert commands.handle(s, p, "1", "/price მაიკროსოფტი").text == "MSFT: 480.00"
    assert commands.handle(s, p, "1", "/price საქართველოს ბანკი").text == "BGEO.L: 5,000.00"
    assert commands.handle(s, p, "1", "/price netflix").text == "NFLX: 900.00"      # found by search
    assert commands.handle(s, p, "1", "/price MSFT").text == "MSFT: 480.00"         # codes skip the search
    assert commands.handle(s, p, "1", "/price nothinglikethis").text == "No price for NOTHINGLIKETHIS."


def test_georgian_commands():
    p = FakeProvider({"GC=F": Quote(3640.0), "BTC-USD": Quote(43800.0)})
    s = fresh()
    assert commands.handle(s, p, "1", "/ფასი ოქრო").text == "GC=F: 3,640.00"
    assert commands.handle(s, p, "1", "/fasi gold").text == "GC=F: 3,640.00"
    assert commands.handle(s, p, "1", "/დამატება ბიტკოინი ქვემოთ 40000").text.startswith("✅ Alert #1: BTC-USD below")
    assert commands.handle(s, p, "1", "/რაოდენობა").text == "You have 1 alert(s)."
    assert commands.handle(s, p, "1", "/სია").text.startswith("Your alerts:")


def test_bm_ge_and_georgian_news_edition():
    assert news.query_for("bm.ge") == "site:bm.ge" and news.query_for("BMG") == "site:bm.ge"
    assert news.query_for("Nvidia") == "Nvidia"
    s, asked = fresh(), []
    commands.handle(s, PRICES, "1", "/lang ka")
    commands.handle(s, PRICES, "1", "/news add bm.ge")
    news.run(s, lambda c, t, b=None: None, lambda kw, lang: asked.append((kw, lang)) or [])
    assert asked == [("bm.ge", "ka")]


def test_chain_provider_falls_through_and_keeps_search():
    from alertbot.prices import ChainProvider
    a = FakeProvider({"BTC-USD": Quote(1.0)})
    b = FakeProvider({"BTC-USD": Quote(99.0), "AAPL": Quote(2.0)})
    chain = ChainProvider(a, b)
    assert {k: v.price for k, v in chain.quotes(["BTC-USD", "AAPL", "NOPE"]).items()} == {"BTC-USD": 1.0, "AAPL": 2.0}
    assert chain.lookup("netflix") == "NFLX"


def test_alert_says_from_to_when_and_why():
    s, sent = fresh(), []
    p1 = FakeProvider({"AAPL": Quote(150.0, 151.0)})
    commands.handle(s, p1, "1", "/add AAPL below 145")
    p2 = FakeProvider({"AAPL": Quote(140.0, 151.0)})
    why = lambda sym, lang: {"title": "Apple slides on iPhone delay", "source": "Reuters", "link": "https://x/y"}  # noqa
    checker.run(s, p2, lambda c, txt, b=None: sent.append((txt, b)), why=why, tz="UTC")
    text, buttons = sent[0]
    assert text.startswith("🔻 AAPL fell from 150.00 to 140.00 (-6.67%)\n")
    assert " · now " in text and "Your alert: below 145.00" in text
    assert text.endswith("📰 Why? Latest news:\nApple slides on iPhone delay (Reuters)")
    assert buttons == [[("Read ↗", "https://x/y")]]


def test_news_title_source_split_and_why():
    assert news.split_source("Anthropic buys chips - Reuters", "Reuters") == ("Anthropic buys chips", "Reuters")
    got = news.why("AAPL", fetch_fn=lambda q, lang, n: [{"title": f"{q} falls - CNN", "link": "l", "source": "CNN"}])
    assert got == {"title": "apple stock falls", "source": "CNN", "link": "l"}


def test_did_you_mean_for_typos():
    p = FakeProvider({"BTC-USD": Quote(43800.0), "NVDA": Quote(123.0)})
    s = fresh()
    r = commands.handle(s, p, "1", "/price btcoin")
    assert r.text.startswith("🤔 I don't know “btcoin”") and r.buttons[0] == [("bitcoin", "cmd:/price bitcoin")]
    assert commands.handle(s, p, "1", "/price bt coin").buttons[0][0][0] == "bitcoin"
    r = commands.handle(s, p, "1", "/add nvidiaa below 120 repeat")
    assert r.buttons[0] == [("nvidia", "cmd:/add nvidia below 120 repeat")]
    assert commands.handle(s, p, "1", "/price NVDA").text == "NVDA: 123.00"          # real codes never ask

    class TG:
        out = []

        def answer_callback(self, *a): pass

        def send(self, chat_id, text, buttons=None): self.out.append(text)

    tg = TG()
    bot.process_update({"callback_query": {"id": "x", "data": "cmd:/price bitcoin",
                                           "message": {"chat": {"id": 1}}}}, s, p, tg, set())
    assert tg.out == ["BTC-USD: 43,800.00"]


def test_morning_digest():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from alertbot import digest
    p = FakeProvider({"BTC-USD": Quote(44000.0, 43000.0), "NVDA": Quote(123.0, 125.0)})
    s, sent = fresh(), []
    assert commands.handle(s, p, "1", "/digest now").text.startswith("Nothing to show")
    commands.handle(s, p, "1", "/add bitcoin below 40000")
    commands.handle(s, p, "1", "/add nvidia below 100")
    assert commands.handle(s, p, "1", "/digest 08:30", now=datetime(2026, 12, 17, 12, 0)).text.startswith(
        "☀️ Morning digest on: every day at 08:30")
    tz = ZoneInfo("Asia/Tbilisi")
    head = lambda sym, lang: {"title": f"{sym} news", "source": "CNN"}  # noqa: E731
    assert digest.run(s, p, lambda c, txt: sent.append(txt), headline=head,
                      now=datetime(2026, 12, 18, 8, 0, tzinfo=tz)) == 0              # too early
    assert digest.run(s, p, lambda c, txt: sent.append(txt), headline=head,
                      now=datetime(2026, 12, 18, 8, 31, tzinfo=tz)) == 1
    assert digest.run(s, p, lambda c, txt: sent.append(txt), headline=head,
                      now=datetime(2026, 12, 18, 9, 0, tzinfo=tz)) == 0              # once a day
    assert "BTC-USD: 44,000.00 ▲ +2.33%" in sent[0] and "📰 NVDA news (CNN)" in sent[0]
    assert commands.handle(s, p, "1", "/digest off").text == "Morning digest off."


def test_undelivered_alerts_are_kept_and_retried():
    s = fresh()
    s.add_alert("1", "AAPL", "above", 205)
    s.add_alert("1", "BTC-USD", "below", 40000, repeat=True)
    assert checker.run(s, PRICES, lambda c, t: False, now=1000) == 0
    assert len(s.alerts()) == 2 and all(a["last_fired"] is None for a in s.alerts())
    assert checker.run(s, PRICES, lambda c, t: True, now=1060) == 2                  # next check delivers them
    assert [a["symbol"] for a in s.alerts()] == ["BTC-USD"]                          # one-time alert now removed


def test_deliver_retries_outages_but_not_refusals():
    import requests

    class TG:
        error = None

        def send(self, *a):
            if self.error:
                raise self.error

    def refused(status):
        r = requests.Response()
        r.status_code = status
        return requests.HTTPError("refused", response=r)

    tg = TG()
    assert bot.deliver(tg, "1", "hi") is True
    for error, done in ((requests.ConnectionError("down"), False), (refused(502), False), (refused(429), False),
                        (refused(403), True), (refused(400), True)):
        tg.error = error
        assert bot.deliver(tg, "1", "hi") is done


def test_bot_token_never_appears_in_errors(monkeypatch):
    import traceback

    import pytest
    import requests

    from alertbot import net
    from alertbot.telegram import Telegram

    def forbidden(url, **kw):
        r = requests.Response()
        r.status_code, r.reason, r.url = 403, "Forbidden", url
        return r

    def down(url, **kw):
        raise requests.ConnectionError(f"Max retries exceeded with url: {url}")

    tg = Telegram("123:SECRET")
    monkeypatch.setattr(net.time, "sleep", lambda s: None)
    for fake, kind, status in ((forbidden, requests.HTTPError, 403), (down, requests.ConnectionError, None)):
        monkeypatch.setattr(requests, "post", fake)
        with pytest.raises(kind) as err:
            tg.send("1", "hi")
        assert "SECRET" not in "".join(traceback.format_exception(err.value))        # what log.exception prints
        assert getattr(err.value.response, "status_code", None) == status            # the main loop needs the status


def test_nbg_asks_for_all_currencies(monkeypatch):
    from alertbot import prices

    def fake_get(url, **kw):
        if kw.get("params"):                                # the real API answers [] to "USD,GBP"
            return []
        return [{"currencies": [{"code": "AED", "quantity": 10, "rate": 7.0}, {"code": "GBP", "quantity": 1, "rate": 3.4},
                                {"code": "USD", "quantity": 1, "rate": 2.72}]}]

    monkeypatch.setattr(prices, "_get", fake_get)
    q = prices.NBGProvider().quotes(["GEL=X", "GBPUSD=X"])
    assert q["GEL=X"].price == 2.72 and round(q["GBPUSD=X"].price, 4) == 1.25


def test_digest_on_waits_for_tomorrow_and_keeps_chosen_time():
    from datetime import datetime

    from alertbot import digest

    def at(day, hour, minute=0):
        return datetime(2026, 12, day, hour, minute)

    def sent(store, now):
        return digest.run(store, PRICES, lambda c, t: None, now=now)

    s = fresh()
    commands.handle(s, PRICES, "1", "/add AAPL above 300")
    commands.handle(s, PRICES, "1", "/digest on", now=at(17, 20))
    assert sent(s, at(17, 20, 1)) == 0 and sent(s, at(18, 9)) == 1                   # not tonight, tomorrow at 09:00
    commands.handle(s, PRICES, "1", "/digest 21:30", now=at(18, 10))
    assert "21:30" in commands.handle(s, PRICES, "1", "/digest on", now=at(18, 11)).text
    assert sent(s, at(18, 12)) == 0 and sent(s, at(18, 21, 30)) == 1                 # later today still comes today
    commands.handle(s, PRICES, "1", "/digest on", now=at(18, 22))
    assert sent(s, at(18, 22)) == 0                                                  # no second one the same day


def test_add_accepts_names_with_spaces():
    p = FakeProvider({"BGEO.L": Quote(5000.0), "BTC-USD": Quote(43800.0)})
    s = fresh()
    assert commands.handle(s, p, "1", "/add საქართველოს ბანკი above 4000").text.startswith("✅ Alert #1: BGEO.L above")
    assert "(repeats)" in commands.handle(s, p, "1", "/დამატება საქართველოს ბანკი ქვემოთ 4000 გამეორება").text
    assert commands.handle(s, p, "1", "/add bt coin below 40000").buttons[0] == [
        ("bitcoin", "cmd:/add bitcoin below 40000")]
    assert commands.handle(s, p, "1", "/add above 4000").text.startswith("Format:")


def test_add_rejects_nan_and_infinity():
    s = fresh()
    for bad in ("nan", "inf", "-inf", "1e999"):
        assert commands.handle(s, PRICES, "1", f"/add AAPL above {bad}").text.startswith("Format:")
    assert s.alerts() == []


LARI = FakeProvider({"USD/GEL": Quote(2.7183, 2.7100), "EUR/GEL": Quote(2.9512, 2.9600)})


def test_nbg_answers_dollar_and_euro_with_daily_change(monkeypatch):
    from alertbot import prices

    monkeypatch.setattr(prices, "_get", lambda url, **kw: [{"currencies": [
        {"code": "USD", "quantity": 1, "rate": 2.7183, "diff": 0.0083},
        {"code": "EUR", "quantity": 1, "rate": 2.9512, "diff": -0.0088},
        {"code": "JPY", "quantity": 100, "rate": 1.8}]}])
    q = prices.NBGProvider().quotes(["USD/GEL", "EUR/GEL", "AAPL"])
    assert set(q) == {"USD/GEL", "EUR/GEL"}                                         # AAPL is left for others
    assert q["USD/GEL"].price == 2.7183 and round(q["USD/GEL"].prev_close, 4) == 2.71
    assert round(q["EUR/GEL"].change_pct, 2) == -0.3
    assert prices.NBGProvider().quotes(["AAPL"]) == {}                              # no request for nothing


def test_nbg_without_diff_still_gives_rate(monkeypatch):
    from alertbot import prices

    monkeypatch.setattr(prices, "_get", lambda url, **kw: [{"currencies": [{"code": "USD", "rate": 2.72}]}])
    q = prices.NBGProvider().quotes(["USD/GEL"])
    assert q["USD/GEL"].price == 2.72 and q["USD/GEL"].change_pct is None


def test_lari_rate_price_in_english_and_georgian():
    s = fresh()
    assert commands.handle(s, LARI, "1", "/price dollar").text == (
        "💵 USD/GEL: 1 USD = 2.7183 ₾ (+0.31% today)\nNational Bank of Georgia official rate")
    assert commands.handle(s, LARI, "1", "/price დოლარი").text.startswith("💵 USD/GEL: 1 USD = 2.7183 ₾")
    commands.handle(s, LARI, "1", "/lang ka")
    assert commands.handle(s, LARI, "1", "/price ევრო").text == (
        "💵 ევრო: 1 EUR = 2.9512 ₾ (-0.30% დღეს)\nსაქართველოს ეროვნული ბანკის ოფიციალური კურსი")
    assert commands.handle(s, LARI, "1", "/ფასი დოლარი").text.startswith("💵 დოლარი: 1 USD = 2.7183 ₾")
    assert "≈" not in commands.handle(s, LARI, "1", "/price eur").text              # no lari-to-lari conversion


def test_lari_rate_alerts_add_list_and_fire():
    s, sent = fresh(), []
    assert commands.handle(s, LARI, "1", "/add დოლარი above 2.715").text == (
        "✅ Alert #1: USD/GEL above 2.7150 (one-time)")
    commands.handle(s, LARI, "2", "/lang ka")
    assert commands.handle(s, LARI, "2", "/დამატება ევრო ქვემოთ 2.96 გამეორება").text == (
        "✅ შეტყობინება #2: EUR/GEL 2.9600-ზე ნაკლები (მეორდება)")
    assert "#2 EUR/GEL 2.9600-ზე ნაკლები 🔁" in commands.handle(s, LARI, "2", "/list").text
    assert checker.run(s, LARI, lambda c, t: sent.append((c, t)), now=1000) == 2
    assert ("1", "🔺 USD/GEL is 2.7183 (+0.31% today)\nYour alert: above 2.7150\n"
                 "(one-time alert, now removed)") in sent
    ka = next(t for c, t in sent if c == "2")
    assert ka.startswith("🔻 EUR/GEL: ახლა 2.9512 (-0.30% დღეს)") and "2.9600-ზე ნაკლები" in ka
    assert "₾)" not in ka                                                           # no "≈ ₾" for a lari rate


def test_lari_rate_move_alert_and_unknown_spelling():
    s = fresh()
    assert commands.handle(s, LARI, "1", "/add euro move 0.2").text == "✅ Alert #1: EUR/GEL moves 0.2% in a day (one-time)"
    r = commands.handle(s, LARI, "1", "/price დოლარ")                              # typo → suggestion button
    assert r.buttons and r.buttons[0] == [("დოლარი", "cmd:/price დოლარი")]


def test_lari_rates_have_no_news_headline():
    from alertbot import digest

    p = FakeProvider({"USD/GEL": Quote(2.7183, 2.71), "AAPL": Quote(210.0, 200.0)})
    s, sent, asked = fresh(), [], []

    def headline(sym, lang):
        asked.append(sym)
        return {"title": "Some story", "source": "CNN", "link": "https://x/y"}

    s.add_alert("1", "USD/GEL", "above", 2.7, repeat=True)
    s.add_alert("1", "AAPL", "above", 205, repeat=True)
    assert checker.run(s, p, lambda c, t, b=None: sent.append(t), now=1000, why=headline) == 2
    assert "Some story" not in sent[0] and "Some story" in sent[1]
    assert digest.build(s, p, "1", headline).count("Some story") == 1
    assert asked == ["AAPL", "AAPL"]


def test_repeat_lari_alert_waits_for_a_new_rate():
    s = fresh()
    s.add_alert("1", "USD/GEL", "above", 2.7, repeat=True)
    s.add_alert("1", "EUR/GEL", "move", 0.2, repeat=True)
    s.add_alert("1", "AAPL", "above", 205, repeat=True)

    def fired(usd, eur, hour):
        sent = []
        p = FakeProvider({"USD/GEL": Quote(usd, 2.71), "EUR/GEL": Quote(eur, 2.90), "AAPL": Quote(210.0, 200.0)})
        checker.run(s, p, lambda c, t: sent.append(t), now=1_000_000 + hour * 3601)
        return [next(x for x in ("USD/GEL", "EUR/GEL", "AAPL") if x in t) for t in sent]

    assert fired(2.7183, 2.95, 0) == ["USD/GEL", "EUR/GEL", "AAPL"]
    assert fired(2.7183, 2.95, 1) == ["AAPL"]                                       # same rates: stocks still repeat
    assert fired(2.7201, 2.95, 2) == ["USD/GEL", "AAPL"]                            # new dollar rate only


# ---------- button menu ----------

MARKET = FakeProvider({"USD/GEL": Quote(2.5857, 2.5861), "EUR/GEL": Quote(2.7688, 2.7697), "GEL=X": Quote(2.5857),
                       "BTC-USD": Quote(45000.0, 44000.0), "AAPL": Quote(210.0, 200.0)})


class Chat:
    """A pretend private chat: say() types a message, press() taps the button with that label."""

    def __init__(self, store=None, chat_id=5, provider=MARKET):
        self.s, self.id, self.p, self.sent, self.keyboard = store or fresh(), chat_id, provider, [], None

    def send(self, chat_id, text, buttons=None, keyboard=None):
        self.sent.append((text, buttons or []))
        self.keyboard = keyboard or self.keyboard

    def answer_callback(self, cid, text=""):
        pass

    def say(self, text):
        bot.process_update({"message": {"chat": {"id": self.id}, "text": text}}, self.s, self.p, self, set())
        return self.sent[-1][0] if self.sent else None

    def press(self, label):
        data = next(d for row in self.sent[-1][1] for l, d in row if label in l)  # noqa: E741
        assert len(data.encode()) <= 64                                              # Telegram's limit
        bot.process_update({"callback_query": {"id": "q", "data": data, "message": {"chat": {"id": self.id}}}},
                           self.s, self.p, self, set())
        return self.sent[-1][0]


def test_menu_new_alert_in_georgian_by_tapping():
    c = Chat()
    c.say("/lang ka")
    assert c.keyboard[0] == ["💵 კურსი", "🔔 ახალი შეტყობინება"]
    assert c.say("🔔 ახალი შეტყობინება") == "რას ვადევნო თვალი?"
    assert "2.5857 ₾" in c.press("დოლარი")
    assert "მაგ. 2.64" in c.press("ზემოთ")
    assert c.say("ორი") == "დაწერე მხოლოდ რიცხვი, მაგალითად: 2.80"                         # still waiting for a number
    assert c.say("2,80") == "✅ შეტყობინება #1: USD/GEL 2.8000-ზე მეტი (ერთჯერადი)"
    assert c.press("გამეორება") == "🔁 შეტყობინება #1 ახლა განმეორებადია."
    assert [(a["symbol"], a["kind"], a["value"], a["repeat"]) for a in c.s.alerts("5")] == [("USD/GEL", "above", 2.8, 1)]
    n = len(c.sent)
    c.say("3")                                                                       # finished: numbers do nothing
    assert len(c.sent) == n


def test_menu_other_symbol_typo_and_cancel():
    c = Chat()
    c.say("/start")
    c.say("🔔 New alert")
    c.press("Something else")
    assert "can't find" in c.say("zzzzqqq")
    assert c.say("btcoin").startswith("🤔")
    assert "$45,000.00" in c.press("bitcoin")
    c.press("Below")
    assert c.press("Cancel") == "Cancelled."
    n = len(c.sent)
    c.say("40000")
    assert len(c.sent) == n and c.s.alerts() == []
    c.say("/add")
    c.press("Something else")
    c.say("apple")
    c.press("Moves by")
    assert c.say("5%").startswith("✅ Alert #1: AAPL moves 5% in a day")


def test_menu_command_or_menu_button_ends_a_half_finished_step():
    for escape in ("/count", "📋 My alerts"):
        c = Chat()
        c.say("/add")
        c.press("Dollar")
        c.press("Above")
        c.say(escape)
        c.say("2.80")
        assert c.s.alerts() == []


def test_menu_rates_digest_news_and_language():
    c = Chat()
    assert c.say("/price").startswith("💵 Dollar: 2.5857 ₾ (-0.02% today)") and "Gold" not in c.sent[-1][0]
    assert Chat(provider=FakeProvider({})).say("💵 Rates").startswith("I can't get the rates")
    assert "Now: off" in c.say("/digest")                                            # looking doesn't switch it on
    assert c.s.digest_time("5") is None
    assert "08:00" in c.press("08:00") and c.s.digest_time("5") == "08:00"
    assert "Now: on, 08:00" in c.say("☀️ Morning summary")
    assert c.press("Turn off") == "Morning digest off."
    c.say("📰 News")
    c.press("Add a word")
    assert "“Nvidia”" in c.say("Nvidia")
    assert "• Nvidia" in c.say("/news")
    c.press("❌ Nvidia")
    assert c.s.news("5") == []
    c.say("🌐 ენა / Language")
    c.press("ქართული")
    assert c.s.lang("5") == "ka" and c.keyboard[0][0] == "💵 კურსი"


def test_menu_chats_are_separate_and_groups_get_no_keyboard():
    s = fresh()
    a, b, group = Chat(s, 5), Chat(s, 6), Chat(s, -100)
    a.say("/add")
    a.press("Dollar")
    a.press("Above")
    b.say("2.80")
    assert b.sent == [] and s.alerts() == []                                         # b's number isn't a's answer
    a.say("2.80")
    from alertbot import menu
    assert "No alert #1" in menu.tap(s, MARKET, "6", "rep:1").text
    group.say("/start")
    assert group.sent and group.keyboard is None


def test_numbers_with_decimal_commas():
    n = commands._number
    assert (n("2,80"), n("40,000"), n("1,234,567.5"), n("40 000"), n("2.80 ₾"), n("$5")) == (
        2.8, 40000, 1234567.5, 40000, 2.8, 5)
    assert n("1.000,50") == 1000.5 and n("1,000.50") == 1000.5
    assert n("2,715") == 2715 and n("2,715", decimal_comma=True) == 2.715
    s = fresh()
    assert "USD/GEL above 2.7150" in commands.handle(s, MARKET, "1", "/add dollar above 2,715").text


def test_telegram_keyboard_format(monkeypatch):
    import json

    from alertbot.telegram import Telegram

    calls, tg = [], Telegram("T")
    monkeypatch.setattr(tg, "call", lambda method, **kw: calls.append(kw))
    tg.send(1, "hi", keyboard=[["A", "B"]])
    assert json.loads(calls[0]["reply_markup"])["keyboard"] == [[{"text": "A"}, {"text": "B"}]]
    tg.set_commands(commands.MENU_KA, lang="ka")
    assert calls[1]["language_code"] == "ka"
    assert [c for c, _ in commands.MENU] == [c for c, _ in commands.MENU_KA]


class GroupTG:
    """Fake Telegram for group tests: admins are listed by user id."""
    def __init__(self, admins=()):
        self.out, self.admins, self.answers = [], set(admins), []

    def send(self, chat_id, text, buttons=None, keyboard=None):
        self.out.append((chat_id, text))

    def is_admin(self, chat_id, user_id):
        return user_id in self.admins

    def answer_callback(self, cid, text=""):
        self.answers.append(text)


def _group_msg(text, user_id, lang="en"):
    return {"message": {"chat": {"id": -100, "type": "supergroup", "title": "WealthyEye"},
                        "from": {"id": user_id, "language_code": lang}, "text": text}}


def test_group_mode_admins_change_everyone_reads():
    s, tg = fresh(), GroupTG(admins={1})
    p = FakeProvider({"BTC-USD": Quote(43800.0)})
    bot.process_update({"my_chat_member": {"chat": {"id": -100, "type": "supergroup", "title": "WealthyEye"},
                                           "from": {"id": 1, "language_code": "ka"},
                                           "new_chat_member": {"status": "member"}}}, s, p, tg, set())
    assert tg.out[-1][1].startswith("👋 გამარჯობა ყველას")                     # welcome, in the adder's language
    bot.process_update(_group_msg("/add bitcoin below 40000", 2), s, p, tg, set())
    assert "ადმინებს" in tg.out[-1][1] and s.alerts("-100") == []               # member: refused
    bot.process_update(_group_msg("/add bitcoin below 40000", 1), s, p, tg, set())
    assert len(s.alerts("-100")) == 1                                          # admin: allowed
    bot.process_update(_group_msg("/price bitcoin", 2), s, p, tg, set())
    assert tg.out[-1][1].startswith("BTC-USD")                                 # anyone can read
    n = len(tg.out)
    bot.process_update(_group_msg("just chatting about bitcoin", 2), s, p, tg, set())
    assert len(tg.out) == n                                                    # normal chat is ignored
    bot.process_update({"callback_query": {"id": "c", "data": "new", "from": {"id": 2},
                                           "message": {"chat": {"id": -100, "type": "supergroup"}}}},
                       s, p, tg, set())
    assert tg.answers and len(tg.out) == n                                     # member buttons refused


def test_stats_only_for_owner():
    s, tg = fresh(), GroupTG()
    p = FakeProvider({"BTC-USD": Quote(43800.0)})
    bot.process_update({"message": {"chat": {"id": 7, "type": "private"}, "from": {"id": 7, "language_code": "ka"},
                                    "text": "/add bitcoin below 40000"}}, s, p, tg, set())
    bot.process_update(_group_msg("/price bitcoin", 3), s, p, tg, set())
    bot.process_update({"message": {"chat": {"id": 9, "type": "private"}, "text": "/stats"}}, s, p, tg, set(), owners={"8"})
    assert tg.out[-1][0] != "9" or "stats" not in tg.out[-1][1].lower()         # stranger: silence
    bot.process_update({"message": {"chat": {"id": 8, "type": "private"}, "text": "/stats"}}, s, p, tg, set(), owners={"8"})
    text = tg.out[-1][1]
    assert text.startswith("📊 Bot stats") and "people, 1 groups" in text and "BTC-USD (1)" in text
    assert "WealthyEye" in text and "Georgian: 1" in text
    bot.process_update({"message": {"chat": {"id": 8, "type": "private"}, "text": "/id"}}, s, p, tg, set())
    assert tg.out[-1][1] == "Your chat ID: 8"


def test_default_language_georgian_for_new_chats():
    s, tg = fresh(), GroupTG()
    p = FakeProvider({"BTC-USD": Quote(43800.0)})
    bot.process_update({"message": {"chat": {"id": 11, "type": "private"}, "from": {"language_code": "en"},
                                    "text": "/count"}}, s, p, tg, set(), default_lang="ka")
    assert tg.out[-1][1] == "გაქვს 0 შეტყობინება."
    s.set_lang("11", "en")                                                      # a later /lang en sticks
    bot.process_update({"message": {"chat": {"id": 11, "type": "private"}, "text": "/count"}},
                       s, p, tg, set(), default_lang="ka")
    assert tg.out[-1][1] == "You have 0 alert(s)."


def test_start_asks_for_language_first_time_only():
    s = fresh()
    r = commands.handle(s, PRICES, "21", "/start")
    assert r.text == "🌐 აირჩიე ენა · Choose your language"
    assert r.buttons == [[("🇬🇪 ქართული", "cmd:/lang ka"), ("🇬🇧 English", "cmd:/lang en")]]
    r = commands.handle(s, PRICES, "21", "/lang ka")
    assert r.text.startswith("🇬🇪 ენა: ქართული\n\n👋 გამარჯობა!") and r.keyboard
    assert commands.handle(s, PRICES, "21", "/start").text.startswith("👋 გამარჯობა!")   # no second picker
    assert commands.handle(s, PRICES, "-5", "/start").text.startswith("👋 Hi!")          # groups skip it


def _months(start_y, n):
    out, y, m = [], start_y, 1
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def test_whatif_monthly_and_once_in_both_languages():
    from datetime import date
    months = _months(2022, 4)
    btc = [{"month": mo, "close": c, "low": lo} for mo, c, lo in zip(months, [40000, 20000, 30000, 40000],
                                                                       [38000, 16000, 25000, 39000])]
    gel = [{"month": mo, "close": 2.5, "low": 2.5} for mo in months]
    p = FakeProvider({"BTC-USD": Quote(50000.0), "GEL=X": Quote(2.5)}, {"BTC-USD": btc, "GEL=X": gel})
    s = fresh()
    today = date(2022, 4, 30)
    from alertbot import whatif
    # 100 ₾ a month: units = 100/2.5 × (1/40000 + 1/20000 + 1/30000 + 1/40000) = 0.005333…; × 50000 × 2.5 = 667 ₾
    text = whatif.run(p, "bitcoin", "BTC-USD", "2022-01", 100, True, "en", "Bitcoin", today)
    assert text.startswith("🕰 If you'd put 100 ₾ into Bitcoin every month since January 2022:")
    assert "Put in: 400 ₾" in text and "Worth today: ≈ 667 ₾ (+67%)" in text
    assert "Toughest moment: in February 2022 your 200 ₾ was worth 150 ₾ (-25%)" in text
    assert "Biggest price drop along the way: -60%" in text and text.endswith("This is not advice.")
    ka = whatif.run(p, "ბიტკოინი", "BTC-USD", "2022-01", 100, True, "ka", "ბიტკოინი", today)
    assert ka.startswith("🕰 2022 წლის იანვრიდან ყოველთვე 100 ₾ რომ ჩაგედო ბიტკოინში:")
    assert "ყველაზე რთული მომენტი: 2022 წლის თებერვალში" in ka
    once = whatif.run(p, "bitcoin", "BTC-USD", "2022-02", 100, False, "en", "Bitcoin", today)
    assert once.startswith("🕰 If you'd put 100 ₾ into Bitcoin in February 2022:") and "(+150%)" in once
    assert whatif.parse(["bitcoin", "2022", "500"]) == ("bitcoin", "2022-01", 500.0, True)
    assert whatif.parse(["coca", "cola", "2021-6", "1000", "once"]) == ("coca cola", "2021-06", 1000.0, False)
    assert whatif.parse(["bitcoin", "500"]) is None
    assert commands.handle(s, p, "1", "/whatif").text.startswith("🕰 Time machine")
    assert whatif.into("ოქრო") == "ოქროში" and whatif.into("Apple") == "Apple-ში"


def test_whatif_command_end_to_end():
    months = _months(2022, 2)
    p = FakeProvider({"BTC-USD": Quote(50000.0), "GEL=X": Quote(2.5)},
                     {"BTC-USD": [{"month": m, "close": 40000, "low": 39000} for m in months],
                      "GEL=X": [{"month": m, "close": 2.5, "low": 2.5} for m in months]})
    s = fresh()
    commands.handle(s, p, "1", "/lang ka")
    r = commands.handle(s, p, "1", "/whatif bitcoin 2022 500")
    assert r.text.startswith("🕰 2022 წლის იანვრიდან ყოველთვე 500 ₾ რომ ჩაგედო ბიტკოინში:")
    assert "ჩადებული თანხა: 1,000 ₾" in r.text
    assert commands.handle(s, p, "1", "/whatif btcoin 2022 500").buttons[0] == [("bitcoin", "cmd:/whatif bitcoin 2022 500")]


def test_share_feedback_and_disclaimer():
    from urllib.parse import unquote
    from alertbot import i18n
    s, tg = fresh(), GroupTG()
    assert "not investment advice" in i18n.t("en", "welcome") and "საინვესტიციო რჩევა" in i18n.t("ka", "welcome")
    assert i18n.share_button("hi", "en") is None                                # no username yet: no button
    i18n.BOT["username"] = "PulseGE_bot"
    try:
        (label, url), = i18n.share_button("🕰 " + "ბიტკოინი " * 400, "ka")
        assert label == "📤 გაზიარება" and url.startswith("https://t.me/share/url?url=https%3A//t.me/PulseGE_bot")
        assert len(url) <= 1800 and unquote(url).endswith("…")                   # long text trimmed
        months = _months(2022, 2)
        p = FakeProvider({"BTC-USD": Quote(50000.0), "GEL=X": Quote(2.5)},
                         {"BTC-USD": [{"month": m, "close": 40000, "low": 39000} for m in months],
                          "GEL=X": [{"month": m, "close": 2.5, "low": 2.5} for m in months]})
        r = commands.handle(s, p, "1", "/whatif bitcoin 2022 500")
        assert r.buttons and r.buttons[0][0][0] == "📤 Share"
        sent = []
        commands.handle(s, p, "2", "/add bitcoin above 45000")
        checker.run(s, p, lambda c, txt, b=None: sent.append((txt, b)))
        assert sent and sent[0][1][0][0][0] == "📤 Share"                         # fired alerts get it too
    finally:
        i18n.BOT["username"] = ""
    bot.process_update({"message": {"chat": {"id": 5, "type": "private"}, "from": {"username": "dato"},
                                    "text": "/feedback add Tesla in lari"}}, s, PRICES, tg, set(), owners={"8"})
    assert tg.out[-2] == ("8", "💬 Feedback from @dato (5):\nadd Tesla in lari")
    assert tg.out[-1][0] == "5" and tg.out[-1][1].startswith("🙏")


def test_news_now_and_remove_by_name():
    s = fresh()
    feed = [{"title": "Oil jumps on supply fears - Reuters", "link": "https://r/1", "source": "Reuters"},
            {"title": "OPEC meets - CNN", "link": "https://c/2", "source": "CNN"}]
    r = commands._news_now("oil", "en", lambda q, lang, n: feed)
    assert r.text.startswith("📰 Latest on “oil”:\n\n1. Oil jumps on supply fears — Reuters")
    assert r.buttons == [[("1 ↗", "https://r/1"), ("2 ↗", "https://c/2")]]
    assert r.text.endswith("/news add oil")
    assert "„ნავთობი“" in commands._news_now("ნავთობი", "ka", lambda q, lang, n: []).text
    commands.handle(s, PRICES, "1", "/news add Nvidia")
    assert commands.handle(s, PRICES, "1", "/news remove nvidia").text == "🗑 Removed."
    assert commands.handle(s, PRICES, "1", "/news list").text.startswith("No news keywords")


def test_news_newest_first_and_fresh_only():
    now = 1_800_000_000
    items = [{"title": "Old", "link": "a", "published": now - 6 * 86400},
             {"title": "Three minutes", "link": "b", "published": now - 180},
             {"title": "Two hours", "link": "c", "published": now - 7200},
             {"title": "Two hours", "link": "c", "published": now - 7200}]
    got = news.newest(items, 5, max_age_hours=24, now=now)
    assert [i["title"] for i in got] == ["Three minutes", "Two hours"]                # sorted, deduped, no old
    xml = ("<rss><channel><item><title>T - CNN</title><link>l</link><source>CNN</source>"
           "<pubDate>Tue, 22 Dec 2026 16:50:00 GMT</pubDate></item></channel></rss>")
    assert news.parse(xml)[0]["published"] == 1797958200.0
    from alertbot.i18n import ago
    assert ago(now - 180, "en", now) == " · 3 min ago" and ago(now - 7200, "ka", now) == " · 2 სთ წინ"
    r = commands._news_now("anthropic", "en", lambda q, lang, n: [
        {"title": "Anthropic falls - Reuters", "link": "https://x", "source": "Reuters", "published": None}])
    assert "1. Anthropic falls — Reuters" in r.text


def test_news_add_several_with_commas():
    from alertbot.store import Store
    from alertbot.commands import add_news_topics
    st = Store(":memory:")
    r = add_news_topics(st, "1", "nvidia, bitcoin ,gold", "en")
    assert [x["keyword"] for x in st.news("1")] == ["nvidia", "bitcoin", "gold"]
    assert "nvidia, bitcoin, gold" in r.text
    r = add_news_topics(st, "1", "gold, lockheed martin", "en")
    assert "lockheed martin" in r.text and "Already watching: gold" in r.text


def test_nbg_gives_pound_in_lari(monkeypatch):
    from alertbot import prices
    monkeypatch.setattr(prices, "_get", lambda url, **kw: [{"currencies": [
        {"code": "USD", "quantity": 1, "rate": 2.70, "diff": 0.01},
        {"code": "GBP", "quantity": 1, "rate": 3.45, "diff": -0.02}]}])
    q = prices.NBGProvider().quotes(["GBP/GEL"])
    assert q["GBP/GEL"].price == 3.45 and round(q["GBP/GEL"].prev_close, 2) == 3.47
    from alertbot.i18n import resolve, ALIASES
    assert ALIASES["ფუნტი"] == "GBP/GEL" and ALIASES["pound"] == "GBP/GEL"


def test_convert_currencies_in_lari():
    from alertbot.store import Store
    from alertbot.commands import handle
    p = FakeProvider({"USD/GEL": Quote(2.70), "EUR/GEL": Quote(3.00), "GBP/GEL": Quote(3.50)})
    st = Store(":memory:")
    assert "50.00 € = 150.00 ₾" in handle(st, p, "1", "/convert 50 eur").text
    assert "100.00 ₾ = 33.33 €" in handle(st, p, "1", "100 lari to euro").text
    assert "$100.00 = £77.14" in handle(st, p, "1", "100 დოლარი ფუნტში").text
    r = handle(st, p, "1", "270 ₾").text                    # lari alone: all three
    assert "$100.00" in r and "90.00 €" in r and "£77.14" in r
    assert handle(st, p, "1", "hello there") is None         # ordinary text stays silent
    assert "50 eur" in handle(st, p, "1", "/convert").text   # no amount: show how
