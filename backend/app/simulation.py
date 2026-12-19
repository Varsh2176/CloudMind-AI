"""
Interactive 4-Week Hackathon Simulation: Memory OFF vs. Memory ON.

Explicitly marks all metrics and trajectories as simulated synthetic data.
Runs deterministically so judges can compare:
- Mode A (Memory OFF): Stateless FinOps tool that repeats rejected recommendations & ignores freezes/outcomes.
- Mode B (Memory ON): Hindsight-style memory agent that learns, generalizes via targeted questions,
  enforces expiring freezes, and adapts caution after incidents.
"""
import json
import logging
import random
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from app.config import get_settings
from app.database import get_conn

logger = logging.getLogger("cloudmind.simulation")

DEFAULT_SIMULATION_PATH = Path(__file__).resolve().parent / "data" / "simulation_default.json"
REQUIRED_SIMULATION_KEYS = ("weeks", "comparison", "progression_curve", "simulated")


def _compute_simulation_payload(
    seed: Optional[int] = None,
    run_id: Optional[str] = None,
    created_at: Optional[str] = None,
    mode: str = "demo+local",
) -> dict[str, Any]:
    effective_seed = get_settings().simulation_seed if seed is None else int(seed)
    # Seed RNG explicitly so any future stochastic step remains reproducible.
    random.Random(effective_seed)
    now = created_at or datetime.now(timezone.utc).isoformat()
    effective_id = run_id or f"sim-default-seed-{effective_seed}"

    weeks: list[dict[str, Any]] = [
        {
            "week": 1,
            "date": "2026-12-04",
            "title": "Month-End Settlement Rejection",
            "scenario": "Downsizing recommendation generated for payments-db (db.r6g.2xlarge -> db.r6g.large, $740/mo est. savings).",
            "engineer_input": "Do not downsize this database. It handles month-end settlement processing and spikes to 94% CPU.",
            "memory_off": {
                "agent_action": "Recommends downsizing payments-db ($740/mo). Engineer rejects it.",
                "status": "Rejected",
                "repeated_warning": False,
                "constraints_extracted": 0,
                "questions_asked": 0,
                "reasoning": "No memory layer active. Rejection text is discarded after closing the ticket.",
                "metrics_delta": {
                    "repeated_recommendations": 0,
                    "repeated_rejections": 0,
                    "accepted": 0,
                    "estimated_savings": 0,
                    "constraints_identified": 0,
                    "questions_asked": 0,
                },
            },
            "memory_on": {
                "agent_action": "Extracts structured constraint, stores Experience + Belief, and suppresses future payments-db downsizing.",
                "status": "Suppressed (Learned)",
                "extracted_constraint": {
                    "constraint_type": "scheduled_workload",
                    "resource": "payments-db",
                    "team": "Payments",
                    "reason": "Month-end settlement processing",
                    "validity": "recurring",
                    "confidence": 0.90,
                },
                "constraints_extracted": 1,
                "questions_asked": 0,
                "reasoning": "Retained experience in memory bank and formed belief: Payments team DBs may carry recurring month-end settlement spikes.",
                "metrics_delta": {
                    "repeated_recommendations": 0,
                    "repeated_rejections": 0,
                    "accepted": 0,
                    "estimated_savings": 0,
                    "constraints_identified": 1,
                    "questions_asked": 0,
                },
            },
        },
        {
            "week": 2,
            "date": "2026-12-11",
            "title": "Similar-Resource Generalization",
            "scenario": "Agent encounters payments-reporting-db (same Payments team, RDS, 16.4% CPU) AND re-scans payments-db.",
            "engineer_input": "Question answered: 'Yes, payments-reporting-db also supports month-end reconciliation.'",
            "memory_off": {
                "agent_action": "Blindly re-recommends downsizing BOTH payments-db and payments-reporting-db. Engineer rejects both!",
                "status": "2 Rejections (1 Repeated)",
                "repeated_warning": True,
                "constraints_extracted": 0,
                "questions_asked": 0,
                "reasoning": "Stateless engine treats every weekly scan as fresh. Cannot recall payments-db rejection or recognize sibling DB relationship.",
                "metrics_delta": {
                    "repeated_recommendations": 1,
                    "repeated_rejections": 1,
                    "accepted": 0,
                    "estimated_savings": 0,
                    "constraints_identified": 0,
                    "questions_asked": 0,
                },
            },
            "memory_on": {
                "agent_action": "Suppresses payments-db automatically. Holds payments-reporting-db and asks: 'Does this database also support month-end settlement processing?'",
                "status": "Suppressed + Targeted Question",
                "extracted_constraint": {
                    "constraint_type": "scheduled_workload",
                    "resource": "payments-reporting-db",
                    "team": "Payments",
                    "reason": "Confirmed shared month-end reconciliation dependency",
                    "validity": "recurring",
                    "confidence": 0.91,
                },
                "constraints_extracted": 1,
                "questions_asked": 1,
                "reasoning": "Retrieved Payments team belief (0.86 confidence). Avoided blind assumption — asked 1 targeted question and confirmed constraint.",
                "metrics_delta": {
                    "repeated_recommendations": 0,
                    "repeated_rejections": 0,
                    "accepted": 0,
                    "estimated_savings": 0,
                    "constraints_identified": 1,
                    "questions_asked": 1,
                },
            },
        },
        {
            "week": 3,
            "date": "2026-12-18",
            "title": "Temporary Deployment Freeze (Expires Jan 5)",
            "scenario": "Optimization batch flags checkout-api-prod and staging-api-cluster during holiday peak.",
            "engineer_input": "Freeze all Platform production infrastructure changes until January 5, 2027.",
            "memory_off": {
                "agent_action": "Re-alerts on checkout-api-prod every cycle AND repeats payments-db & payments-reporting-db. Accepts only dev-sandbox-db.",
                "status": "Alert Fatigue (3 Repeated)",
                "repeated_warning": True,
                "constraints_extracted": 0,
                "questions_asked": 0,
                "reasoning": "No concept of temporary expiration dates. Cannot hold prod changes while still allowing non-prod savings.",
                "metrics_delta": {
                    "repeated_recommendations": 3,
                    "repeated_rejections": 2,
                    "accepted": 1,
                    "estimated_savings": 192,
                    "constraints_identified": 0,
                    "questions_asked": 0,
                },
            },
            "memory_on": {
                "agent_action": "Stores team-scoped temporary freeze (expires 2027-01-05). Suppresses Platform prod changes; safely accepts dev-sandbox-db & core-audit-logs-s3 ($906/mo).",
                "status": "Freeze Enforced + Safe Wins Accepted",
                "extracted_constraint": {
                    "constraint_type": "deployment_freeze",
                    "resource": "checkout-api-prod",
                    "team": "Platform",
                    "reason": "Holiday peak freeze until 2027-01-05",
                    "validity": "temporary",
                    "expires_at": "2027-01-05",
                    "confidence": 0.94,
                },
                "constraints_extracted": 1,
                "questions_asked": 0,
                "reasoning": "Scoped freeze strictly to Platform prod environment until 2027-01-05 so safe non-prod/storage savings proceed without violation.",
                "metrics_delta": {
                    "repeated_recommendations": 0,
                    "repeated_rejections": 0,
                    "accepted": 2,
                    "estimated_savings": 906,
                    "constraints_identified": 1,
                    "questions_asked": 0,
                },
            },
        },
        {
            "week": 4,
            "date": "2027-01-06",
            "title": "Outcome-Based Learning & Post-Freeze Reactivation",
            "scenario": "Temporary freeze expired on Jan 5. Meanwhile, Analytics team reports +148ms latency alert after ml-feature-store downsizing trial.",
            "engineer_input": "Outcome logged: LATENCY_ALERT (+148ms) on ml-feature-store. Rolled back to db.r6g.xlarge.",
            "memory_off": {
                "agent_action": "Recommends aggressive downsizing on analytics-warehouse-db with 85% naive confidence AND re-flags payments DBs again.",
                "status": "Unsafe Aggressive Recommendation",
                "repeated_warning": True,
                "constraints_extracted": 0,
                "questions_asked": 0,
                "reasoning": "Does not ingest post-decision outcomes. Fails to learn caution from the ml-feature-store rollback.",
                "metrics_delta": {
                    "repeated_recommendations": 4,
                    "repeated_rejections": 3,
                    "accepted": 1,
                    "estimated_savings": 192,
                    "constraints_identified": 0,
                    "questions_asked": 0,
                },
            },
            "memory_on": {
                "agent_action": "Auto-reactivates checkout-api-prod after Jan 5 freeze expiry. Lowers confidence (-18%) on analytics-warehouse-db & flags it for canary rollout. Accepts media-cdn-origin-s3 ($176/mo) & legacy-billing-ebs ($576/mo).",
                "status": "Adapted Caution + Freeze Lifted",
                "extracted_constraint": {
                    "constraint_type": "previous_outage",
                    "resource": "ml-feature-store",
                    "team": "Analytics",
                    "reason": "Latency alert (+148ms) triggered rollback; cautious mode applied to Analytics prod DBs",
                    "validity": "recurring",
                    "confidence": 0.85,
                },
                "constraints_extracted": 1,
                "questions_asked": 1,
                "reasoning": "Balanced learning: prior failure raises caution & lowers confidence without permanently blocking Analytics optimization.",
                "metrics_delta": {
                    "repeated_recommendations": 0,
                    "repeated_rejections": 0,
                    "accepted": 2,
                    "estimated_savings": 752,
                    "constraints_identified": 1,
                    "questions_asked": 1,
                },
            },
        },
    ]

    # Aggregate totals across 4 weeks
    def sum_mode(mode_key: str) -> dict[str, int]:
        totals = {
            "repeated_recommendations": 0,
            "repeated_rejections": 0,
            "accepted_recommendations": 0,
            "estimated_monthly_savings": 0,
            "constraints_identified": 0,
            "questions_asked": 0,
        }
        for w in weeks:
            d = w[mode_key]["metrics_delta"]
            totals["repeated_recommendations"] += d["repeated_recommendations"]
            totals["repeated_rejections"] += d["repeated_rejections"]
            totals["accepted_recommendations"] += d["accepted"]
            totals["estimated_monthly_savings"] += d["estimated_savings"]
            totals["constraints_identified"] += d["constraints_identified"]
            totals["questions_asked"] += d["questions_asked"]
        return totals

    off_totals = sum_mode("memory_off")
    on_totals = sum_mode("memory_on")

    # Interaction progression curve across interactions 1, 5, and 20 (explicitly simulated)
    progression_curve = [
        {
            "interaction": "Interaction 1",
            "step": 1,
            "memory_off_repeated_rejections": 1,
            "memory_on_repeated_rejections": 1,
            "memory_off_precision_pct": 35,
            "memory_on_precision_pct": 42,
            "memory_on_confidence_pct": 52,
            "memory_off_savings_monthly": 0,
            "memory_on_savings_monthly": 192,
        },
        {
            "interaction": "Interaction 5",
            "step": 5,
            "memory_off_repeated_rejections": 4,
            "memory_on_repeated_rejections": 1,
            "memory_off_precision_pct": 36,
            "memory_on_precision_pct": 74,
            "memory_on_confidence_pct": 79,
            "memory_off_savings_monthly": 192,
            "memory_on_savings_monthly": 906,
        },
        {
            "interaction": "Interaction 20",
            "step": 20,
            "memory_off_repeated_rejections": 14,
            "memory_on_repeated_rejections": 2,
            "memory_off_precision_pct": 38,
            "memory_on_precision_pct": 91,
            "memory_on_confidence_pct": 92,
            "memory_off_savings_monthly": 580,
            "memory_on_savings_monthly": 2410,
        },
    ]

    result = {
        "id": effective_id,
        "created_at": now,
        "simulated": True,
        "disclaimer": "All figures, resource metrics, and interaction trajectories are synthetic hackathon simulation data — not real-world production measurements.",
        "metadata": {
            "simulated": True,
            "seed": effective_seed,
            "weeks": len(weeks),
            "mode": mode,
            "timestamp": now,
        },
        "weeks": weeks,
        "comparison": {
            "memory_off": off_totals,
            "memory_on": on_totals,
        },
        "progression_curve": progression_curve,
    }
    return result


