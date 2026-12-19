import json
import logging
import sqlite3
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generator, Optional
from app.config import get_settings

logger = logging.getLogger("cloudmind.database")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS resources (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    resource_type TEXT NOT NULL,           -- vm | database | storage
    provider_service TEXT NOT NULL,        -- EC2 | RDS | S3 | EBS
    instance_class TEXT NOT NULL,
    region TEXT NOT NULL,
    team TEXT NOT NULL,
    workload_type TEXT NOT NULL,           -- transactional | settlement | reporting | batch_etl | api | staging | archive | sandbox | search | media | ingress
    business_criticality TEXT NOT NULL,    -- tier1 | tier2 | tier3
    environment TEXT NOT NULL,             -- prod | staging | dev
    cpu_utilization REAL NOT NULL,
    memory_utilization REAL NOT NULL,
    storage_utilization REAL,
    monthly_cost REAL NOT NULL,
    recommended_instance TEXT,
    peak_window TEXT,
    tags_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS constraints (
    id TEXT PRIMARY KEY,
    constraint_type TEXT NOT NULL,         -- scheduled_workload | deployment_freeze | security_audit | critical_workload | previous_outage | compliance_hold | custom
    scope TEXT NOT NULL DEFAULT 'resource',-- resource | team | global
    resource_id TEXT,
    resource_name TEXT,
    team TEXT,
    workload_pattern TEXT,
    reason TEXT NOT NULL,
    validity TEXT NOT NULL,                -- recurring | temporary | permanent
    expires_at TEXT,                       -- ISO date YYYY-MM-DD (nullable)
    confidence REAL NOT NULL DEFAULT 0.85,
    source_decision_id TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS recommendations (
    id TEXT PRIMARY KEY,
    resource_id TEXT NOT NULL,
    resource_name TEXT NOT NULL,
    action_type TEXT NOT NULL,             -- downsize_vm | downsize_db | tier_storage | remove_idle
    current_instance TEXT NOT NULL,
    recommended_instance TEXT NOT NULL,
    current_monthly_cost REAL NOT NULL,
    recommended_monthly_cost REAL NOT NULL,
    estimated_monthly_savings REAL NOT NULL,
    estimated_annual_savings REAL NOT NULL,
    utilization_pct REAL NOT NULL,
    status TEXT NOT NULL,                  -- pending | needs_clarification | suppressed | modified | accepted | rejected | postponed
    confidence REAL NOT NULL,
    risk_level TEXT NOT NULL,              -- low | medium | high
    why_generated TEXT NOT NULL,
    why_status TEXT NOT NULL,
    clarification_question TEXT,
    applicable_constraints_json TEXT NOT NULL DEFAULT '[]',
    related_memories_json TEXT NOT NULL DEFAULT '[]',
    similar_resource_ref TEXT,
    suppressed_count INTEGER NOT NULL DEFAULT 0,
    is_simulated INTEGER NOT NULL DEFAULT 0,
    evaluation_date TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (resource_id) REFERENCES resources (id)
);

CREATE TABLE IF NOT EXISTS decisions (
    id TEXT PRIMARY KEY,
    recommendation_id TEXT,
    resource_id TEXT NOT NULL,
    resource_name TEXT NOT NULL,
    team TEXT NOT NULL,
    decision TEXT NOT NULL,                -- accept | reject | postpone | clarify_yes | clarify_no
    explanation TEXT NOT NULL,
    extracted_constraint_json TEXT,
    constraint_id TEXT,
    llm_mode TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS outcomes (
    id TEXT PRIMARY KEY,
    recommendation_id TEXT,
    decision_id TEXT,
    resource_id TEXT NOT NULL,
    resource_name TEXT NOT NULL,
    team TEXT NOT NULL,
    outcome_type TEXT NOT NULL,            -- successful_downsize | savings_achieved | latency_alert | rollback | failed_deployment
    monthly_savings_actual REAL NOT NULL DEFAULT 0.0,
    latency_delta_ms REAL NOT NULL DEFAULT 0.0,
    notes TEXT NOT NULL,
    belief_update_summary TEXT NOT NULL,
    recorded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY,
    bank_id TEXT NOT NULL,
    memory_type TEXT NOT NULL,             -- fact | experience | belief
    content TEXT NOT NULL,
    resource_name TEXT,
    team TEXT,
    workload_type TEXT,
    tags_json TEXT NOT NULL DEFAULT '[]',
    confidence REAL NOT NULL DEFAULT 0.75,
    evidence_count INTEGER NOT NULL DEFAULT 1,
    adapter_source TEXT NOT NULL DEFAULT 'local', -- local | hindsight
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS simulation_runs (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS app_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def get_db_path(override: Optional[str] = None) -> Path:
    path_str = override or get_settings().database_path
    path = Path(path_str)
    if not path.is_absolute():
        backend_root = Path(__file__).resolve().parent.parent
        path = backend_root / path
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Verify directory is writable if DB does not exist yet
        if not path.exists():
            test_file = path.parent / ".cloudmind_write_check"
            test_file.touch(exist_ok=True)
            test_file.unlink(missing_ok=True)
        return path
    except OSError as exc:
        fallback = Path(tempfile.gettempdir()) / "cloudmind_ai" / path.name
        fallback.parent.mkdir(parents=True, exist_ok=True)
        logger.warning(
            "Database path %s is not writable (%s); falling back to %s.",
            path,
            exc,
            fallback,
        )
        return fallback


@contextmanager
def get_conn(db_path: Optional[str] = None) -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(str(get_db_path(db_path)), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Optional[str] = None) -> None:
    with get_conn(db_path) as conn:
        conn.executescript(SCHEMA_SQL)


def row_to_dict(row: Optional[sqlite3.Row]) -> Optional[dict[str, Any]]:
    if row is None:
        return None
    d = dict(row)
    for key in list(d.keys()):
        if key.endswith("_json") and isinstance(d[key], str):
            base = key[:-5]
            try:
                d[base] = json.loads(d[key])
            except json.JSONDecodeError:
                d[base] = []
            del d[key]
    return d


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [row_to_dict(r) for r in rows if r is not None]
