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
    # Must match vector(768) in app/db/schema.sql. Changing it means re-embedding everything.
    embed_dim: int = 768
    # Free tier allows 100 embedded texts per minute; set 0 on a paid key to disable pacing.
    embed_texts_per_minute: int = 100
    database_url: str = "postgresql://ezman:ezman@localhost:5432/ezman"

    # Chunking is measured in characters (~4 chars per token), so 3200 chars is about 800 tokens.
    chunk_chars: int = 3200
    chunk_overlap_chars: int = 400

    retrieval_top_k: int = 5
    # Cosine similarity below this means "not in the manuals": refuse without calling the LLM.
    refusal_threshold: float = 0.55
    max_question_chars: int = 500

    langfuse_enabled: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
