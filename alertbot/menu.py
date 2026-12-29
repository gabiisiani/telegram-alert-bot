"""The button menu: everything the typed commands do, by tapping. Two kinds of buttons:
the keyboard under the chat (sends its label as a message) and buttons under a message (send `data`).
When a step needs typing (a number, a name), what we wait for is saved in users.pending."""
from .checker import describe
from .commands import Reply, _known, _number, handle
from .i18n import ALIASES, LANGS, LARI_PAIRS, TEXT, USD_PRICED, in_gel, money, resolve, suggest, t

# One-tap choices: symbol → (icon, name per language)
QUICK = {"USD/GEL": ("💵", {"en": "Dollar", "ka": "დოლარი"}), "EUR/GEL": ("💶", {"en": "Euro", "ka": "ევრო"}),
         "GBP/GEL": ("💷", {"en": "Pound", "ka": "ფუნტი"}),
         "BTC-USD": ("🪙", {"en": "Bitcoin", "ka": "ბიტკოინი"}), "GC=F": ("🥇", {"en": "Gold", "ka": "ოქრო"})}
ROWS = [["rates", "new"], ["list", "digest"], ["news", "lang"], ["help"]]
LABELS = {TEXT["btn_" + a][lang]: a for row in ROWS for a in row for lang in LANGS}


def keyboard(lang: str) -> list[list[str]]:
    return [[t(lang, "btn_" + a) for a in row] for row in ROWS]


def name(symbol: str, lang: str) -> str:
    if symbol not in QUICK:
        return symbol
    icon, names = QUICK[symbol]
    return f"{icon} {names[lang]}"


def show(symbol: str, price: float) -> str:
    """Price with its currency: 2.5857 ₾, $45,000.00, 5,000.00p (London)."""
    text = money(price, symbol)
    if symbol in LARI_PAIRS:
        return text + " ₾"
    if symbol.endswith(".L"):
        return text + "p"
    return "$" + text if symbol in USD_PRICED or symbol.endswith("-USD") or symbol.replace("-", "").isalpha() else text


def _cancel(lang: str) -> list[tuple[str, str]]:
    return [(t(lang, "btn_cancel"), "x")]


# ---------- screens ----------

def open_screen(action: str, store, provider, chat_id: str, lang: str) -> Reply:
    if action == "rates":
        return rates(provider, lang)
    if action == "new":
        return pick_symbol(lang)
    if action == "digest":
        return digest_panel(store, chat_id, lang)
    if action == "news":
        return news_panel(store, chat_id, lang)
    if action == "lang":
        return Reply(t(lang, "pick_lang"), [[("🇬🇪 ქართული", "cmd:/lang ka"), ("🇬🇧 English", "cmd:/lang en")]])
    return handle(store, provider, chat_id, "/" + action)        # list, help


def rates(provider, lang: str) -> Reply:
    quotes = provider.quotes(list(QUICK))
    lines = []
    for s in QUICK:
        q = quotes.get(s)
        if not q:
            continue
        ch = t(lang, "today", pct=q.change_pct) if q.change_pct is not None else ""
        gel = in_gel(s, q.price, provider) if lang == "ka" else None
        lines.append(f"{name(s, lang)}: {show(s, q.price)}{ch}" + (f"\n≈ {money(gel)} ₾" if gel else ""))
    return Reply("\n\n".join(lines) or t(lang, "rates_down"), [[(t(lang, "btn_new"), "new")]])


def pick_symbol(lang: str) -> Reply:
    b = [(name(s, lang), "a:" + s) for s in QUICK]
    return Reply(t(lang, "pick_symbol"), [b[:3], b[3:], [(t(lang, "btn_other"), "a:?")]])


def pick_kind(provider, symbol: str, lang: str) -> Reply:
    q = provider.quotes([symbol]).get(symbol)
    if not q:
        return Reply(t(lang, "no_price", sym=symbol))
    return Reply(t(lang, "pick_kind", name=name(symbol, lang), price=show(symbol, q.price)),
                 [[(t(lang, "btn_above"), f"k:above:{symbol}"), (t(lang, "btn_below"), f"k:below:{symbol}")],
                  [(t(lang, "btn_move"), f"k:move:{symbol}")], _cancel(lang)])


def ask_number(store, provider, chat_id: str, kind: str, symbol: str, lang: str) -> Reply:
    if kind == "move":
        ex = "0.5" if symbol in LARI_PAIRS else "5"
    else:
        q = provider.quotes([symbol]).get(symbol)
        if not q:
            return Reply(t(lang, "no_price", sym=symbol))
        x = q.price * (1.02 if kind == "above" else 0.98)
        ex = f"{x:.0f}" if x >= 1000 else f"{x:.2f}"
    store.set_pending(chat_id, f"num:{kind}:{symbol}")
    return Reply(f"{name(symbol, lang)}\n" + t(lang, "ask_" + kind, ex=ex), [_cancel(lang)])


