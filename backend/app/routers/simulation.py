from fastapi import APIRouter
from app.simulation import get_latest_simulation, run_four_week_simulation

router = APIRouter(prefix="/api/simulation", tags=["Simulation"])


@router.get("/latest")
def latest_simulation():
    return get_latest_simulation()


@router.post("/run")
def run_simulation():
    return run_four_week_simulation(persist=True)
