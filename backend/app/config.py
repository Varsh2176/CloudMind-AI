from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "CloudMind AI — The Cloud-Cost Agent That Learns Why Not"
    app_env: str = "development"
    database_path: str = "./cloudmind.db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # LLM configuration (grok / openai / demo)
    llm_provider: str = "demo"
    llm_api_key: str = ""
    llm_model: str = "grok-3-mini"
    llm_base_url: str = "https://api.x.ai/v1"

    # Hindsight memory integration
    hindsight_enabled: bool = False
    hindsight_base_url: str = "http://localhost:8888"
    hindsight_api_key: str = ""
    hindsight_bank_id: str = "cloudmind-finops-prod"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return origins or ["*"]

    @property
    def effective_llm_mode(self) -> str:
        provider = self.llm_provider.lower().strip()
        if provider in ("grok", "openai", "openai-compatible") and self.llm_api_key.strip():
            return provider
        return "demo"


@lru_cache
def get_settings() -> Settings:
    return Settings()
