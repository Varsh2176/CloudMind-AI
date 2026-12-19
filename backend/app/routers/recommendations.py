from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from app.agent_engine import (
    generate_recommendations,
    get_evaluation_date,
    process_clarification,
    process_decision,
    record_outcome,
)
from app.database import get_conn, row_to_dict, rows_to_dicts
from app.models import (
    ClarificationRequest,
    DecisionRequest,
    OutcomeRequest,
    ReevaluateRequest,
)

router = APIRouter(prefix="/api/recommendations", tags=["Recommendations"])


@router.get("")
def list_recommendations(
    status: Optional[str] = Query(default=None),
    team: Optional[str] = Query(default=None),
):
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT r.*, res.team, res.workload_type, res.business_criticality,
                   res.environment, res.provider_service, res.cpu_utilization,
                   res.memory_utilization, res.storage_utilization, res.peak_window
            FROM recommendations r
            JOIN resources res ON res.id = r.resource_id
            ORDER BY r.estimated_monthly_savings DESC
            """
        ).fetchall()
    items = rows_to_dicts(rows)
    if status and status.lower() != "all":
        items = [i for i in items if i["status"] == status.lower()]
    if team and team.lower() != "all":
        items = [i for i in items if i["team"].lower() == team.lower()]
    return {
        "simulated_data": True,
        "evaluation_date": get_evaluation_date(),
        "count": len(items),
        "items": items,
    }


@router.get("/{recommendation_id}")
def get_recommendation(recommendation_id: str):
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT r.*, res.team, res.workload_type, res.business_criticality,
                   res.environment, res.provider_service, res.cpu_utilization,
                   res.memory_utilization, res.storage_utilization, res.peak_window
            FROM recommendations r
            JOIN resources res ON res.id = r.resource_id
            WHERE r.id = ?
            """,
            (recommendation_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    return row_to_dict(row)


@router.post("/reevaluate")
def reevaluate_recommendations(payload: ReevaluateRequest):
    items = generate_recommendations(evaluation_date=payload.evaluation_date)
    return {
        "evaluation_date": get_evaluation_date(),
        "count": len(items),
        "items": items,
    }


@router.post("/{recommendation_id}/decide")
async def decide_recommendation(recommendation_id: str, payload: DecisionRequest):
    try:
        result = await process_decision(
            recommendation_id=recommendation_id,
            decision=payload.decision,
            explanation=payload.explanation,
            expires_at_override=payload.expires_at_override,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{recommendation_id}/clarify")
def clarify_recommendation(recommendation_id: str, payload: ClarificationRequest):
    try:
        result = process_clarification(
            recommendation_id=recommendation_id,
            applies=payload.applies,
            explanation=payload.explanation,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{recommendation_id}/outcome")
def add_outcome(recommendation_id: str, payload: OutcomeRequest):
    try:
        result = record_outcome(
            recommendation_id=recommendation_id,
            outcome_type=payload.outcome_type,
            monthly_savings_actual=payload.monthly_savings_actual,
            latency_delta_ms=payload.latency_delta_ms,
            notes=payload.notes,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
