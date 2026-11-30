import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "DukaanSathi AI"
    ENVIRONMENT: str = "development"
    SECRET_KEY: str = "dukaansathi-dev-secret-key-change-in-production-9f8e7d6c5b4a3"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    DATABASE_URL: str = "sqlite:///./dukaansathi.db"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # AI / Voice Provider settings
    AI_PROVIDER: str = "auto"  # auto | gemini | openai | heuristic
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    STT_PROVIDER: str = "browser_or_api"

    # ElevenLabs & Neural Hindi Voice TTS settings
    ELEVENLABS_API_KEY: str = ""
    ELEVENLABS_VOICE_ID: str = "21m00Tcm4TlvDq8ikWAM"  # Rachel Multilingual v2
    ELEVENLABS_MODEL_ID: str = "eleven_multilingual_v2"
    NEURAL_TTS_VOICE: str = "hi-IN-SwaraNeural"

    # Optional WhatsApp Cloud API (direct server-side PDF document delivery) & Windows desktop auto-attach
    WHATSAPP_CLOUD_ACCESS_TOKEN: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_AUTO_PASTE_PDF: bool = True

    # Overpayment policy: false by default so repayment cannot exceed customer balance
    ALLOW_OVERPAYMENT: bool = False

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def normalized_database_url(self) -> str:
        url = self.DATABASE_URL
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        return url

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
