from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import List, Optional

class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./guide_scolaire.db"
    IA_SERVICE_URL: str = "http://localhost:8002"
    IA_SERVICE_HOSTPORT: Optional[str] = None
    IA_SERVICE_INTERNAL_TOKEN: str = ""
    SECRET_KEY: str = "DEV_ONLY_CHANGE_ME_WITH_A_RANDOM_SECRET"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    BASE_URL: str = "http://localhost:8000"
    APP_NAME: str = "E-learningAI"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    AUTO_CREATE_SCHEMA: bool = True
    VIDEO_WORKER_POLL_SECONDS: int = 3
    VIDEO_WORKER_HEARTBEAT_SECONDS: int = 30
    VIDEO_WORKER_STALE_SECONDS: int = 900
    VIDEO_MAX_RETRIES: int = 2
    VIDEO_WORKER_ENABLED: bool = True
    MEDIA_ROOT: Optional[str] = None
    ENVIRONMENT: str = "development"
    ALLOWED_ORIGINS: List[str] = Field(default_factory=lambda: [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:57270",
        "http://127.0.0.1:57270",
    ])
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@elearningai.km"
    FRONTEND_URL: str = "http://localhost:3000"
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, extra="ignore")

settings = Settings()
