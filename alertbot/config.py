import os
from dataclasses import dataclass, field

from dotenv import load_dotenv


@dataclass
class Config:
    token: str
    allowed_chats: set[str] = field(default_factory=set)  # empty = anyone can use the bot
    check_interval: int = 60          # seconds between price checks
    news_interval: int = 300          # seconds between news checks
    cooldown_minutes: int = 60        # repeat alerts fire at most once per cooldown
    db_path: str = "data/alerts.db"
    webhook_port: int = 0                                    # 0 = TradingView webhook off
    webhook_secret: str = ""
    webhook_chats: list[str] = field(default_factory=list)   # where webhook alerts go
    alpaca_key: str = ""                                     # US stock prices from Alpaca instead of Yahoo
    alpaca_secret: str = ""
    timezone: str = "Asia/Tbilisi"                           # times shown in alerts
    default_lang: str = "en"                                 # language for new chats: en or ka
    owners: set[str] = field(default_factory=set)            # chat IDs allowed to use /stats
    use_yahoo: bool = True                                   # Yahoo fills the gaps (gold, London, search)


def load() -> Config:
    load_dotenv(override=True)
    token = "".join(os.getenv("TELEGRAM_BOT_TOKEN", "").split())   # pasted tokens can carry spaces or line breaks
    if not token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN in .env (get one from @BotFather).")
    allowed = {c.strip() for c in os.getenv("ALLOWED_CHAT_IDS", "").split(",") if c.strip()}
    return Config(
        token=token,
        allowed_chats=allowed,
        check_interval=int(os.getenv("CHECK_INTERVAL", "60")),
        news_interval=int(os.getenv("NEWS_INTERVAL", "300")),
        cooldown_minutes=int(os.getenv("COOLDOWN_MINUTES", "60")),
        db_path=os.getenv("DB_PATH", "data/alerts.db"),
        webhook_port=int(os.getenv("WEBHOOK_PORT", "0") or 0),
        webhook_secret=os.getenv("WEBHOOK_SECRET", "").strip(),
        webhook_chats=[c.strip() for c in os.getenv("WEBHOOK_CHAT_IDS", "").split(",") if c.strip()],
        alpaca_key=os.getenv("ALPACA_API_KEY", "").strip(),
        alpaca_secret=os.getenv("ALPACA_SECRET_KEY", "").strip(),
        timezone=os.getenv("TIMEZONE", "Asia/Tbilisi").strip() or "Asia/Tbilisi",
        default_lang="ka" if os.getenv("DEFAULT_LANG", "en").strip().lower() == "ka" else "en",
        owners={c.strip() for c in os.getenv("OWNER_CHAT_IDS", "").split(",") if c.strip()},
        use_yahoo=os.getenv("USE_YAHOO", "1").strip() not in ("0", "false", "no"),
    )
