from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MEETBRAIN_",
        env_file=".env",
        extra="ignore",
    )

    db_backend: str = "sqlite"
    db_path: str = "data/meetbrain.db"
    llm_api_key: str = ""
    llm_model: str = "openai/gpt-oss-120b"
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_max_completion_tokens: int = Field(default=4_096, ge=256, le=16_384)
    fallback_min_relevance: float = Field(default=0.35, ge=0, le=1)
    auth_token: str = ""
    require_auth: bool = True
    max_transcript_chars: int = Field(default=50_000, ge=1)
    max_query_chars: int = Field(default=2_000, ge=1)
    max_daily_meeting_analyses: int = Field(default=5, ge=0)
    max_daily_rag_questions: int = Field(default=20, ge=0)
    max_daily_llm_calls: int = Field(default=100, ge=0)
    max_daily_demo_sessions: int = Field(default=50, ge=0)


settings = Settings()
