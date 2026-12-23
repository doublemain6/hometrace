from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg2://postgres:hometrace@localhost:5432/hometrace"
    embedding_dim: int = 1024
    mock_ai: bool = True
    dev_token: str = "dev-token-123"


settings = Settings()
