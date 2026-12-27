# Run Pulse Alerts 24/7 on Railway

1. railway.com → Login with GitHub.
2. New Project → Deploy from GitHub repo → `gabiisiani/telegram-alert-bot`.
   Railway finds the Dockerfile and builds it.
3. Service → **Variables** → add (values from your local `.env`):
   - `TELEGRAM_BOT_TOKEN`
   - `OWNER_CHAT_IDS`
   - `DEFAULT_LANG=ka`
   - `TIMEZONE=Asia/Tbilisi`
   - `DB_PATH=/data/alerts.db`
   - `ALPACA_API_KEY`, `ALPACA_SECRET_KEY` (optional)
4. Service → right-click → **Attach Volume** → mount path `/data`.
   Without it, all alerts are wiped on every redeploy.
5. Stop the bot on your laptop (Ctrl+C). Telegram allows only one copy running.
6. Deploy → **Deployments → View logs**. Look for the bot's startup line, then send /start in Telegram.

Every `git push` to main redeploys automatically.
