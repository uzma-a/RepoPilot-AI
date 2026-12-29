from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str
    qdrant_url: str = "http://localhost:6333"
    log_level: str = "INFO"
    llm_provider: str = "gemini"
    llm_model: str = "gemini-3.8-flash"
    gemini_api_key: str = ""
    github_token: str = ""
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embed_threads: int = 4
    rerank_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    max_repo_kb: int = 200_000


@lru_cache
def get_settings() -> Settings:
    return Settings()
