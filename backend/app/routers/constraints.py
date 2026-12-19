import uuid
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from app.agent_engine import (
    generate_recommendations,
    get_evaluation_date,
    set_evaluation_date,
    sync_constraint_expiry,
)
from app.database import get_conn, row_to_dict, rows_to_dicts
from app.memory_adapter import get_memory_adapter
from app.models import ConstraintCreateRequest, ReevaluateRequest

router = APIRouter(prefix="/api/constraints", tags=["Constraints"])


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.get("")
def list_constraints(status: Optional[str] = Query(default=None)):
    eval_date = get_evaluation_date()
    sync_constraint_expiry(eval_date)
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM constraints ORDER BY is_active DESC, created_at DESC").fetchall()
    items = rows_to_dicts(rows)
    if status == "active":
        items = [i for i in items if i["is_active"]]
    elif status == "expired":
        items = [i for i in items if not i["is_active"]]
    return {
        "evaluation_date": eval_date,
        "count": len(items),
        "items": items,
    }


@router.post("")
def create_constraint(payload: ConstraintCreateRequest):
    now = _now_iso()
    cid = f"con-{uuid.uuid4().hex[:8]}"
    res_id = None
    if payload.resource_name:
        with get_conn() as conn:
            r = conn.execute("SELECT id FROM resources WHERE name = ?", (payload.resource_name,)).fetchone()
            if r:
                res_id = r["id"]

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO constraints (
                id, constraint_type, scope, resource_id, resource_name, team,
                workload_pattern, reason, validity, expires_at, confidence,
                source_decision_id, is_active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, 1, ?, ?)
            """,
            (
                cid,
                payload.constraint_type,
                payload.scope,
                res_id,
                payload.resource_name,
                payload.team,
                payload.workload_pattern,
                payload.reason,
                payload.validity,
                payload.expires_at,
                payload.confidence,
                now,
                now,
            ),
        )
        created = row_to_dict(conn.execute("SELECT * FROM constraints WHERE id = ?", (cid,)).fetchone())

    adapter = get_memory_adapter()
    adapter.retain(
        memory_type="experience",
        content=f"Manual constraint added ({payload.constraint_type}, scope={payload.scope}): {payload.reason}"
        + (f" [expires {payload.expires_at}]" if payload.expires_at else ""),
        resource_name=payload.resource_name,
        team=payload.team,
        tags=["constraint", payload.constraint_type, payload.validity],
        confidence=payload.confidence,
    )
    generate_recommendations()
    return created


@router.delete("/{constraint_id}")
def delete_constraint(constraint_id: str):
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM constraints WHERE id = ?", (constraint_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Constraint not found")
        conn.execute("DELETE FROM constraints WHERE id = ?", (constraint_id,))
    generate_recommendations()
    return {"deleted": True, "id": constraint_id}


@router.post("/simulate-date")
def simulate_evaluation_date(payload: ReevaluateRequest):
    if not payload.evaluation_date:
        raise HTTPException(status_code=400, detail="evaluation_date (YYYY-MM-DD) is required")
    set_evaluation_date(payload.evaluation_date)
    expired_count = sync_constraint_expiry(payload.evaluation_date)
    recs = generate_recommendations(evaluation_date=payload.evaluation_date)
    reactivated = [r for r in recs if "Reactivated after temporary" in (r.get("why_status") or "")]
    return {
        "evaluation_date": payload.evaluation_date,
        "expired_constraints": expired_count,
        "reactivated_count": len(reactivated),
        "reactivated_resources": [r["resource_name"] for r in reactivated],
    }
