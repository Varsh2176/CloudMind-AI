"""
Hindsight Memory Adapter + Clearly Separated Local SQLite Memory Adapter.

Verified Hindsight Python SDK interface (Vectorize `hindsight-client`):
    from hindsight_client import Hindsight
    client = Hindsight(base_url="http://localhost:8888", api_key="...")
    client.retain(bank_id=..., content=..., tags=..., timestamp=...)
    client.recall(bank_id=..., query=..., budget="mid", types=["world", "experience", "observation"])
    client.reflect(bank_id=..., query=..., budget="high")

When HINDSIGHT_ENABLED is false, `hindsight-client` is not installed, or the server
is unreachable, this module transparently uses `LocalMemoryAdapter` backed by SQLite,
reporting `adapter_mode="local"` so the UI never fakes a live Hindsight connection.
"""
import json
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Optional
import httpx
from app.config import get_settings, mask_secret
from app.database import get_conn, rows_to_dicts

logger = logging.getLogger("cloudmind.memory")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _tokenize(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9\-]+", (text or "").lower()) if len(t) >= 2}


class LocalMemoryAdapter:
    """Biomimetic SQLite-backed memory adapter mirroring Hindsight's retain/recall/reflect model."""

    mode: str = "local"

    def __init__(self, bank_id: str, db_path: Optional[str] = None):
        self.bank_id = bank_id
        self.db_path = db_path

    def retain(
        self,
        memory_type: str,
        content: str,
        resource_name: Optional[str] = None,
        team: Optional[str] = None,
        workload_type: Optional[str] = None,
        tags: Optional[list[str]] = None,
        confidence: float = 0.80,
        evidence_count: int = 1,
    ) -> dict[str, Any]:
        mid = f"mem-{uuid.uuid4().hex[:10]}"
        now = _now_iso()
        clean_tags = sorted(set(tags or []))
        with get_conn(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO memories (
                    id, bank_id, memory_type, content, resource_name, team,
                    workload_type, tags_json, confidence, evidence_count,
                    adapter_source, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'local', ?, ?)
                """,
                (
                    mid,
                    self.bank_id,
                    memory_type,
                    content,
                    resource_name,
                    team,
                    workload_type,
                    json.dumps(clean_tags),
                    round(max(0.05, min(0.99, float(confidence))), 3),
                    evidence_count,
                    now,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM memories WHERE id = ?", (mid,)).fetchone()
        return rows_to_dicts([row])[0]

    def reinforce_or_create_belief(
        self,
        match_substring: str,
        new_content: str,
        resource_name: Optional[str],
        team: Optional[str],
        workload_type: Optional[str],
        tags: list[str],
        confidence_delta: float,
        base_confidence: float = 0.78,
    ) -> dict[str, Any]:
        now = _now_iso()
        with get_conn(self.db_path) as conn:
            existing = conn.execute(
                """
                SELECT * FROM memories
                WHERE memory_type = 'belief' AND team = ? AND lower(content) LIKE ?
                ORDER BY updated_at DESC LIMIT 1
                """,
                (team, f"%{match_substring.lower()}%"),
            ).fetchone()
            if existing:
                new_conf = round(max(0.15, min(0.98, float(existing["confidence"]) + confidence_delta)), 3)
                new_ev = int(existing["evidence_count"]) + 1
                conn.execute(
                    """
                    UPDATE memories
                    SET content = ?, confidence = ?, evidence_count = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (new_content, new_conf, new_ev, now, existing["id"]),
                )
                row = conn.execute("SELECT * FROM memories WHERE id = ?", (existing["id"],)).fetchone()
                return rows_to_dicts([row])[0]

        return self.retain(
            memory_type="belief",
            content=new_content,
            resource_name=resource_name,
            team=team,
            workload_type=workload_type,
            tags=tags,
            confidence=base_confidence,
            evidence_count=1,
        )

    def recall(
        self,
        query: str,
        memory_types: Optional[list[str]] = None,
        team: Optional[str] = None,
        resource_name: Optional[str] = None,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        """Multi-strategy local recall: exact entity + team + keyword overlap + confidence weighting."""
        with get_conn(self.db_path) as conn:
            if memory_types:
                placeholders = ",".join("?" for _ in memory_types)
                rows = conn.execute(
                    f"SELECT * FROM memories WHERE bank_id = ? AND memory_type IN ({placeholders})",
                    [self.bank_id, *memory_types],
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM memories WHERE bank_id = ?",
                    (self.bank_id,),
                ).fetchall()

        all_memories = rows_to_dicts(rows)
        q_tokens = _tokenize(query)
        scored: list[tuple[float, dict[str, Any]]] = []

        for mem in all_memories:
            score = 0.0
            content_tokens = _tokenize(mem["content"])
            tag_tokens = _tokenize(" ".join(mem.get("tags", [])))
            overlap = q_tokens & (content_tokens | tag_tokens)
            score += len(overlap) * 1.15

            if resource_name and mem.get("resource_name") == resource_name:
                score += 6.0
            if team and mem.get("team") and mem["team"].lower() == team.lower():
                score += 3.5
            if mem.get("memory_type") == "belief":
                score += 0.8
            elif mem.get("memory_type") == "experience":
                score += 0.5

            # Weight by learned confidence and evidence count
            score *= 0.6 + 0.4 * float(mem.get("confidence", 0.7))
            score += min(1.5, int(mem.get("evidence_count", 1)) * 0.25)

            if score > 0.9 or not query.strip():
                mem_copy = dict(mem)
                mem_copy["relevance_score"] = round(score, 2)
                scored.append((score, mem_copy))

        scored.sort(key=lambda x: (x[0], x[1]["confidence"], x[1]["updated_at"]), reverse=True)
        return [item for _, item in scored[:limit]]

    def reflect(self, query: str) -> dict[str, Any]:
        """Synthesize facts, experiences, and beliefs relevant to a query."""
        matches = self.recall(query=query, limit=10)
        facts = [m for m in matches if m["memory_type"] == "fact"]
        experiences = [m for m in matches if m["memory_type"] == "experience"]
        beliefs = [m for m in matches if m["memory_type"] == "belief"]

        parts = []
        if beliefs:
            parts.append(f"Active belief ({beliefs[0]['confidence']:.0%} confidence): {beliefs[0]['content']}")
        if experiences:
            parts.append(f"Most relevant past experience: {experiences[0]['content']}")
        if facts:
            parts.append(f"Known infrastructure fact: {facts[0]['content']}")
        if not parts:
            parts.append("No strong prior memories matched this query. The agent will rely on deterministic cost metrics and request engineer input if uncertain.")

        return {
            "query": query,
            "adapter_mode": self.mode,
            "bank_id": self.bank_id,
            "synthesis": " ".join(parts),
            "supporting_counts": {
                "facts": len(facts),
                "experiences": len(experiences),
                "beliefs": len(beliefs),
            },
            "supporting_memories": matches[:6],
        }

    def list_all(self, memory_type: Optional[str] = None, team: Optional[str] = None) -> list[dict[str, Any]]:
        clauses = ["bank_id = ?"]
        params: list[Any] = [self.bank_id]
        if memory_type:
            clauses.append("memory_type = ?")
            params.append(memory_type)
        if team:
            clauses.append("team = ?")
            params.append(team)
        sql = f"SELECT * FROM memories WHERE {' AND '.join(clauses)} ORDER BY updated_at DESC"
        with get_conn(self.db_path) as conn:
            rows = conn.execute(sql, params).fetchall()
        return rows_to_dicts(rows)


class HindsightMemoryAdapter(LocalMemoryAdapter):
    """
    Hybrid adapter that forwards retain/recall/reflect to a live Vectorize Hindsight
    server via `hindsight-client` when configured, while keeping SQLite in sync for fast
    UI indexing and structured dashboards.
    """

    def __init__(self, base_url: str, api_key: str, bank_id: str, db_path: Optional[str] = None):
        super().__init__(bank_id=bank_id, db_path=db_path)
        self.base_url = base_url
        self.api_key = api_key
        self._client = None
        self.mode = "local_fallback"
        self._init_remote_client()

    def _is_server_reachable(self) -> bool:
        try:
            with httpx.Client(timeout=1.5) as probe:
                probe.get(self.base_url.rstrip("/"))
            return True
        except httpx.HTTPError as exc:
            logger.warning(
                "Hindsight server at %s is unreachable (%s, key=%s); falling back to local SQLite memory.",
                self.base_url,
                type(exc).__name__,
                mask_secret(self.api_key),
            )
            return False

    def _init_remote_client(self) -> None:
        if not self.base_url.strip():
            logger.warning(
                "HINDSIGHT_ENABLED=true but HINDSIGHT_BASE_URL is empty; falling back to local SQLite memory."
            )
            self._client = None
            self.mode = "local_fallback"
            return
        try:
            from hindsight_client import Hindsight  # type: ignore
        except ImportError:
            logger.warning(
                "HINDSIGHT_ENABLED=true but optional package 'hindsight-client' is not installed; falling back to local SQLite memory."
            )
            self._client = None
            self.mode = "local_fallback"
            return
        except Exception as exc:
            logger.warning(
                "Failed to import 'hindsight-client' (%s); falling back to local SQLite memory.",
                type(exc).__name__,
            )
            self._client = None
            self.mode = "local_fallback"
            return

        if not self._is_server_reachable():
            self._client = None
            self.mode = "local_fallback"
            return

        try:
            kwargs: dict[str, Any] = {"base_url": self.base_url}
            if self.api_key:
                kwargs["api_key"] = self.api_key
            self._client = Hindsight(**kwargs)
            self.mode = "hindsight_live"
        except Exception as exc:
            logger.warning(
                "Failed to initialize Hindsight client for %s (%s, key=%s); falling back to local SQLite memory.",
                self.base_url,
                type(exc).__name__,
                mask_secret(self.api_key),
            )
            self._client = None
            self.mode = "local_fallback"

    def retain(
        self,
        memory_type: str,
        content: str,
        resource_name: Optional[str] = None,
        team: Optional[str] = None,
        workload_type: Optional[str] = None,
        tags: Optional[list[str]] = None,
        confidence: float = 0.80,
        evidence_count: int = 1,
    ) -> dict[str, Any]:
        local_rec = super().retain(
            memory_type=memory_type,
            content=content,
            resource_name=resource_name,
            team=team,
            workload_type=workload_type,
            tags=tags,
            confidence=confidence,
            evidence_count=evidence_count,
        )
        if self._client is not None:
            try:
                self._client.retain(
                    bank_id=self.bank_id,
                    content=f"[{memory_type.upper()}] {content}",
                    tags=tags or [],
                )
                with get_conn(self.db_path) as conn:
                    conn.execute(
                        "UPDATE memories SET adapter_source = 'hindsight' WHERE id = ?",
                        (local_rec["id"],),
                    )
                local_rec["adapter_source"] = "hindsight"
            except Exception as exc:
                logger.warning(
                    "Hindsight retain failed (%s); memory remains persisted in local SQLite.",
                    type(exc).__name__,
                )
        return local_rec

    def reflect(self, query: str) -> dict[str, Any]:
        if self._client is not None:
            try:
                remote = self._client.reflect(bank_id=self.bank_id, query=query)
                base = super().reflect(query)
                base["adapter_mode"] = "hindsight_live"
                base["synthesis"] = str(getattr(remote, "text", remote))
                return base
            except Exception as exc:
                logger.warning(
                    "Hindsight reflect failed (%s); falling back to local SQLite reflection.",
                    type(exc).__name__,
                )
        return super().reflect(query)


def get_memory_adapter(db_path: Optional[str] = None) -> LocalMemoryAdapter:
    settings = get_settings()
    if settings.hindsight_enabled:
        return HindsightMemoryAdapter(
            base_url=settings.hindsight_base_url,
            api_key=settings.hindsight_api_key,
            bank_id=settings.hindsight_bank_id,
            db_path=db_path,
        )
    return LocalMemoryAdapter(bank_id=settings.hindsight_bank_id, db_path=db_path)
