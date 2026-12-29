import os

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    sarvam_api_key: str = ""
    elevenlabs_api_key: str = ""
    elevenlabs_model: str = "eleven_v4_turbo"
    voice_te: str = "J4wKSsU8ULqTHGDxXTqd"  # Narasaiah, from the ElevenLabs voice library
    voice_en: str = "J4wKSsU8ULqTHGDxXTqd"
    voice_letters_a_day: int = 5000   # ElevenLabs. Lines already made are free. After this, Sarvam speaks.
    listens_a_day: int = 600          # Sarvam speech to text
    drills_a_day: int = 60            # live drills started from the public address
    public_url: str = os.environ.get("RENDER_EXTERNAL_URL", "")
    tunnel: bool = False
    port: int = 8000
    chat_model: str = "sarvam-105b-conversations"
    database: str = "safeah.db"


settings = Settings()
