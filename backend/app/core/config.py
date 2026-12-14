from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    DATABASE_URL: str = "postgresql+psycopg://kaam:kaam@127.0.0.1:5432/kaamline"
    JWT_SECRET: str = "change-me"
    SARVAM_API_KEY: str = ""
    SARVAM_STT_MODEL: str = "saaras:v3"
    SARVAM_TTS_MODEL: str = "bulbul:v4-flash"
    SARVAM_LLM_MODEL: str = "sarvam-105b"
    SPEECH_MODE: str = "mock"
    KAAMLINE_NUMBER: str = "18001800"
    SMS_SENDER_ID: str = "VM-KAAMLN-S"
    SIMULATOR_KEY: str = "dev-sim-key"
    DEMO_MODE: bool = True
    VITE_API_URL: str = "http://localhost:8000"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:5174"   # comma-separated; the two frontends


settings = Settings()
