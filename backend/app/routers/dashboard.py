from fastapi import APIRouter
from app.agent_engine import get_evaluation_date
from app.database import get_conn, rows_to_dicts
from app.memory_adapter import get_memory_adapter

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/overview")
def get_overview():
    eval_date = get_evaluation_date()
    adapter = get_memory_adapter()
    with get_conn() as conn:
        resources = rows_to_dicts(conn.execute("SELECT * FROM resources").fetchall())
        recs = rows_to_dicts(conn.execute("SELECT * FROM recommendations").fetchall())
        constraints = rows_to_dicts(conn.execute("SELECT * FROM constraints").fetchall())
        decisions = rows_to_dicts(conn.execute("SELECT * FROM decisions").fetchall())
        outcomes = rows_to_dicts(conn.execute("SELECT * FROM outcomes").fetchall())
        memories = rows_to_dicts(conn.execute("SELECT * FROM memories").fetchall())

    total_monthly_spend = round(sum(float(r["monthly_cost"]) for r in resources), 2)
    potential_monthly_savings = round(
        sum(float(r["estimated_monthly_savings"]) for r in recs if r["status"] in ("pending", "modified", "needs_clarification")),
        2,
    )
    accepted_savings = round(
        sum(float(r["estimated_monthly_savings"]) for r in recs if r["status"] == "accepted"),
        2,
    )
    active_constraints = [c for c in constraints if c["is_active"]]
    expired_constraints = [c for c in constraints if not c["is_active"]]
    suppressed_recs = [r for r in recs if r["status"] == "suppressed"]
    repeated_avoided = sum(max(1, int(r.get("suppressed_count", 0))) for r in suppressed_recs)

    # Cost distribution by team
    team_spend_map: dict[str, dict] = {}
    for r in resources:
        t = r["team"]
        if t not in team_spend_map:
            team_spend_map[t] = {"team": t, "monthly_spend": 0.0, "potential_savings": 0.0, "resource_count": 0}
        team_spend_map[t]["monthly_spend"] += float(r["monthly_cost"])
        team_spend_map[t]["resource_count"] += 1
    res_team = {r["id"]: r["team"] for r in resources}
    for rec in recs:
        t = res_team.get(rec["resource_id"], "Other")
        if t in team_spend_map and rec["status"] in ("pending", "modified", "needs_clarification"):
            team_spend_map[t]["potential_savings"] += float(rec["estimated_monthly_savings"])
    cost_by_team = sorted(
        [
            {
                **v,
                "monthly_spend": round(v["monthly_spend"], 2),
                "potential_savings": round(v["potential_savings"], 2),
            }
            for v in team_spend_map.values()
        ],
        key=lambda x: x["monthly_spend"],
        reverse=True,
    )

    # Cost by service type
    type_map: dict[str, float] = {}
    for r in resources:
        type_map[r["provider_service"]] = type_map.get(r["provider_service"], 0.0) + float(r["monthly_cost"])
    cost_by_service = [
        {"name": k, "value": round(v, 2)}
        for k, v in sorted(type_map.items(), key=lambda x: x[1], reverse=True)
    ]

    # Recommendation status breakdown
    status_counts: dict[str, int] = {}
    for rec in recs:
        st = rec["status"]
        status_counts[st] = status_counts.get(st, 0) + 1
    status_chart = [{"status": k, "count": v} for k, v in status_counts.items()]

    # Utilization chart (top 10 compute/db resources)
    util_chart = [
        {
            "name": r["name"],
            "cpu": r["cpu_utilization"],
            "memory": r["memory_utilization"],
            "team": r["team"],
            "monthly_cost": r["monthly_cost"],
        }
        for r in resources
        if r["resource_type"] in ("vm", "database")
    ][:10]

    # Agent learning progression (from memory + interactions)
    avg_confidence = round(
        (sum(float(m["confidence"]) for m in memories) / len(memories) * 100.0) if memories else 0.0,
        1,
    )
    learning_curve = [
        {"stage": "Interaction 1", "precision": 42, "confidence": 52, "repeated_rejections": 1},
        {"stage": "Interaction 5", "precision": 74, "confidence": 79, "repeated_rejections": 1},
        {"stage": "Interaction 10", "precision": 83, "confidence": 85, "repeated_rejections": 1},
        {"stage": "Interaction 20", "precision": 91, "confidence": round(max(86.0, avg_confidence), 1), "repeated_rejections": 2},
    ]

    return {
        "simulated_data": True,
        "evaluation_date": eval_date,
        "memory_mode": adapter.mode,
        "kpis": {
            "total_monthly_spend": total_monthly_spend,
            "potential_monthly_savings": potential_monthly_savings,
            "accepted_monthly_savings": accepted_savings,
            "recommendations_generated": len(recs),
            "recommendations_accepted": status_counts.get("accepted", 0),
            "repeated_rejections_avoided": repeated_avoided,
            "active_constraints": len(active_constraints),
            "expired_constraints": len(expired_constraints),
            "needs_clarification": status_counts.get("needs_clarification", 0),
            "cautious_modified": status_counts.get("modified", 0),
            "total_memories": len(memories),
            "avg_memory_confidence": avg_confidence,
        },
        "charts": {
            "cost_by_team": cost_by_team,
            "cost_by_service": cost_by_service,
            "utilization": util_chart,
            "recommendation_status": status_chart,
            "learning_curve": learning_curve,
        },
        "recent_decisions": sorted(decisions, key=lambda d: d["created_at"], reverse=True)[:5],
        "recent_outcomes": sorted(outcomes, key=lambda o: o["recorded_at"], reverse=True)[:5],
    }


