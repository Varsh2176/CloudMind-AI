"""
Hindsight Memory Adapter + Clearly Separated Local SQLite Memory Adapter.

Verified Hindsight Python SDK interface (Vectorize / Hindsight AI `hindsight-client==1.3.3`):
    from hindsight_client import Hindsight
    client = Hindsight(base_url="https://api.hindsight.ai", api_key="...")
    client.get_bank_config(bank_id=...)
    client.retain(bank_id=..., content=..., tags=..., timestamp=...)
    client.recall(bank_id=..., query=..., budget="mid", types=["world", "experience", "observation"])
    client.reflect(bank_id=..., query=..., budget="mid")

When HINDSIGHT_ENABLED is false, `hindsight-client` is not installed, authentication
fails, or the server is unreachable, this module transparently uses `LocalMemoryAdapter`
backed by SQLite, reporting `adapter_mode="local"` or `"local_fallback"` so the UI never
fakes a live Hindsight connection.
"""
import asyncio
import concurrent.futures
import json
import logging
import re
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Optional
from app.config import get_settings, mask_secret
from app.database import get_conn, rows_to_dicts

logger = logging.getLogger("cloudmind.memory")

_HINDSIGHT_TO_LOCAL_TYPE = {
    "world": "fact",
    "experience": "experience",
    "observation": "belief",
}
_LOCAL_TO_HINDSIGHT_TYPE = {
    "fact": "world",
    "experience": "experience",
    "belief": "observation",
}
_ADAPTER_CACHE_LOCK = threading.Lock()
_ADAPTER_CACHE: dict[tuple[str, str, str, Optional[str]], tuple[float, "HindsightMemoryAdapter"]] = {}
_CACHE_TTL_LIVE_SEC = 300.0
_CACHE_TTL_FALLBACK_SEC = 30.0
_HINDSIGHT_TIMEOUT_SEC = 10.0


