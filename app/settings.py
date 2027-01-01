"""Configuration. The application never commits or logs API credentials."""
from dataclasses import dataclass
from pathlib import Path
import json
import os

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    db_path: str = "data/assistant.db"
    environment: str = "development"
    demo_mode: bool = False
    api_keys_json: str = "{}"
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    embedding_model: str = "text-embedding-3-small"
    max_upload_bytes: int = 2 * 1024 * 1024
    max_document_chars: int = 180_000
    max_history_messages: int = 12

    def __post_init__(self) -> None:
        if self.demo_mode and self.environment != "development":
            raise ValueError("DEMO_MODE may only be enabled in APP_ENV=development")
        if not self.demo_mode and self.api_keys_json in ("", "{}"):
            raise ValueError("Configure API_KEYS_JSON, or use DEMO_MODE=true for local development")
        parsed = json.loads(self.api_keys_json)
        if not isinstance(parsed, dict):
            raise ValueError("API_KEYS_JSON must be an object mapping keys to tenant/user")
        for value in parsed.values():
            if not isinstance(value, dict) or not value.get("tenant_id") or not value.get("user_id"):
                raise ValueError("Every API key needs tenant_id and user_id")
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)


def load_settings() -> Settings:
    return Settings(
        db_path=os.getenv("DATABASE_PATH", "data/assistant.db"),
        environment=os.getenv("APP_ENV", "development"),
        demo_mode=os.getenv("DEMO_MODE", "false").lower() == "true",
        api_keys_json=os.getenv("API_KEYS_JSON", "{}"),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        embedding_model=os.getenv("EMBEDDING_MODEL", "text-embedding-3-small"),
    )
