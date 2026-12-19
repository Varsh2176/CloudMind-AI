import logging
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.agent_engine import generate_recommendations
from app.config import get_settings, mask_secret
from app.database import init_db
from app.memory_adapter import get_memory_adapter
from app.models import ApiStatusResponse
from app.simulation import load_precomputed_simulation
from app.routers import (
    constraints,
    dashboard,
    decisions,
    memory,
    recommendations,
    resources,
    simulation,
)
from app.seed import seed_database


def _configure_logging(level_name: str) -> None:
    level = getattr(logging, level_name.upper(), logging.INFO)
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(
            level=level,
            format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
            stream=sys.stdout,
        )
    else:
        root.setLevel(level)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    _configure_logging(settings.log_level)
    logger = logging.getLogger("cloudmind.main")
    if settings.llm_fallback_reason:
        logger.warning("%s", settings.llm_fallback_reason)
    logger.info(
        "Starting CloudMind AI (env=%s, llm_mode=%s, llm_key=%s, hindsight_enabled=%s, bank_id=%s)",
        settings.app_env,
        settings.effective_llm_mode,
        mask_secret(settings.llm_api_key),
        settings.hindsight_enabled,
        settings.hindsight_bank_id,
    )
    init_db()
    seeded = seed_database()
    if seeded:
        logger.info("Database was missing or empty; seeded synthetic demo data.")
    load_precomputed_simulation(regenerate_if_missing=True)
    generate_recommendations()
    yield


def _create_app() -> FastAPI:
    settings = get_settings()
    _configure_logging(settings.log_level)
    application = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Intelligent FinOps agent that learns operational constraints from engineering decisions.",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(dashboard.router)
    application.include_router(resources.router)
    application.include_router(recommendations.router)
    application.include_router(memory.router)
    application.include_router(constraints.router)
    application.include_router(decisions.router)
    application.include_router(simulation.router)
    return application


app = _create_app()


@app.get("/api/health", response_model=ApiStatusResponse, tags=["System"])
def health():
    settings = get_settings()
    adapter = get_memory_adapter()
    llm_mode = settings.effective_llm_mode
    return ApiStatusResponse(
        status="ok",
        llm_mode=llm_mode,
        llm_model=settings.llm_model if llm_mode != "demo" else "deterministic-demo-extractor",
        memory_mode=adapter.mode,
        hindsight_bank_id=adapter.bank_id,
        simulated_data=True,
        details={
            "hindsight_enabled": settings.hindsight_enabled,
            "hindsight_base_url": settings.hindsight_base_url if settings.hindsight_enabled else None,
            "hindsight_auth_error": getattr(adapter, "auth_error", None),
            "llm_fallback_reason": settings.llm_fallback_reason,
            "cors_origins_count": len(settings.cors_origin_list),
        },
    )


@app.post("/api/reset-demo", tags=["System"])
def reset_demo():
    """Reset the SQLite database back to clean initial hackathon demo seed data."""
    seed_database(force=True)
    recs = generate_recommendations()
    return {"reset": True, "recommendations_count": len(recs)}
