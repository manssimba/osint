from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://osint:osint@localhost:5432/osint"

    # Ollama translation backend. Empty base URL disables translation; items
    # stay "pending" until an endpoint is configured.
    ollama_base_url: str = ""
    ollama_api_key: str = ""
    ollama_model: str = "qwen2.5:7b"
    ollama_timeout_seconds: float = 120.0

    # Telegram MTProto credentials (https://my.telegram.org). Optional: the
    # telegram_mtproto source type only activates when both are set.
    telegram_api_id: str = ""
    telegram_api_hash: str = ""
    telegram_session_path: str = "telegram-sessions/osint"

    # Worker tuning
    poll_tick_seconds: float = 15.0
    default_poll_interval_seconds: int = 300
    translate_batch_size: int = 5
    translate_max_attempts: int = 3
    # Cap how much text we send to the LLM per item
    translate_max_chars: int = 6000

    cors_origins: str = "http://localhost:3000"

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.telegram_api_id and self.telegram_api_hash)

    @property
    def ollama_enabled(self) -> bool:
        return bool(self.ollama_base_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
