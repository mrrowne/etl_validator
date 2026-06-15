from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    secret_key: str = "dev-secret-key"

    database_url: str = "postgresql+asyncpg://etl_user:etl_pass@localhost:5432/etl_db"
    database_url_sync: str = "postgresql://etl_user:etl_pass@localhost:5432/etl_db"

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    anomaly_zscore_threshold: float = 3.0
    missing_data_threshold: float = 0.1
    llm_max_retries: int = 3
    pipeline_batch_size: int = 10_000

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
