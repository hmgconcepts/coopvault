from pydantic_settings import BaseSettings
from typing import Optional
from functools import lru_cache


class Settings(BaseSettings):
    APP_NAME: str = "CoopVault"
    APP_ENV: str = "development"
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    API_V1_STR: str = "/api/v1"

    DATABASE_URL: str
    SUPABASE_URL: str
    SUPABASE_ANON_KEY: str
    SUPABASE_SERVICE_KEY: str

    REDIS_URL: str = "redis://localhost:6379/0"

    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = "noreply@coopvault.app"
    EMAIL_FROM_NAME: str = "CoopVault"

    FRONTEND_URL: str = "http://localhost:5173"

    # Phase 2: WhatsApp / SMS
    TWILIO_ACCOUNT_SID:   Optional[str] = None
    TWILIO_AUTH_TOKEN:    Optional[str] = None
    TWILIO_WHATSAPP_FROM: Optional[str] = None
    AT_API_KEY:           Optional[str] = None
    AT_USERNAME:          str = "sandbox"
    AT_SENDER_ID:         str = "CoopVault"

    # Phase 2: ML
    MODEL_DIR: str = "/tmp/coopvault_models"

    DEFAULT_SAVINGS_INTEREST_RATE:     float = 0.05
    DEFAULT_LOAN_INTEREST_RATE:        float = 0.12
    DEFAULT_LATE_PAYMENT_PENALTY_RATE: float = 0.02
    DEFAULT_MAX_LOAN_MULTIPLIER:       int   = 3
    DEFAULT_MIN_SAVINGS_MONTHS:        int   = 3

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
