from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # ── App ──
    APP_NAME: str = "Chatbot Platform"
    ENVIRONMENT: str = "development"
    SECRET_KEY: str = "change-me-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # ── DB ──
    DATABASE_URL: str = "postgresql+asyncpg://chatbot:chatbot_secret@localhost:5432/chatbot_platform"

    # ── Redis ──
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── Qdrant ──
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_VECTOR_SIZE: int = 1536  # text-embedding-3-small

    # ── OpenAI ──
    OPENAI_API_KEY: str = ""
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    DEFAULT_LLM: str = "gpt-4o-mini"

    # ── Upload ──
    MAX_UPLOAD_SIZE_MB: int = 50
    UPLOAD_DIR: str = "/app/uploads"

    class Config:
        env_file = ".env"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