def write_precomputed_simulation(
    output_path: Optional[Path] = None,
    seed: Optional[int] = None,
    mode: str = "demo+local",
) -> dict[str, Any]:
    """Generate and persist the deterministic default simulation JSON snapshot."""
    target = Path(output_path) if output_path else DEFAULT_SIMULATION_PATH
    effective_seed = get_settings().simulation_seed if seed is None else int(seed)
    payload = _compute_simulation_payload(
        seed=effective_seed,
        run_id=f"sim-default-seed-{effective_seed}",
        mode=mode,
    )
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        logger.info("Wrote precomputed simulation snapshot to %s (seed=%d).", target, effective_seed)
    except OSError as exc:
        logger.warning(
            "Could not write precomputed simulation snapshot to %s (%s); serving in-memory payload.",
            target,
            exc,
        )
    return payload


def load_precomputed_simulation(
    input_path: Optional[Path] = None,
    regenerate_if_missing: bool = True,
) -> Optional[dict[str, Any]]:
    """Load the versioned default simulation JSON; regenerate once if missing or corrupt."""
    target = Path(input_path) if input_path else DEFAULT_SIMULATION_PATH
    if target.exists():
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(data, dict) and all(k in data for k in REQUIRED_SIMULATION_KEYS):
                return data
            logger.warning("Precomputed simulation file %s is missing required keys; regenerating.", target)
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Precomputed simulation file %s is corrupt (%s); regenerating.", target, exc)
    else:
        logger.info("Precomputed simulation file %s not found; regenerating.", target)

    if regenerate_if_missing:
        return write_precomputed_simulation(output_path=target)
    return None