def digest_panel(store, chat_id: str, lang: str) -> Reply:
    at = store.digest_time(chat_id)
    state = t(lang, "digest_state_on", time=at) if at else t(lang, "digest_state_off")
    times = [(("✅ " if h == at else "") + h, f"cmd:/digest {h}") for h in ("08:00", "09:00", "10:00")]
    last = [(t(lang, "btn_digest_now"), "cmd:/digest now")]
    if at:
        last.append((t(lang, "btn_digest_off"), "cmd:/digest off"))
    return Reply(t(lang, "digest_panel") + "\n\n" + state, [times, last])


def news_panel(store, chat_id: str, lang: str) -> Reply:
    rows = store.news(chat_id)
    text = t(lang, "news_head") + "\n" + "\n".join(f"• {r['keyword']}" for r in rows) if rows else t(lang, "news_none")
    buttons = [[(f"❌ {r['keyword'][:40]}", f"nrm:{r['id']}")] for r in rows]
    buttons.append([(t(lang, "btn_news_add"), "n:add")])
    if not any(r["keyword"].lower() == "bm.ge" for r in rows):
        buttons[-1].append(("➕ BM.ge", "cmd:/news add bm.ge"))
    return Reply(text, buttons)


# ---------- taps and typed answers ----------

def tap(store, provider, chat_id: str, data: str) -> Reply | None:
    """A button under a message was pressed."""
    lang = store.lang(chat_id) or "en"
    store.set_pending(chat_id, None)                        # a new tap replaces any half-finished step
    head, _, rest = data.partition(":")
    if data == "x":
        return Reply(t(lang, "cancelled"))
    if data == "new":
        return pick_symbol(lang)
    if data == "a:?":
        store.set_pending(chat_id, "sym")
        return Reply(t(lang, "ask_name"), [_cancel(lang)])
    if head == "a" and rest:
        return pick_kind(provider, rest, lang)
    if head == "k":
        kind, _, symbol = rest.partition(":")
        if kind in ("above", "below", "move") and symbol:
            return ask_number(store, provider, chat_id, kind, symbol, lang)
    if head == "rep" and rest.isdigit():
        n = int(rest)
        return Reply(t(lang, "repeat_on" if store.set_repeat(chat_id, n) else "not_found", n=n))
    if data == "n:add":
        store.set_pending(chat_id, "news")
        return Reply(t(lang, "ask_news"), [_cancel(lang)])
    if head == "nrm" and rest.isdigit():
        store.remove_news(chat_id, int(rest))
        return news_panel(store, chat_id, lang)
    return None


def typed(store, provider, chat_id: str, text: str, lang: str) -> Reply | None:
    """A message that isn't a command: a keyboard label, or the answer to our last question."""
    text = " ".join(text.split())
    if text in LABELS:
        store.set_pending(chat_id, None)
        return open_screen(LABELS[text], store, provider, chat_id, lang)
    pending = store.pending(chat_id)
    if not pending or not text:
        return None

    if pending == "news":
        store.set_pending(chat_id, None)
        from .commands import add_news_topics
        return add_news_topics(store, chat_id, text, lang)

    if pending == "sym":
        if not _known(provider, text):
            names = suggest(text)
            if names:
                return Reply(t(lang, "did_you_mean", q=text), [[(n, "a:" + ALIASES[n])] for n in names])
        symbol = resolve(text, provider)
        if not provider.quotes([symbol]).get(symbol):
            return Reply(t(lang, "name_unknown", q=text), [_cancel(lang)])
        store.set_pending(chat_id, None)
        return pick_kind(provider, symbol, lang)

    _, kind, symbol = pending.split(":", 2)
    value = _number(text, decimal_comma=symbol in LARI_PAIRS or kind == "move")
    if value is None or value <= 0:
        return Reply(t(lang, "bad_number"), [_cancel(lang)])
    q = provider.quotes([symbol]).get(symbol)
    if not q:
        return Reply(t(lang, "no_price", sym=symbol), [_cancel(lang)])
    store.set_pending(chat_id, None)
    return added_reply(store, chat_id, symbol, kind, value, False, q.price, lang)


def added_reply(store, chat_id: str, symbol: str, kind: str, value: float, repeat: bool, price: float,
                lang: str) -> Reply:
    n = store.add_alert(chat_id, symbol, kind, value, repeat, ref_price=price)
    buttons = [(t(lang, "remove_btn", id=n, sym=symbol), f"rm:{n}")]
    if not repeat:
        buttons.insert(0, (t(lang, "btn_repeat"), f"rep:{n}"))
    return Reply(t(lang, "added", id=n, sym=symbol, desc=describe(kind, value, lang, symbol))
                 + t(lang, "repeats" if repeat else "one_time"), [buttons])
