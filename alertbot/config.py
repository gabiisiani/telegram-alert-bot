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


def load() -> Config:
    load_dotenv(override=True)
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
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
    )
