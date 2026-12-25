from pydantic import Field, SecretStr
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg2://postgres:hometrace@localhost:5432/hometrace"
    embedding_dim: int = 1024
    mock_ai: bool = True
    dev_token: str = "dev-token-123"
    allow_dev_token: bool = False
    seed_demo: bool = True
    jwt_secret_key: SecretStr | None = None
    jwt_secret_file: str = "local-data/jwt-secret"
    access_token_minutes: int = Field(default=30, ge=1, le=1440)
    photo_directory: str = "local-data/photos"
    max_photo_bytes: int = Field(default=10485760, ge=1024, le=52428800)
    max_photo_pixels: int = Field(default=20000000, ge=1000)
    vision_provider: Literal["manual", "openai-compatible"] = "manual"
    vision_base_url: str = ""
    vision_model: str = ""
    vision_api_key: SecretStr | None = None
    vision_input_price: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    vision_output_price: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    llm_provider: Literal["disabled", "deepseek", "openai-compatible"] = "disabled"
    llm_base_url: str = "https://api.deepseek.com"
    llm_model: str = "deepseek-flash"
    llm_api_key: SecretStr | None = None
    llm_input_price: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    llm_output_price: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    llm_cache_input_price: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    ai_daily_call_limit: int = Field(default=100, ge=1, le=10000)
    ai_max_output_tokens: int = Field(default=1800, ge=128, le=5000)
    embedding_model_path: str = "local-data/models/bge-m3"


settings = Settings()
