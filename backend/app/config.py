from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "rh-filter"
    database_url: str = "sqlite:///./data/rh_filter.db"
    data_dir: str = "./data"
    model_cache_dir: str = "./data/models"
    upload_dir: str = "./data/uploads"

    # Local lightweight multilingual ONNX embedding model (~120 MB)
    embedding_model: str = "intfloat/multilingual-e5-small"
    enable_onnx_embeddings: bool = True

    # Background sync interval in hours (0 disables automatic sync)
    sync_interval_hours: int = 6

    # Optional Fernet encryption key (auto-generated in data_dir/.secret.key if empty)
    rh_filter_secret_key: str = ""

    # Optional env-provided API keys (UI Settings take precedence when set)
    jsearch_api_key: str = ""
    adzuna_app_id: str = ""
    adzuna_api_key: str = ""
    serpapi_api_key: str = ""

    # Optional env-provided LLM defaults
    llm_provider: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    ollama_base_url: str = "http://host.docker.internal:11434"

    # CORS origins (comma-separated)
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173"

    # Default local user ID (single-user local mode; multi-user ready via user_id FK)
    default_user_id: str = "local-default"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def ensure_dirs(self) -> None:
        Path(self.data_dir).mkdir(parents=True, exist_ok=True)
        Path(self.model_cache_dir).mkdir(parents=True, exist_ok=True)
        Path(self.upload_dir).mkdir(parents=True, exist_ok=True)


settings = Settings()
