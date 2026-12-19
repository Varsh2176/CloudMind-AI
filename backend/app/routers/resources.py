from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from app.cost_engine import compute_composite_utilization, evaluate_resource_opportunity
from app.database import get_conn, row_to_dict, rows_to_dicts

router = APIRouter(prefix="/api/resources", tags=["Resources"])


@router.get("")
def list_resources(
    team: Optional[str] = Query(default=None),
    resource_type: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
):
    clauses = ["1=1"]
    params = []
    if team and team.lower() != "all":
        clauses.append("lower(team) = ?")
        params.append(team.lower())
    if resource_type and resource_type.lower() != "all":
        clauses.append("lower(resource_type) = ?")
        params.append(resource_type.lower())
    if search:
        clauses.append("(lower(name) LIKE ? OR lower(workload_type) LIKE ? OR lower(instance_class) LIKE ?)")
        s = f"%{search.lower()}%"
        params.extend([s, s, s])

    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM resources WHERE {' AND '.join(clauses)} ORDER BY monthly_cost DESC",
            params,
        ).fetchall()
        recs = {
            r["resource_id"]: r
            for r in rows_to_dicts(conn.execute("SELECT resource_id, status, estimated_monthly_savings, confidence FROM recommendations").fetchall())
        }

    items = []
    for r in rows_to_dicts(rows):
        opp = evaluate_resource_opportunity(r)
        rec_info = recs.get(r["id"])
        r["composite_utilization"] = compute_composite_utilization(r)
        r["has_opportunity"] = opp is not None
        r["estimated_monthly_savings"] = opp["estimated_monthly_savings"] if opp else 0.0
        r["estimated_annual_savings"] = opp["estimated_annual_savings"] if opp else 0.0
        r["recommendation_status"] = rec_info["status"] if rec_info else "optimal"
        items.append(r)

    return {"simulated_data": True, "count": len(items), "items": items}


@router.get("/{resource_id}")
def get_resource(resource_id: str):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM resources WHERE id = ?", (resource_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Resource not found")
    res = row_to_dict(row)
    res["composite_utilization"] = compute_composite_utilization(res)
    res["opportunity"] = evaluate_resource_opportunity(res)
    return res