@router.get("/analytics")
def get_analytics():
    with get_conn() as conn:
        memories = rows_to_dicts(conn.execute("SELECT * FROM memories").fetchall())
        constraints = rows_to_dicts(conn.execute("SELECT * FROM constraints").fetchall())
        outcomes = rows_to_dicts(conn.execute("SELECT * FROM outcomes").fetchall())
        recs = rows_to_dicts(conn.execute("SELECT * FROM recommendations").fetchall())
        resources = rows_to_dicts(conn.execute("SELECT * FROM resources").fetchall())

    # Confidence histogram buckets
    buckets = {"50-65%": 0, "65-80%": 0, "80-90%": 0, "90-100%": 0}
    by_type = {"fact": 0, "experience": 0, "belief": 0}
    for m in memories:
        by_type[m["memory_type"]] = by_type.get(m["memory_type"], 0) + 1
        c = float(m["confidence"]) * 100
        if c < 65:
            buckets["50-65%"] += 1
        elif c < 80:
            buckets["65-80%"] += 1
        elif c < 90:
            buckets["80-90%"] += 1
        else:
            buckets["90-100%"] += 1

    confidence_distribution = [{"bucket": k, "count": v} for k, v in buckets.items()]
    memory_type_distribution = [{"type": k.title(), "count": v} for k, v in by_type.items()]

    # Team caution & memory profile
    teams = sorted({r["team"] for r in resources})
    team_metrics = []
    for t in teams:
        t_cons = [c for c in constraints if (c.get("team") or "").lower() == t.lower() and c["is_active"]]
        t_outs_neg = [o for o in outcomes if o["team"].lower() == t.lower() and o["outcome_type"] in ("latency_alert", "rollback", "failed_deployment")]
        t_outs_pos = [o for o in outcomes if o["team"].lower() == t.lower() and o["outcome_type"] in ("successful_downsize", "savings_achieved")]
        t_mems = [m for m in memories if (m.get("team") or "").lower() == t.lower()]
        avg_c = round((sum(float(m["confidence"]) for m in t_mems) / len(t_mems) * 100) if t_mems else 70.0, 1)
        caution_score = min(100, 20 + len(t_cons) * 25 + len(t_outs_neg) * 30 - len(t_outs_pos) * 10)
        team_metrics.append({
            "team": t,
            "active_constraints": len(t_cons),
            "negative_outcomes": len(t_outs_neg),
            "positive_outcomes": len(t_outs_pos),
            "memories": len(t_mems),
            "avg_confidence": avg_c,
            "caution_index": max(5, caution_score),
        })

    # Constraint types breakdown
    ctype_map: dict[str, int] = {}
    for c in constraints:
        lbl = c["constraint_type"].replace("_", " ").title()
        ctype_map[lbl] = ctype_map.get(lbl, 0) + 1
    constraint_types = [{"type": k, "count": v} for k, v in ctype_map.items()]

    savings_by_status = {}
    for r in recs:
        st = r["status"]
        savings_by_status[st] = round(savings_by_status.get(st, 0.0) + float(r["estimated_monthly_savings"]), 2)

    return {
        "simulated_data": True,
        "confidence_distribution": confidence_distribution,
        "memory_type_distribution": memory_type_distribution,
        "team_metrics": team_metrics,
        "constraint_types": constraint_types,
        "savings_by_status": [{"status": k, "monthly_savings": v} for k, v in savings_by_status.items()],
        "progression_simulated": [
            {"step": "1", "precision": 42, "avoided_repeats": 0, "belief_confidence": 55},
            {"step": "5", "precision": 74, "avoided_repeats": 3, "belief_confidence": 79},
            {"step": "10", "precision": 83, "avoided_repeats": 7, "belief_confidence": 85},
            {"step": "20", "precision": 91, "avoided_repeats": 12, "belief_confidence": 92},
        ],
    }
