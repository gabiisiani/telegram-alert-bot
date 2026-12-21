# Telegram Alert Bot

![Tests](https://github.com/gabiisiani/telegram-alert-bot/actions/workflows/tests.yml/badge.svg)

A Telegram bot that alerts you when a stock or crypto price crosses your level, moves sharply, or shows up in the news. Each user has their own alerts. Runs on any small server with Docker, or as a systemd service.

<p align="center"><img src="docs/demo.gif" alt="Demo: adding alerts, listing them, and an alert firing in Telegram" width="420"></p>

```
/add AAPL above 200          🔺 AAPL is 201.35 (+1.2% today)
/add BTC-USD below 40000        Your alert: above 200.00
/add TSLA move 5 repeat
/list   → tap ❌ to remove
/count  → how many alerts you have
/news add Nvidia             📰 Nvidia: <headline> <link>
```

## Features

- **Price alerts:** above / below a level, or a daily move of X%
- **One-time or repeating** alerts, with a cooldown so repeats don't spam
- **TradingView → Telegram:** a webhook endpoint that turns TradingView alerts (plain text or JSON) into formatted Telegram messages
- **Georgian mode:** `/lang ka` switches replies to Georgian and adds prices in lari (₾); Georgian Telegram apps get Georgian automatically. Short names for Georgian companies in London: `/price BGEO`, `/price TBCG`
- **Lari exchange rates:** `/price dollar` or `/price დოლარი`, `/price euro` or `/price ევრო` give the National Bank of Georgia's official rate, and `/add დოლარი above 2.80` (or `move 0.5`) alerts when it crosses a level
- **Price sources:** Coinbase for crypto, Alpaca for US stocks (free keys), the National Bank of Georgia for lari; Yahoo only fills gaps and can be switched off with `USE_YAHOO=0`
- **Georgian news:** `/news add bm.ge` follows Business Media Georgia; Georgian users get Google News Georgia
- **Time machine:** `/whatif bitcoin 2022 500` shows what 500 ₾ a month since January 2022 would be worth today, the toughest moment along the way and the biggest drop (`once` for a single buy). History only, no advice
- **📤 Share button** on time-machine results and alerts: one tap sends it to a friend or group with the bot's link
- **`/feedback`** goes straight to the owner's Telegram (`OWNER_CHAT_IDS`)
- **Morning digest:** `/digest on` sends one summary a day (09:00 by default, `/digest 08:30` to change) with each watched symbol, its move and the top headline
- **News alerts** by keyword (Google News RSS), each headline sent once, no flood of old news when you add a keyword
- **Button menu:** rates, new alerts, your list, the morning digest, news and language all work by tapping, in English and Georgian; typed commands still work
- **Group mode:** add the bot to a Telegram group; it says hello, admins set alerts and the morning digest for everyone, members can check prices; ordinary chat is ignored
- **Owner stats:** `/stats` (only for `OWNER_CHAT_IDS`) shows users, groups, active chats and top symbols; `/id` shows your chat ID
- **`/` command menu** set up automatically, in both languages
- **Multi-user** with per-chat alerts, plus an optional allowlist (`ALLOWED_CHAT_IDS`)
- **SQLite** storage, survives restarts
- **Resilient:** retries dropped connections, timeouts, rate limits; keeps running through outages
- **Pluggable prices:** add or replace a source with any class that has a `quotes(symbols)` method
- **Tested** offline (pytest) and runs in CI

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # paste your bot token from @BotFather
pytest
python run.py
```

## Deploy on a server

**Docker** (recommended):
```bash
cp .env.example .env   # add the token
docker compose up -d --build
docker compose logs -f
```

**TradingView webhook:** set `WEBHOOK_PORT=8080`, a long random `WEBHOOK_SECRET` and `WEBHOOK_CHAT_IDS` in `.env`, uncomment the `ports` lines in `docker-compose.yml`, then in TradingView use the webhook URL `http://YOUR_SERVER_IP/tv/YOUR_SECRET`. Example message: `{"ticker":"{{ticker}}","price":"{{close}}","action":"buy"}`. TradingView only calls ports 80/443 and webhooks need a paid TradingView plan.

**systemd** (no Docker): see [`deploy/alertbot.service`](deploy/alertbot.service).

## Customize

| Want | Where |
|---|---|
| New command | `alertbot/commands.py` → `handle()` |
| New alert type (volume spike, RSI…) | `alertbot/checker.py` → `triggered()` |
| Different data source (broker API, exchange) | `alertbot/prices.py`: class with `quotes(symbols)` |
| Post to a channel instead of private chats | set the channel ID as the chat in `store.add_alert` |
| Check more often | `CHECK_INTERVAL` in `.env` |

## Notes

Yahoo Finance data (via yfinance) is intended for personal use. For a commercial product, plug in a licensed data provider. Alerts are information, not financial advice.

## License

MIT
