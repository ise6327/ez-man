"""All settings come from environment variables (or a local .env file).

Model IDs are deliberately not hardcoded: they change often, so they live in .env.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    google_api_key: str = ""
    llm_model: str = ""
    embed_model: str = ""
    database_url: str = "postgresql://ezman:ezman@localhost:5432/ezman"
    retrieval_top_k: int = 5
    refusal_threshold: float = 0.55
    langfuse_enabled: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