def run_four_week_simulation(
    db_path: Optional[str] = None,
    seed: Optional[int] = None,
    persist: bool = True,
) -> dict[str, Any]:
    """Run the 4-week simulation. Only persists to SQLite when persist=True."""
    now = datetime.now(timezone.utc).isoformat()
    run_id = f"sim-{uuid.uuid4().hex[:8]}"
    settings = get_settings()
    mode = f"{settings.effective_llm_mode}+{'hindsight' if settings.hindsight_enabled else 'local'}"
    result = _compute_simulation_payload(seed=seed, run_id=run_id, created_at=now, mode=mode)

    if persist:
        with get_conn(db_path) as conn:
            conn.execute(
                "INSERT INTO simulation_runs (id, created_at, payload_json) VALUES (?, ?, ?)",
                (run_id, now, json.dumps(result)),
            )

    return result


def get_latest_simulation(db_path: Optional[str] = None) -> dict[str, Any]:
    """Return the latest explicit DB run, or serve the precomputed deterministic JSON without writing to SQLite."""
    with get_conn(db_path) as conn:
        row = conn.execute(
            "SELECT payload_json FROM simulation_runs ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
    if row:
        return json.loads(row["payload_json"])
    return load_precomputed_simulation(regenerate_if_missing=True) or run_four_week_simulation(
        db_path=db_path, persist=False
    )
