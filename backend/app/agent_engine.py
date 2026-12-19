"""
Core Agent Workflow Engine:
1. Load cloud resource data
2. Calculate deterministic optimization opportunities (Python only)
3. Expire temporary constraints past evaluation_date
4. Retrieve relevant Hindsight/local memories
5. Evaluate direct constraints -> suppress
6. Detect similar-resource generalization -> ask targeted clarification question
7. Apply outcome-based caution -> lower confidence, elevate risk, explain why
8. Handle engineer decisions -> extract structured constraints -> update memory & beliefs
9. Record real/simulated outcomes -> reinforce/adjust beliefs
"""
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional
from app.cost_engine import evaluate_resource_opportunity
from app.database import get_conn, row_to_dict, rows_to_dicts
from app.llm_provider import extract_constraint_from_explanation
from app.memory_adapter import get_memory_adapter


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_evaluation_date(db_path: Optional[str] = None) -> str:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT value FROM app_meta WHERE key = 'evaluation_date'").fetchone()
    if row and row["value"]:
        return row["value"]
    return "2026-12-18"


def set_evaluation_date(new_date: str, db_path: Optional[str] = None) -> str:
    with get_conn(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO app_meta (key, value) VALUES ('evaluation_date', ?)",
            (new_date,),
        )
    return new_date


def sync_constraint_expiry(eval_date: str, db_path: Optional[str] = None) -> int:
    """
    Automatically deactivate temporary constraints whose expires_at < eval_date,
    and reactivate them if evaluation_date is moved back before expiry (for demo time-travel).
    Returns count of constraints currently expired.
    """
    now = _now_iso()
    with get_conn(db_path) as conn:
        # Mark expired temporary constraints inactive
        conn.execute(
            """
            UPDATE constraints
            SET is_active = 0, updated_at = ?
            WHERE validity = 'temporary' AND expires_at IS NOT NULL AND expires_at < ?
            """,
            (now, eval_date),
        )
        # Re-enable temporary constraints still valid as of eval_date
        conn.execute(
            """
            UPDATE constraints
            SET is_active = 1, updated_at = ?
            WHERE validity = 'temporary' AND expires_at IS NOT NULL AND expires_at >= ?
            """,
            (now, eval_date),
        )
        expired_cnt = conn.execute(
            "SELECT COUNT(*) as c FROM constraints WHERE is_active = 0"
        ).fetchone()["c"]
    return expired_cnt


def _is_constraint_matching_resource(constraint: dict[str, Any], resource: dict[str, Any], eval_date: str) -> bool:
    if not constraint["is_active"]:
        return False
    if constraint["validity"] == "temporary" and constraint.get("expires_at") and constraint["expires_at"] < eval_date:
        return False

    scope = constraint["scope"]
    if scope == "global":
        return True
    if scope == "team":
        if constraint.get("team") and constraint["team"].lower() == resource["team"].lower():
            # Deployment freezes apply to prod resources (or all if unspecified)
            if constraint["constraint_type"] == "deployment_freeze":
                return resource["environment"] == "prod"
            return True
        return False
    # scope == "resource"
    return (
        constraint.get("resource_id") == resource["id"]
        or (constraint.get("resource_name") and constraint["resource_name"] == resource["name"])
    )


