from fastapi import APIRouter
from app.simulation import get_latest_simulation, run_four_week_simulation

router = APIRouter(prefix="/api/simulation", tags=["Simulation"])


@router.get("/latest")
def latest_simulation():
    latest = get_latest_simulation()
    if latest is None:
        latest = run_four_week_simulation()
    return latest


@router.post("/run")
def run_simulation():
    return run_four_week_simulation()
