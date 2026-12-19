from fastapi import APIRouter
from app.database import get_conn, rows_to_dicts

router = APIRouter(prefix="/api/decisions", tags=["Decisions"])


@router.get("")
def list_decisions():
    with get_conn() as conn:
        decisions = rows_to_dicts(conn.execute("SELECT * FROM decisions ORDER BY created_at DESC").fetchall())
        outcomes = rows_to_dicts(conn.execute("SELECT * FROM outcomes ORDER BY recorded_at DESC").fetchall())
    return {
        "simulated_data": True,
        "decisions": decisions,
        "outcomes": outcomes,
    }