def _find_generalization_candidate(
    resource: dict[str, Any],
    active_constraints: list[dict[str, Any]],
    cleared_resource_keys: set[tuple[str, str]],
) -> Optional[tuple[dict[str, Any], str]]:
    """
    Intelligent generalization: find a constraint on a DIFFERENT resource belonging to
    the same team and similar resource type/workload pattern, without auto-suppressing.
    """
    if resource["environment"] != "prod":
        return None

    for c in active_constraints:
        if c["scope"] != "resource":
            continue
        if c.get("resource_name") == resource["name"]:
            continue
        if c.get("constraint_type") not in ("scheduled_workload", "security_audit", "critical_workload", "compliance_hold"):
            continue
        if (resource["name"], c["id"]) in cleared_resource_keys:
            continue

        same_team = (c.get("team") or "").lower() == resource["team"].lower()
        similar_type = (
            ("db" in (c.get("resource_name") or "").lower() and resource["resource_type"] == "database")
            or ("worker" in (c.get("resource_name") or "").lower() and resource["resource_type"] == "vm")
            or ("settlement" in (c.get("workload_pattern") or "").lower() and resource["workload_type"] in ("settlement", "reporting"))
        )
        if same_team and similar_type and float(c.get("confidence", 0.0)) >= 0.70:
            pattern_label = c.get("workload_pattern") or c["reason"]
            if "settlement" in pattern_label.lower():
                question = f"Does {resource['name']} also support month-end settlement processing (like {c['resource_name']})?"
            else:
                question = f"Does {resource['name']} share the same '{pattern_label}' constraint reported on {c['resource_name']}?"
            return c, question
    return None


