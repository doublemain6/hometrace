from pydantic import Field, SecretStr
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


settings = Settings()
