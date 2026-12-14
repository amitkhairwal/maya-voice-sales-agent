"""App settings, read from the project-root .env file (or real environment variables)."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(ROOT / ".env", ".env"), extra="ignore")

    deepgram_api_key: str = ""
    groq_api_key: str = ""
    database_url: str = "postgresql://maya:maya@localhost:5433/maya"

    groq_model: str = "openai/gpt-oss-120b"
    groq_fallback_model: str = "openai/gpt-oss-20b"
    # More models = more free per-minute token budget (each Groq model has its own).
    groq_extra_models: str = "qwen/qwen3.8-27b"
    deepgram_stt_model: str = "nova-3"
    deepgram_language: str = "en-IN"
    deepgram_tts_model: str = "aura-2-thalia-en"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    company_name: str = "Nestora Homes"
    agent_name: str = "Maya"
    cors_origins: str = "http://localhost:5173"


settings = Settings()