def _find_outcome_caution(resource: dict[str, Any], outcomes: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """Check if a similar resource (same team, prod, similar type) suffered a negative outcome."""
    if resource["environment"] != "prod":
        return None
    negative_types = {"latency_alert", "rollback", "failed_deployment"}
    for o in outcomes:
        if o["outcome_type"] not in negative_types:
            continue
        same_team = o["team"].lower() == resource["team"].lower()
        if same_team:
            return o
    return None


def generate_recommendations(
    evaluation_date: Optional[str] = None,
    db_path: Optional[str] = None,
) -> list[dict[str, Any]]:
    """
    Run the full agent evaluation pipeline for all resources against current
    active constraints, memories, clarifications, and outcome history.
    Preserves existing accepted/rejected/postponed decisions on the current state unless re-opened.
    """
    eval_date = evaluation_date or get_evaluation_date(db_path)
    if evaluation_date:
        set_evaluation_date(eval_date, db_path)

    sync_constraint_expiry(eval_date, db_path)
    adapter = get_memory_adapter(db_path)
    now = _now_iso()

    with get_conn(db_path) as conn:
        resources = rows_to_dicts(conn.execute("SELECT * FROM resources ORDER BY monthly_cost DESC").fetchall())
        all_constraints = rows_to_dicts(conn.execute("SELECT * FROM constraints").fetchall())
        active_constraints = [c for c in all_constraints if c["is_active"]]
        outcomes = rows_to_dicts(conn.execute("SELECT * FROM outcomes ORDER BY recorded_at DESC").fetchall())
        existing_recs = {
            r["resource_id"]: r
            for r in rows_to_dicts(conn.execute("SELECT * FROM recommendations").fetchall())
        }
        cleared_rows = conn.execute(
            """
            SELECT resource_name, explanation FROM decisions
            WHERE decision = 'clarify_no'
            """
        ).fetchall()
        cleared_resource_keys: set[tuple[str, str]] = set()
        for cr in cleared_rows:
            for ac in active_constraints:
                if ac["id"] in (cr["explanation"] or ""):
                    cleared_resource_keys.add((cr["resource_name"], ac["id"]))
                # Also match generic clearing by resource name
                cleared_resource_keys.add((cr["resource_name"], "ALL_GENERALIZED"))

        # Check non-applicability memories stored by clarify_no
        non_app_mems = conn.execute(
            "SELECT resource_name, tags_json FROM memories WHERE tags_json LIKE '%not_applicable%'"
        ).fetchall()
        not_applicable_resources = {r["resource_name"] for r in non_app_mems if r["resource_name"]}

        generated: list[dict[str, Any]] = []

        for res in resources:
            opp = evaluate_resource_opportunity(res)
            if opp is None:
                continue

            # Recall memories relevant to this resource/team/workload
            recall_query = f"{res['name']} {res['team']} {res['workload_type']} {res['resource_type']}"
            recalled = adapter.recall(
                query=recall_query,
                team=res["team"],
                resource_name=res["name"],
                limit=5,
            )
            memory_summaries = [
                {
                    "id": m["id"],
                    "memory_type": m["memory_type"],
                    "content": m["content"],
                    "confidence": m["confidence"],
                    "relevance_score": m.get("relevance_score", 0.0),
                }
                for m in recalled
            ]

            matching = [c for c in active_constraints if _is_constraint_matching_resource(c, res, eval_date)]
            gen_match = None
            if not matching and res["name"] not in not_applicable_resources:
                gen_match = _find_generalization_candidate(res, active_constraints, cleared_resource_keys)

            caution_outcome = _find_outcome_caution(res, outcomes)

            # Determine status, confidence, risk, and transparent explanation
            status = "pending"
            confidence = opp["base_confidence"]
            risk_level = opp["risk_level"]
            clarification_question = None
            similar_ref = None
            applicable_constraints_out: list[dict[str, Any]] = []
            suppressed_count = 0

            existing = existing_recs.get(res["id"])
            prev_suppressed_count = int(existing["suppressed_count"]) if existing else 0

            if matching:
                primary = max(matching, key=lambda x: x["confidence"])
                status = "suppressed"
                confidence = round(float(primary["confidence"]), 2)
                suppressed_count = prev_suppressed_count + (1 if not existing or existing["status"] != "suppressed" else 0)
                applicable_constraints_out = [
                    {
                        "id": c["id"],
                        "constraint_type": c["constraint_type"],
                        "scope": c["scope"],
                        "reason": c["reason"],
                        "validity": c["validity"],
                        "expires_at": c.get("expires_at"),
                        "confidence": c["confidence"],
                    }
                    for c in matching
                ]
                if primary["constraint_type"] == "deployment_freeze":
                    expiry_note = f" (active until {primary['expires_at']})" if primary.get("expires_at") else ""
                    why_status = (
                        f"Recommendation suppressed due to active {primary['scope']}-level deployment freeze"
                        f"{expiry_note}: {primary['reason']}. Eligible to reactivate automatically after expiry."
                    )
                else:
                    why_status = (
                        f"Recommendation suppressed because the {res['team']} team previously reported "
                        f"a {primary['validity']} {primary['constraint_type'].replace('_', ' ')} constraint "
                        f"({primary['reason']}). This constraint is active as of {eval_date}."
                    )
            elif existing and existing["status"] == "accepted":
                # Keep already-accepted recommendations unless newly frozen
                status = "accepted"
                why_status = existing["why_status"]
                confidence = existing["confidence"]
                suppressed_count = prev_suppressed_count
            elif gen_match is not None:
                source_constraint, question = gen_match
                status = "needs_clarification"
                clarification_question = question
                similar_ref = source_constraint["resource_name"]
                confidence = round(min(0.68, float(source_constraint["confidence"]) * 0.72), 2)
                applicable_constraints_out = [
                    {
                        "id": source_constraint["id"],
                        "constraint_type": source_constraint["constraint_type"],
                        "scope": "candidate_generalization",
                        "reason": f"Learned from {source_constraint['resource_name']}: {source_constraint['reason']}",
                        "validity": source_constraint["validity"],
                        "expires_at": source_constraint.get("expires_at"),
                        "confidence": confidence,
                    }
                ]
                why_status = (
                    f"Holding recommendation for clarification: {res['name']} shares team ({res['team']}) "
                    f"and resource pattern with {source_constraint['resource_name']}, which has an active "
                    f"{source_constraint['constraint_type'].replace('_', ' ')} constraint. "
                    f"Asking engineer before assuming it applies."
                )
            elif caution_outcome is not None:
                status = "modified"
                confidence = round(max(0.35, opp["base_confidence"] - 0.18), 2)
                risk_level = "high"
                why_status = (
                    f"Modified to CAUTIOUS recommendation after prior {caution_outcome['outcome_type'].replace('_', ' ')} "
                    f"on {caution_outcome['resource_name']} ({caution_outcome['team']} team: "
                    f"+{caution_outcome['latency_delta_ms']:.0f}ms latency). "
                    f"Suggest staged/canary downsizing and load testing instead of direct change."
                )
            else:
                # Check if an expired constraint previously applied — highlight reactivation!
                expired_match = [
                    c for c in all_constraints
                    if not c["is_active"]
                    and c["validity"] == "temporary"
                    and (c.get("resource_name") == res["name"] or (c["scope"] == "team" and c.get("team") == res["team"]))
                ]
                if expired_match:
                    exp = expired_match[0]
                    why_status = (
                        f"Reactivated after temporary {exp['constraint_type'].replace('_', ' ')} "
                        f"expired on {exp.get('expires_at')}. Ready for engineer review."
                    )
                    confidence = round(min(0.95, opp["base_confidence"] + 0.04), 2)
                else:
                    why_status = (
                        f"Active optimization opportunity based on deterministic utilization analysis "
                        f"and no blocking constraints in memory as of {eval_date}."
                    )

            # Avoid duplicating rejected status unless constraint expired or absent
            rec_id = existing["id"] if existing else f"rec-{res['id'].replace('res-', '')}"

            if existing:
                conn.execute(
                    """
                    UPDATE recommendations SET
                        action_type = ?, current_instance = ?, recommended_instance = ?,
                        current_monthly_cost = ?, recommended_monthly_cost = ?,
                        estimated_monthly_savings = ?, estimated_annual_savings = ?,
                        utilization_pct = ?, status = ?, confidence = ?, risk_level = ?,
                        why_generated = ?, why_status = ?, clarification_question = ?,
                        applicable_constraints_json = ?, related_memories_json = ?,
                        similar_resource_ref = ?, suppressed_count = ?,
                        evaluation_date = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        opp["action_type"],
                        opp["current_instance"],
                        opp["recommended_instance"],
                        opp["current_monthly_cost"],
                        opp["recommended_monthly_cost"],
                        opp["estimated_monthly_savings"],
                        opp["estimated_annual_savings"],
                        opp["utilization_pct"],
                        status,
                        confidence,
                        risk_level,
                        opp["why_generated"],
                        why_status,
                        clarification_question,
                        json.dumps(applicable_constraints_out),
                        json.dumps(memory_summaries),
                        similar_ref,
                        suppressed_count,
                        eval_date,
                        now,
                        rec_id,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO recommendations (
                        id, resource_id, resource_name, action_type,
                        current_instance, recommended_instance,
                        current_monthly_cost, recommended_monthly_cost,
                        estimated_monthly_savings, estimated_annual_savings,
                        utilization_pct, status, confidence, risk_level,
                        why_generated, why_status, clarification_question,
                        applicable_constraints_json, related_memories_json,
                        similar_resource_ref, suppressed_count, is_simulated,
                        evaluation_date, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
                    """,
                    (
                        rec_id,
                        res["id"],
                        res["name"],
                        opp["action_type"],
                        opp["current_instance"],
                        opp["recommended_instance"],
                        opp["current_monthly_cost"],
                        opp["recommended_monthly_cost"],
                        opp["estimated_monthly_savings"],
                        opp["estimated_annual_savings"],
                        opp["utilization_pct"],
                        status,
                        confidence,
                        risk_level,
                        opp["why_generated"],
                        why_status,
                        clarification_question,
                        json.dumps(applicable_constraints_out),
                        json.dumps(memory_summaries),
                        similar_ref,
                        suppressed_count,
                        eval_date,
                        now,
                        now,
                    ),
                )
            row = conn.execute("SELECT * FROM recommendations WHERE id = ?", (rec_id,)).fetchone()
            generated.append(row_to_dict(row))

    return generated


async def process_decision(
    recommendation_id: str,
    decision: str,
    explanation: str,
    expires_at_override: Optional[str] = None,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """Process accept / reject / postpone decision, extract constraint, store memory & update beliefs."""
    with get_conn(db_path) as conn:
        rec = row_to_dict(conn.execute("SELECT * FROM recommendations WHERE id = ?", (recommendation_id,)).fetchone())
        if not rec:
            raise ValueError("Recommendation not found")
        res = row_to_dict(conn.execute("SELECT * FROM resources WHERE id = ?", (rec["resource_id"],)).fetchone())

    now = _now_iso()
    dec_id = f"dec-{uuid.uuid4().hex[:8]}"
    adapter = get_memory_adapter(db_path)

    extracted = None
    constraint_record = None
    constraint_id = None
    llm_mode = "none"

    if decision in ("reject", "postpone"):
        extracted_obj, llm_mode = await extract_constraint_from_explanation(
            explanation=explanation or f"Engineer chose to {decision} {rec['resource_name']}.",
            resource_name=rec["resource_name"],
            team=res["team"],
            decision=decision,
            expires_at_override=expires_at_override,
        )
        extracted = extracted_obj.model_dump()
        constraint_id = f"con-{uuid.uuid4().hex[:8]}"

        with get_conn(db_path) as conn:
            conn.execute(
                """
                INSERT INTO constraints (
                    id, constraint_type, scope, resource_id, resource_name, team,
                    workload_pattern, reason, validity, expires_at, confidence,
                    source_decision_id, is_active, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    constraint_id,
                    extracted["constraint_type"],
                    extracted["scope"],
                    res["id"],
                    res["name"],
                    extracted["team"],
                    extracted.get("workload_pattern"),
                    extracted["reason"],
                    extracted["validity"],
                    extracted.get("expires_at"),
                    extracted["confidence"],
                    dec_id,
                    now,
                    now,
                ),
            )
            constraint_record = row_to_dict(
                conn.execute("SELECT * FROM constraints WHERE id = ?", (constraint_id,)).fetchone()
            )

        # Store experience memory
        adapter.retain(
            memory_type="experience",
            content=(
                f"Engineer {decision.upper()}ED {rec['action_type']} on {rec['resource_name']} ({res['team']}): "
                f"{extracted['reason']} [type={extracted['constraint_type']}, validity={extracted['validity']}"
                + (f", expires={extracted['expires_at']}]" if extracted.get("expires_at") else "]")
            ),
            resource_name=rec["resource_name"],
            team=res["team"],
            workload_type=res["workload_type"],
            tags=["experience", decision, res["team"].lower(), extracted["constraint_type"]],
            confidence=extracted["confidence"],
        )

        # Reinforce or create evolving belief
        adapter.reinforce_or_create_belief(
            match_substring=extracted["constraint_type"].replace("_", " "),
            new_content=(
                f"{res['team']} team has active {extracted['validity']} {extracted['constraint_type'].replace('_', ' ')} "
                f"constraint ({extracted['reason']}). Check sibling {res['team']} resources before downsizing."
            ),
            resource_name=rec["resource_name"],
            team=res["team"],
            workload_type=res["workload_type"],
            tags=["belief", res["team"].lower(), extracted["constraint_type"], "learned"],
            confidence_delta=0.05,
            base_confidence=extracted["confidence"],
        )
    else:
        llm_mode = "not_required"
        adapter.retain(
            memory_type="experience",
            content=(
                f"Engineer ACCEPTED {rec['action_type']} on {rec['resource_name']} ({res['team']}), "
                f"projected savings ${rec['estimated_monthly_savings']:,.2f}/mo."
            ),
            resource_name=rec["resource_name"],
            team=res["team"],
            workload_type=res["workload_type"],
            tags=["experience", "accept", res["team"].lower(), res["environment"]],
            confidence=0.86,
        )

    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO decisions (
                id, recommendation_id, resource_id, resource_name, team,
                decision, explanation, extracted_constraint_json,
                constraint_id, llm_mode, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                dec_id,
                recommendation_id,
                res["id"],
                res["name"],
                res["team"],
                decision,
                explanation or f"Engineer selected {decision}.",
                json.dumps(extracted) if extracted else None,
                constraint_id,
                llm_mode,
                now,
            ),
        )
        new_status = "accepted" if decision == "accept" else "suppressed"
        conn.execute(
            "UPDATE recommendations SET status = ?, updated_at = ? WHERE id = ?",
            (new_status, now, recommendation_id),
        )

    # Re-run evaluation so sibling resources immediately reflect new constraints/generalizations!
    generate_recommendations(db_path=db_path)

    with get_conn(db_path) as conn:
        updated_rec = row_to_dict(conn.execute("SELECT * FROM recommendations WHERE id = ?", (recommendation_id,)).fetchone())
        dec_row = row_to_dict(conn.execute("SELECT * FROM decisions WHERE id = ?", (dec_id,)).fetchone())

    return {
        "decision": dec_row,
        "extracted_constraint": extracted,
        "constraint": constraint_record,
        "recommendation": updated_rec,
        "llm_mode": llm_mode,
        "memory_mode": adapter.mode,
    }


def process_clarification(
    recommendation_id: str,
    applies: bool,
    explanation: str = "",
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """Resolve a targeted similar-resource clarification question."""
    with get_conn(db_path) as conn:
        rec = row_to_dict(conn.execute("SELECT * FROM recommendations WHERE id = ?", (recommendation_id,)).fetchone())
        if not rec:
            raise ValueError("Recommendation not found")
        res = row_to_dict(conn.execute("SELECT * FROM resources WHERE id = ?", (rec["resource_id"],)).fetchone())

    adapter = get_memory_adapter(db_path)
    now = _now_iso()
    dec_id = f"dec-{uuid.uuid4().hex[:8]}"
    constraint_id = None
    ref_name = rec.get("similar_resource_ref") or "sibling resource"

    if applies:
        constraint_id = f"con-{uuid.uuid4().hex[:8]}"
        reason = explanation.strip() or f"Confirmed shared constraint with {ref_name} via agent clarification."
        with get_conn(db_path) as conn:
            conn.execute(
                """
                INSERT INTO constraints (
                    id, constraint_type, scope, resource_id, resource_name, team,
                    workload_pattern, reason, validity, expires_at, confidence,
                    source_decision_id, is_active, created_at, updated_at
                ) VALUES (?, 'scheduled_workload', 'resource', ?, ?, ?, 'shared constraint', ?, 'recurring', NULL, 0.91, ?, 1, ?, ?)
                """,
                (constraint_id, res["id"], res["name"], res["team"], reason, dec_id, now, now),
            )
        adapter.retain(
            memory_type="experience",
            content=f"Clarification CONFIRMED: {res['name']} shares constraint with {ref_name}. ({reason})",
            resource_name=res["name"],
            team=res["team"],
            workload_type=res["workload_type"],
            tags=["experience", "clarification_yes", res["team"].lower()],
            confidence=0.91,
        )
        adapter.reinforce_or_create_belief(
            match_substring="month-end",
            new_content=f"Confirmed multiple {res['team']} databases ({ref_name}, {res['name']}) share recurring month-end operational dependencies.",
            resource_name=res["name"],
            team=res["team"],
            workload_type=res["workload_type"],
            tags=["belief", res["team"].lower(), "generalization", "confirmed"],
            confidence_delta=0.06,
            base_confidence=0.90,
        )
    else:
        reason = explanation.strip() or f"Confirmed {res['name']} does NOT share the {ref_name} constraint."
        adapter.retain(
            memory_type="experience",
            content=f"Clarification CLEARED: {res['name']} does NOT share constraint from {ref_name}. ({reason})",
            resource_name=res["name"],
            team=res["team"],
            workload_type=res["workload_type"],
            tags=["experience", "clarification_no", "not_applicable", res["team"].lower()],
            confidence=0.90,
        )

    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO decisions (
                id, recommendation_id, resource_id, resource_name, team,
                decision, explanation, extracted_constraint_json,
                constraint_id, llm_mode, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?, 'clarification', ?)
            """,
            (
                dec_id,
                recommendation_id,
                res["id"],
                res["name"],
                res["team"],
                "clarify_yes" if applies else "clarify_no",
                reason,
                constraint_id,
                now,
            ),
        )

    generate_recommendations(db_path=db_path)

    with get_conn(db_path) as conn:
        updated_rec = row_to_dict(conn.execute("SELECT * FROM recommendations WHERE id = ?", (recommendation_id,)).fetchone())
    return {"clarification_applied": applies, "recommendation": updated_rec, "constraint_id": constraint_id}


def record_outcome(
    recommendation_id: str,
    outcome_type: str,
    monthly_savings_actual: float,
    latency_delta_ms: float,
    notes: str,
    db_path: Optional[str] = None,
) -> dict[str, Any]:
    """Record a post-decision outcome and adapt agent beliefs & caution levels."""
    with get_conn(db_path) as conn:
        rec = row_to_dict(conn.execute("SELECT * FROM recommendations WHERE id = ?", (recommendation_id,)).fetchone())
        if not rec:
            raise ValueError("Recommendation not found")
        res = row_to_dict(conn.execute("SELECT * FROM resources WHERE id = ?", (rec["resource_id"],)).fetchone())
        last_dec = conn.execute(
            "SELECT id FROM decisions WHERE recommendation_id = ? ORDER BY created_at DESC LIMIT 1",
            (recommendation_id,),
        ).fetchone()
        dec_id = last_dec["id"] if last_dec else None

    adapter = get_memory_adapter(db_path)
    out_id = f"out-{uuid.uuid4().hex[:8]}"
    now = _now_iso()

    is_negative = outcome_type in ("latency_alert", "rollback", "failed_deployment")
    if is_negative:
        belief_summary = (
            f"Increased caution on {res['team']} production workloads after {outcome_type.replace('_', ' ')} "
            f"on {res['name']} (+{latency_delta_ms:.0f}ms latency). Confidence reduced -0.18 on similar resources."
        )
        adapter.reinforce_or_create_belief(
            match_substring="caution",
            new_content=belief_summary,
            resource_name=res["name"],
            team=res["team"],
            workload_type=res["workload_type"],
            tags=["belief", res["team"].lower(), "caution", outcome_type],
            confidence_delta=0.07,
            base_confidence=0.83,
        )
    else:
        belief_summary = (
            f"Positive outcome ({outcome_type.replace('_', ' ')}) on {res['name']} ({res['team']}): "
            f"realized ${monthly_savings_actual:,.2f}/mo savings. Confidence boosted on similar {res['environment']} resources."
        )
        adapter.reinforce_or_create_belief(
            match_substring="safe",
            new_content=belief_summary,
            resource_name=res["name"],
            team=res["team"],
            workload_type=res["workload_type"],
            tags=["belief", res["team"].lower(), "safe", outcome_type],
            confidence_delta=0.05,
            base_confidence=0.88,
        )

    adapter.retain(
        memory_type="experience",
        content=f"Outcome {outcome_type.upper()} on {res['name']} ({res['team']}): {notes} (actual savings=${monthly_savings_actual:,.2f}/mo, latency_delta=+{latency_delta_ms:.0f}ms).",
        resource_name=res["name"],
        team=res["team"],
        workload_type=res["workload_type"],
        tags=["experience", "outcome", outcome_type, res["team"].lower()],
        confidence=0.92,
    )

    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO outcomes (
                id, recommendation_id, decision_id, resource_id, resource_name,
                team, outcome_type, monthly_savings_actual, latency_delta_ms,
                notes, belief_update_summary, recorded_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                out_id,
                recommendation_id,
                dec_id,
                res["id"],
                res["name"],
                res["team"],
                outcome_type,
                round(float(monthly_savings_actual), 2),
                round(float(latency_delta_ms), 1),
                notes,
                belief_summary,
                now,
            ),
        )
        outcome_row = row_to_dict(conn.execute("SELECT * FROM outcomes WHERE id = ?", (out_id,)).fetchone())

    generate_recommendations(db_path=db_path)
    return {"outcome": outcome_row, "belief_update_summary": belief_summary}