def reset_memory_adapter_cache() -> None:
    """Close and clear cached HindsightMemoryAdapter instances (useful in tests)."""
    with _ADAPTER_CACHE_LOCK:
        for _, adapter in _ADAPTER_CACHE.values():
            adapter.close()
        _ADAPTER_CACHE.clear()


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

    def __init__(
        self,
        base_url: str,
        api_key: str,
        bank_id: str,
        db_path: Optional[str] = None,
        timeout: float = _HINDSIGHT_TIMEOUT_SEC,
    ):
        super().__init__(bank_id=bank_id, db_path=db_path)
        self.base_url = (base_url or "").strip().rstrip("/")
        self.api_key = (api_key or "").strip()
        self.timeout = timeout
        self._client = None
        self.mode = "local_fallback"
        self.auth_error: Optional[str] = None
        self._init_remote_client()

    def close(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None

    @staticmethod
    def _has_running_event_loop() -> bool:
        try:
            asyncio.get_running_loop()
            return True
        except RuntimeError:
            return False

    def _build_client(self, hindsight_cls: Any) -> Any:
        kwargs: dict[str, Any] = {
            "base_url": self.base_url,
            "timeout": self.timeout,
            "max_attempts": 1,
        }
        if self.api_key:
            kwargs["api_key"] = self.api_key
        return hindsight_cls(**kwargs)

    def _call_sdk(self, method_name: str, **kwargs: Any) -> Any:
        """
        Invoke a sync Hindsight SDK 1.3.3 method safely from both sync and async contexts.

        `hindsight_client._run_async` calls `loop.run_until_complete()`, which raises
        `RuntimeError` inside FastAPI's async lifespan or `async def` routes. When an
        event loop is already running on the current thread, run the call in a short-lived
        worker thread with its own client instance and close it cleanly afterwards.
        """
        if self._client is None:
            raise RuntimeError("Hindsight client is not initialized")
        if self._has_running_event_loop():
            hindsight_cls = type(self._client)

            def _run_in_thread() -> Any:
                thread_client = self._build_client(hindsight_cls)
                try:
                    return getattr(thread_client, method_name)(**kwargs)
                finally:
                    try:
                        thread_client.close()
                    except Exception:
                        pass

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(_run_in_thread).result(timeout=self.timeout + 5.0)
        return getattr(self._client, method_name)(**kwargs)

    def _verify_authenticated_connection(self, client: Any) -> bool:
        """
        Confirm both reachability AND valid API-key authentication against Hindsight Cloud
        by reading the configured bank. Never reports live merely because HTTP responds.
        """
        try:
            if self._has_running_event_loop():
                hindsight_cls = type(client)

                def _probe_in_thread() -> Any:
                    probe_client = self._build_client(hindsight_cls)
                    try:
                        return probe_client.get_bank_config(bank_id=self.bank_id)
                    finally:
                        try:
                            probe_client.close()
                        except Exception:
                            pass

                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    pool.submit(_probe_in_thread).result(timeout=self.timeout + 5.0)
            else:
                client.get_bank_config(bank_id=self.bank_id)
            return True
        except Exception as exc:
            status = getattr(exc, "status", None)
            if status in (401, 403):
                self.auth_error = f"HTTP {status} authentication failure"
                logger.warning(
                    "Hindsight authentication failed (HTTP %s) for bank=%s at %s (key=%s); falling back to local SQLite memory.",
                    status,
                    self.bank_id,
                    self.base_url,
                    mask_secret(self.api_key),
                )
            elif status == 404:
                self.auth_error = f"HTTP 404 bank '{self.bank_id}' not found"
                logger.warning(
                    "Hindsight bank %r not found (HTTP 404) at %s (key=%s); falling back to local SQLite memory.",
                    self.bank_id,
                    self.base_url,
                    mask_secret(self.api_key),
                )
            else:
                self.auth_error = f"{type(exc).__name__}" + (f" (HTTP {status})" if status else "")
                logger.warning(
                    "Hindsight connectivity verification failed at %s for bank=%s (%s, key=%s); falling back to local SQLite memory.",
                    self.base_url,
                    self.bank_id,
                    self.auth_error,
                    mask_secret(self.api_key),
                )
            return False

    def _init_remote_client(self) -> None:
        if not self.base_url:
            self.auth_error = "HINDSIGHT_BASE_URL is empty"
            logger.warning(
                "HINDSIGHT_ENABLED=true but HINDSIGHT_BASE_URL is empty; falling back to local SQLite memory."
            )
            self._client = None
            self.mode = "local_fallback"
            return
        try:
            from hindsight_client import Hindsight  # type: ignore
        except ImportError:
            self.auth_error = "hindsight-client not installed"
            logger.warning(
                "HINDSIGHT_ENABLED=true but optional package 'hindsight-client' is not installed; falling back to local SQLite memory."
            )
            self._client = None
            self.mode = "local_fallback"
            return
        except Exception as exc:
            self.auth_error = type(exc).__name__
            logger.warning(
                "Failed to import 'hindsight-client' (%s); falling back to local SQLite memory.",
                type(exc).__name__,
            )
            self._client = None
            self.mode = "local_fallback"
            return

        client = None
        try:
            kwargs: dict[str, Any] = {
                "base_url": self.base_url,
                "timeout": self.timeout,
                "max_attempts": 1,
            }
            if self.api_key:
                kwargs["api_key"] = self.api_key
            client = Hindsight(**kwargs)
        except Exception as exc:
            self.auth_error = type(exc).__name__
            logger.warning(
                "Failed to initialize Hindsight client for %s (%s, key=%s); falling back to local SQLite memory.",
                self.base_url,
                type(exc).__name__,
                mask_secret(self.api_key),
            )
            self._client = None
            self.mode = "local_fallback"
            return

        if not self._verify_authenticated_connection(client):
            try:
                client.close()
            except Exception:
                pass
            self._client = None
            self.mode = "local_fallback"
            return

        self._client = client
        self.auth_error = None
        self.mode = "hindsight_live"
        logger.info(
            "Hindsight Cloud authenticated successfully (url=%s, bank_id=%s, key=%s).",
            self.base_url,
            self.bank_id,
            mask_secret(self.api_key),
        )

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
                self._call_sdk(
                    "retain",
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


    def recall(
        self,
        query: str,
        memory_types: Optional[list[str]] = None,
        team: Optional[str] = None,
        resource_name: Optional[str] = None,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        if self._client is not None:
            try:
                recall_kwargs: dict[str, Any] = {
                    "bank_id": self.bank_id,
                    "query": query,
                    "budget": "mid",
                }
                if memory_types:
                    mapped_types = sorted(
                        {_LOCAL_TO_HINDSIGHT_TYPE.get(mt, mt) for mt in memory_types}
                    )
                    recall_kwargs["types"] = mapped_types

                response = self._call_sdk("recall", **recall_kwargs)

                # Support SDK 1.3.3 RecallResponse objects as well as plain dicts.
                if isinstance(response, dict):
                    items = response.get("results") or []
                else:
                    items = getattr(response, "results", None) or []

                memories: list[dict[str, Any]] = []
                for item in items[:limit]:
                    if isinstance(item, dict):
                        content = item.get("text") or item.get("content") or ""
                        raw_type = item.get("type") or "fact"
                        memory_id = item.get("id") or f"hs-{uuid.uuid4().hex[:10]}"
                        tags = item.get("tags") or []
                        proof_count = item.get("proof_count") or 1
                        scores = item.get("scores")
                        score_val = scores.get("final") if isinstance(scores, dict) else None
                        metadata = item.get("metadata") or {}
                    else:
                        content = getattr(item, "text", "") or ""
                        raw_type = getattr(item, "type", None) or "fact"
                        memory_id = getattr(item, "id", None) or f"hs-{uuid.uuid4().hex[:10]}"
                        tags = getattr(item, "tags", None) or []
                        proof_count = getattr(item, "proof_count", None) or 1
                        scores = getattr(item, "scores", None)
                        score_val = getattr(scores, "final", None) if scores is not None else None
                        metadata = getattr(item, "metadata", None) or {}

                    if not content:
                        continue

                    norm_type = _HINDSIGHT_TO_LOCAL_TYPE.get(raw_type, raw_type)
                    relevance = round(float(score_val), 2) if isinstance(score_val, (int, float)) else 1.0
                    memories.append({
                        "id": memory_id,
                        "bank_id": self.bank_id,
                        "memory_type": norm_type,
                        "content": content,
                        "resource_name": metadata.get("resource_name") if isinstance(metadata, dict) else None,
                        "team": metadata.get("team") if isinstance(metadata, dict) else None,
                        "workload_type": metadata.get("workload_type") if isinstance(metadata, dict) else None,
                        "tags": list(tags),
                        "confidence": 0.85,
                        "evidence_count": int(proof_count),
                        "adapter_source": "hindsight",
                        "relevance_score": relevance,
                    })

                if memories:
                    return memories

                logger.debug(
                    "Hindsight recall returned 0 results for bank=%s; using local SQLite fallback.",
                    self.bank_id,
                )
            except Exception as exc:
                logger.warning(
                    "Hindsight recall failed (%s). Using SQLite fallback.",
                    type(exc).__name__,
                )

        # Fall back to local SQLite memory when remote is unavailable, fails, or returns empty.
        return super().recall(
            query=query,
            memory_types=memory_types,
            team=team,
            resource_name=resource_name,
            limit=limit,
        )

    def reflect(self, query: str) -> dict[str, Any]:
        if self._client is not None:
            try:
                remote = self._call_sdk("reflect", bank_id=self.bank_id, query=query, budget="mid")
                if isinstance(remote, dict):
                    remote_text = str(remote.get("text") or "").strip()
                else:
                    remote_text = str(getattr(remote, "text", "") or "").strip()
                if remote_text:
                    base = super().reflect(query)
                    base["adapter_mode"] = "hindsight_live"
                    base["synthesis"] = remote_text
                    return base
                logger.debug(
                    "Hindsight reflect returned empty text for bank=%s; using local SQLite synthesis.",
                    self.bank_id,
                )
            except Exception as exc:
                logger.warning(
                    "Hindsight reflect failed (%s); falling back to local SQLite reflection.",
                    type(exc).__name__,
                )
        return super().reflect(query)


def get_memory_adapter(db_path: Optional[str] = None) -> LocalMemoryAdapter:
    settings = get_settings()
    if settings.hindsight_enabled:
        key = (
            settings.hindsight_base_url.strip().rstrip("/"),
            settings.hindsight_api_key.strip(),
            settings.hindsight_bank_id,
            db_path,
        )
        now = time.monotonic()
        with _ADAPTER_CACHE_LOCK:
            cached = _ADAPTER_CACHE.get(key)
            if cached is not None:
                expires_at, adapter = cached
                if now < expires_at:
                    return adapter
                adapter.close()
                _ADAPTER_CACHE.pop(key, None)

        adapter = HindsightMemoryAdapter(
            base_url=settings.hindsight_base_url,
            api_key=settings.hindsight_api_key,
            bank_id=settings.hindsight_bank_id,
            db_path=db_path,
        )
        ttl = _CACHE_TTL_LIVE_SEC if adapter.mode == "hindsight_live" else _CACHE_TTL_FALLBACK_SEC
        with _ADAPTER_CACHE_LOCK:
            _ADAPTER_CACHE[key] = (time.monotonic() + ttl, adapter)
        return adapter
    return LocalMemoryAdapter(bank_id=settings.hindsight_bank_id, db_path=db_path)
