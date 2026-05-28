from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


def _path_from_env(name: str, default: str) -> Path:
    raw = os.getenv(name, default)
    path = Path(raw)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path


@dataclass(frozen=True)
class Settings:
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "")
    chat_model: str = os.getenv("CHAT_MODEL", "")
    embedding_api_key: str = os.getenv("EMBEDDING_API_KEY", "") or os.getenv("OPENAI_API_KEY", "")
    embedding_base_url: str = os.getenv("EMBEDDING_BASE_URL", "") or os.getenv("OPENAI_BASE_URL", "")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "").strip()
    mysql_host: str = os.getenv("MYSQL_HOST", "")
    mysql_port: str = os.getenv("MYSQL_PORT", "3306")
    mysql_user: str = os.getenv("MYSQL_USER", "")
    mysql_password: str = os.getenv("MYSQL_PASSWORD", "")
    mysql_database: str = os.getenv("MYSQL_DATABASE", "")
    papers_dir: Path = _path_from_env("PAPERS_DIR", "data/papers")
    uploads_dir: Path = _path_from_env("UPLOADS_DIR", "data/uploads")
    vectorstore_dir: Path = _path_from_env("VECTORSTORE_DIR", "storage/vectorstore")

    @property
    def llm_ready(self) -> bool:
        return bool(self.openai_api_key and self.openai_base_url and self.chat_model)

    @property
    def embedding_ready(self) -> bool:
        return bool(self.embedding_api_key and self.embedding_base_url and self.embedding_model)


settings = Settings()
