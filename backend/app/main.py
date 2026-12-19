from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.agent_engine import generate_recommendations
from app.config import get_settings
from app.database import init_db
from app.memory_adapter import get_memory_adapter
from app.models import ApiStatusResponse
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


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    seed_database()
    generate_recommendations()
    yield


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Intelligent FinOps agent that learns operational constraints from engineering decisions.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(resources.router)
app.include_router(recommendations.router)
app.include_router(memory.router)
app.include_router(constraints.router)
app.include_router(decisions.router)
app.include_router(simulation.router)


@app.get("/api/health", response_model=ApiStatusResponse, tags=["System"])
def health():
    adapter = get_memory_adapter()
    return ApiStatusResponse(
        status="ok",
        llm_mode=settings.effective_llm_mode,
        llm_model=settings.llm_model if settings.effective_llm_mode != "demo" else "deterministic-demo-extractor",
        memory_mode=adapter.mode,
        hindsight_bank_id=adapter.bank_id,
        simulated_data=True,
        details={
            "hindsight_enabled": settings.hindsight_enabled,
            "hindsight_base_url": settings.hindsight_base_url if settings.hindsight_enabled else None,
        },
    )


@app.post("/api/reset-demo", tags=["System"])
def reset_demo():
    """Reset the SQLite database back to clean initial hackathon demo seed data."""
    seed_database(force=True)
    recs = generate_recommendations()
    return {"reset": True, "recommendations_count": len(recs)}
