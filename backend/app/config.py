from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_DIR = Path(__file__).resolve().parents[2]
_BACKEND_DIR = Path(__file__).resolve().parents[1]


def _discover_env_files() -> tuple[str, ...]:
    candidates = (_ROOT_DIR / ".env", _BACKEND_DIR / ".env", Path(".env"))
    return tuple(str(path) for path in candidates if path.is_file())


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_discover_env_files(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "hr-support-assistant"

    database_url: str = "postgresql+psycopg://hr_user:hr_password@localhost:5432/hr_support"
    redis_url: str = "redis://localhost:6379/0"

    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "hr-support-dev"
    langsmith_endpoint: str = "https://api.smith.langchain.com"

    @field_validator("langsmith_api_key", "langsmith_project", "langsmith_endpoint", mode="before")
    @classmethod
    def strip_langsmith_strings(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().strip('"').strip("'")
        return value

    aws_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_session_token: str = ""
    s3_policy_bucket: str = "ai-nomads"
    bedrock_embed_model_id: str = "amazon.titan-embed-text-v2:0"
    bedrock_embed_dimensions: int = 1024
    bedrock_chat_model_id: str = "amazon.nova-2-lite-v1:0"

    mongodb_uri: str = ""
    mongodb_db_name: str = "hr_support"
    mongodb_collection: str = "policy_chunks"
    mongodb_tickets_collection: str = "ticketsystem"
    mongodb_vector_index: str = "policy_vector_index"
    rag_top_k: int = 5
    rag_num_candidates: int = 50

    jwt_secret: str = "dev-jwt-secret-change-in-production-min-32-ch"
    jwt_expire_minutes: int = 480

    @field_validator("s3_policy_bucket", mode="before")
    @classmethod
    def default_s3_policy_bucket(cls, value: object) -> str:
        if value is None or (isinstance(value, str) and not value.strip()):
            return "ai-nomads"
        return str(value)

    @field_validator("bedrock_embed_model_id", mode="before")
    @classmethod
    def default_bedrock_embed_model_id(cls, value: object) -> str:
        if value is None or (isinstance(value, str) and not value.strip()):
            return "amazon.titan-embed-text-v2:0"
        return str(value)

    @field_validator("bedrock_chat_model_id", mode="before")
    @classmethod
    def default_bedrock_chat_model_id(cls, value: object) -> str:
        if value is None or (isinstance(value, str) and not value.strip()):
            return "amazon.nova-2-lite-v1:0"
        return str(value)


settings = Settings()
