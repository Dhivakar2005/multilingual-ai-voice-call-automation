from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent  # d:\03_Others\Restaurant-AVCA\backend


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Dum Biryani House Operations"
    ENVIRONMENT: str = "development"
    TIMEZONE: str = "Asia/Kolkata"
    CURRENCY: str = "INR"

    JWT_SECRET_KEY: str = "change-this-secret-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720
    ADMIN_DEFAULT_USERNAME: str = "admin"
    ADMIN_DEFAULT_PASSWORD: str = "Admin@DBH2026"

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    MONGO_URI: str = "mongodb://localhost:27017"
    MONGO_DB_NAME: str = "dum_biryani_house"

    GOOGLE_SHEET_ID: str = "1eqD0vwf6YEL8Oq_kZn0ybamGp6qoqnV6Ce1ZhQSYuwQ"
    GOOGLE_CREDENTIALS_FILE: str = "../credentials.json"
    GOOGLE_TOKEN_FILE: str = "../token.json"
    GOOGLE_SERVICE_ACCOUNT_FILE: str = ""
    SYNC_INTERVAL_MINUTES: int = 30
    AUTO_SYNC_ENABLED: bool = True

    WHATSAPP_API_VERSION: str = "v21.0"
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_ACCESS_TOKEN: str = ""
    WHATSAPP_VERIFY_TOKEN: str = ""
    WHATSAPP_TEMPLATE_PROCESSING: str = "order_processing"
    WHATSAPP_TEMPLATE_COMPLETED: str = "order_completed"
    WHATSAPP_TEMPLATE_LANGUAGE: str = "en"

    N8N_WEBHOOK_SECRET: str = ""

    SARVAM_ANALYTICS_URL: str = ""
    SARVAM_API_KEY: str = ""

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    def resolve_path(self, rel_or_abs: str) -> Path:
        p = Path(rel_or_abs)
        if p.is_absolute():
            return p
        return (BASE_DIR / p).resolve()


@lru_cache()
def get_settings() -> Settings:
    return Settings()
