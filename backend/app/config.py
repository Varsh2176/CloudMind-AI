import logging
from functools import lru_cache
from pathlib import Path
from typing import Any, List
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("cloudmind.config")

BACKEND_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
ALLOWED_LLM_PROVIDERS = ("demo", "grok", "groq", "openai", "openai-compatible")
EXTERNAL_LLM_PROVIDERS = ("grok", "groq", "openai", "openai-compatible")
ALLOWED_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


def mask_secret(value: str) -> str:
    """Return a masked representation of a secret suitable for logs."""
    cleaned = (value or "").strip()
    if not cleaned:
        return "(unset)"
    if len(cleaned) <= 6:
        return "***"
    return f"***{cleaned[-4:]}"


class Settings(BaseSettings):
    app_name: str = "CloudMind AI — The Cloud-Cost Agent That Learns Why Not"
    app_env: str = "development"
    log_level: str = "INFO"
    simulation_seed: int = 42
    database_path: str = "./cloudmind.db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # LLM configuration (demo / grok / openai / openai-compatible)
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
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("llm_provider", mode="before")
    @classmethod
    def validate_llm_provider(cls, value: Any) -> str:
        raw = str(value if value is not None else "").strip().lower()
        if not raw:
            return "demo"
        if raw not in ALLOWED_LLM_PROVIDERS:
            logger.warning(
                "Invalid LLM_PROVIDER=%r; allowed=%s. Falling back to 'demo'.",
                raw,
                ", ".join(ALLOWED_LLM_PROVIDERS),
            )
            return "demo"
        return raw

    @field_validator("hindsight_enabled", mode="before")
    @classmethod
    def validate_hindsight_enabled(cls, value: Any) -> bool:
        if isinstance(value, bool):
            return value
        raw = str(value if value is not None else "").strip().lower()
        if raw in ("", "false", "0", "no", "off"):
            return False
        if raw in ("true", "1", "yes", "on"):
            return True
        logger.warning(
            "Invalid HINDSIGHT_ENABLED=%r; expected boolean. Falling back to false.",
            raw,
        )
        return False

    @field_validator("log_level", mode="before")
    @classmethod
    def validate_log_level(cls, value: Any) -> str:
        raw = str(value if value is not None else "").strip().upper()
        if not raw:
            return "INFO"
        if raw not in ALLOWED_LOG_LEVELS:
            logger.warning(
                "Invalid LOG_LEVEL=%r; allowed=%s. Falling back to 'INFO'.",
                raw,
                ", ".join(ALLOWED_LOG_LEVELS),
            )
            return "INFO"
        return raw

    @field_validator("simulation_seed", mode="before")
    @classmethod
    def validate_simulation_seed(cls, value: Any) -> int:
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        raw = str(value if value is not None else "").strip()
        if not raw:
            return 42
        try:
            return int(raw)
        except ValueError:
            logger.warning(
                "Invalid SIMULATION_SEED=%r; expected integer. Falling back to 42.",
                raw,
            )
            return 42

    @property
    def cors_origin_list(self) -> List[str]:
        origins: List[str] = []
        saw_wildcard = False
        for item in (self.cors_origins or "").split(","):
            cleaned = item.strip().rstrip("/")
            if not cleaned:
                continue
            if cleaned == "*":
                saw_wildcard = True
                continue
            if cleaned not in origins:
                origins.append(cleaned)
        if saw_wildcard:
            logger.warning(
                "Ignoring wildcard '*' in CORS_ORIGINS because allow_credentials=True requires explicit origins."
            )
        if not origins:
            return list(DEFAULT_CORS_ORIGINS)
        return origins

    @property
    def effective_llm_mode(self) -> str:
        provider = self.llm_provider.lower().strip()
        if provider in EXTERNAL_LLM_PROVIDERS:
            if self.llm_api_key.strip():
                return provider
            return "demo"
        return "demo"

    @property
    def llm_fallback_reason(self) -> str | None:
        provider = self.llm_provider.lower().strip()
        if provider in EXTERNAL_LLM_PROVIDERS and not self.llm_api_key.strip():
            return f"LLM_PROVIDER={provider!r} requested but LLM_API_KEY is missing; falling back to 'demo'."
        return None


@lru_cache
def get_settings() -> Settings:
    return Settings()
