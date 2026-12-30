"""All settings come from environment variables (or a local .env file).

Model IDs are deliberately not hardcoded: they change often, so they live in .env.
"""

import os
from functools import lru_cache
from typing import Any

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


SECRET_NAMES = ("GOOGLE_API_KEY", "DATABASE_URL")


def load_ssm_secrets(prefix: str, client: Any = None) -> dict[str, str]:
    """Read the secrets from SSM Parameter Store, decrypted. Returned as Settings field names."""
    if client is None:
        import boto3  # part of the Lambda base image; not needed anywhere else

        client = boto3.client("ssm")
    result = client.get_parameters(
        Names=[f"{prefix}/{name}" for name in SECRET_NAMES], WithDecryption=True
    )
    if result["InvalidParameters"]:
        raise RuntimeError(f"Missing SSM parameters: {result['InvalidParameters']}")
    return {p["Name"].rsplit("/", 1)[1].lower(): p["Value"] for p in result["Parameters"]}


@lru_cache
def get_settings() -> Settings:
    # Only the Lambda sets SSM_PREFIX. Reading here keeps secrets out of its visible config.
    prefix = os.environ.get("SSM_PREFIX")
    secrets: dict[str, Any] = dict(load_ssm_secrets(prefix)) if prefix else {}
    return Settings(**secrets)
