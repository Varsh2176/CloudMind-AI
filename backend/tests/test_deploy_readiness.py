"""Deployment-readiness tests covering safe defaults, fallbacks, CORS, seeding, and simulation determinism."""
import json
import os
import tempfile
from pathlib import Path

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.config import DEFAULT_CORS_ORIGINS, Settings, get_settings, mask_secret
from app.database import get_conn, init_db
from app.memory_adapter import HindsightMemoryAdapter, get_memory_adapter, reset_memory_adapter_cache
from app.seed import seed_database
from app.simulation import (
    _compute_simulation_payload,
    load_precomputed_simulation,
    write_precomputed_simulation,
)


def _clear_cloudmind_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in list(os.environ):
        if key.startswith(("APP_", "LOG_", "SIMULATION_", "DATABASE_", "CORS_", "LLM_", "HINDSIGHT_")):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    reset_memory_adapter_cache()
    get_settings.cache_clear()


def test_zero_env_defaults_to_demo_and_local(monkeypatch: pytest.MonkeyPatch):
    _clear_cloudmind_env(monkeypatch)
    fd, tmp_db = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    monkeypatch.setenv("DATABASE_PATH", tmp_db)
    get_settings.cache_clear()

    from app.main import app

    try:
        with TestClient(app) as client:
            resp = client.get("/api/health")
            assert resp.status_code == 200
            body = resp.json()
            assert body["status"] == "ok"
            assert body["llm_mode"] == "demo"
            assert body["memory_mode"] == "local"
            assert body["simulated_data"] is True
    finally:
        get_settings.cache_clear()
        Path(tmp_db).unlink(missing_ok=True)


def test_hindsight_unreachable_falls_back_to_local(monkeypatch: pytest.MonkeyPatch, caplog):
    _clear_cloudmind_env(monkeypatch)
    monkeypatch.setenv("HINDSIGHT_ENABLED", "true")
    monkeypatch.setenv("HINDSIGHT_BASE_URL", "http://127.0.0.1:19999")
    get_settings.cache_clear()

    with caplog.at_level("WARNING"):
        adapter = get_memory_adapter()
    assert adapter.mode == "local_fallback"
    assert any("hindsight" in rec.message.lower() for rec in caplog.records)
    get_settings.cache_clear()


def test_llm_grok_without_key_falls_back_to_demo(monkeypatch: pytest.MonkeyPatch):
    _clear_cloudmind_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "grok")
    monkeypatch.setenv("LLM_API_KEY", "")
    get_settings.cache_clear()

    settings = get_settings()
    assert settings.effective_llm_mode == "demo"
    assert settings.llm_fallback_reason is not None
    assert "demo" in settings.llm_fallback_reason
    get_settings.cache_clear()


def test_invalid_env_values_fall_back_safely(monkeypatch: pytest.MonkeyPatch, caplog):
    _clear_cloudmind_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "banana")
    monkeypatch.setenv("HINDSIGHT_ENABLED", "banana")
    monkeypatch.setenv("LOG_LEVEL", "LOUD")
    monkeypatch.setenv("SIMULATION_SEED", "not-a-number")
    get_settings.cache_clear()

    with caplog.at_level("WARNING"):
        settings = get_settings()

    assert settings.llm_provider == "demo"
    assert settings.effective_llm_mode == "demo"
    assert settings.hindsight_enabled is False
    assert settings.log_level == "INFO"
    assert settings.simulation_seed == 42
    assert len(caplog.records) >= 4
    get_settings.cache_clear()


def test_cors_config_no_wildcard_and_trimmed(monkeypatch: pytest.MonkeyPatch, caplog):
    _clear_cloudmind_env(monkeypatch)
    monkeypatch.setenv("CORS_ORIGINS", "")
    get_settings.cache_clear()
    assert get_settings().cors_origin_list == DEFAULT_CORS_ORIGINS

    monkeypatch.setenv("CORS_ORIGINS", " *, https://cloudmind.vercel.app/ , http://localhost:5173/ , * ")
    get_settings.cache_clear()
    with caplog.at_level("WARNING"):
        origins = get_settings().cors_origin_list
    assert "*" not in origins
    assert origins == ["https://cloudmind.vercel.app", "http://localhost:5173"]
    assert any("wildcard" in rec.message.lower() for rec in caplog.records)
    get_settings.cache_clear()


def test_startup_reseeds_missing_db_and_matches_bank_id(monkeypatch: pytest.MonkeyPatch):
    _clear_cloudmind_env(monkeypatch)
    fd, tmp_db = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    Path(tmp_db).unlink()  # ensure DB file does not exist
    monkeypatch.setenv("DATABASE_PATH", tmp_db)
    monkeypatch.setenv("HINDSIGHT_BANK_ID", "custom-ci-bank")
    get_settings.cache_clear()

    from app.main import app

    try:
        with TestClient(app) as client:
            assert Path(tmp_db).exists()
            health = client.get("/api/health").json()
            assert health["hindsight_bank_id"] == "custom-ci-bank"
            mems = client.get("/api/memory").json()
            assert mems["count"] > 0
            assert mems["bank_id"] == "custom-ci-bank"
    finally:
        get_settings.cache_clear()
        Path(tmp_db).unlink(missing_ok=True)


def test_simulation_determinism_and_precomputed_json_no_db_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _clear_cloudmind_env(monkeypatch)
    db_file = tmp_path / "sim_test.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    get_settings.cache_clear()

    p1 = _compute_simulation_payload(seed=42, run_id="fixed", created_at="2026-12-18T00:00:00+00:00")
    p2 = _compute_simulation_payload(seed=42, run_id="fixed", created_at="2026-12-18T00:00:00+00:00")
    assert p1 == p2

    out_json = tmp_path / "simulation_default.json"
    write_precomputed_simulation(output_path=out_json, seed=42)
    loaded = load_precomputed_simulation(input_path=out_json, regenerate_if_missing=False)
    assert loaded is not None
    assert loaded["simulated"] is True
    assert loaded["metadata"]["seed"] == 42
    assert loaded["comparison"]["memory_on"]["repeated_rejections"] < loaded["comparison"]["memory_off"]["repeated_rejections"]

    # Corrupt file self-heals
    out_json.write_text("{broken", encoding="utf-8")
    repaired = load_precomputed_simulation(input_path=out_json, regenerate_if_missing=True)
    assert repaired is not None
    assert repaired["simulated"] is True

    # GET /api/simulation/latest does not insert rows into simulation_runs
    from app.main import app

    with TestClient(app) as client:
        resp = client.get("/api/simulation/latest")
        assert resp.status_code == 200
        assert resp.json()["simulated"] is True
        with get_conn(str(db_file)) as conn:
            row_count = conn.execute("SELECT COUNT(*) AS c FROM simulation_runs").fetchone()["c"]
        assert row_count == 0
    get_settings.cache_clear()


def test_mask_secret_never_exposes_full_key():
    assert mask_secret("") == "(unset)"
    assert mask_secret("short") == "***"
    masked = mask_secret("example-placeholder-value-1234")
    assert masked == "***1234"
    assert "placeholder" not in masked


def test_hindsight_auth_failure_falls_back_and_closes_client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    reset_memory_adapter_cache()

    class _UnauthorizedError(Exception):
        status = 401

    fake_client = MagicMock()
    fake_client.get_bank_config.side_effect = _UnauthorizedError("Unauthorized")

    with patch("hindsight_client.Hindsight", return_value=fake_client):
        adapter = HindsightMemoryAdapter(
            base_url="https://api.hindsight.ai",
            api_key="hsk_invalid_test",
            bank_id="cloudmind-finops-prod",
            db_path=str(tmp_path / "auth_fail.db"),
        )

    assert adapter.mode == "local_fallback"
    assert adapter.auth_error == "HTTP 401 authentication failure"
    assert adapter._client is None
    fake_client.get_bank_config.assert_called_once_with(bank_id="cloudmind-finops-prod")
    fake_client.close.assert_called_once()


def test_hindsight_live_retain_recall_reflect_and_fallbacks(tmp_path: Path):
    reset_memory_adapter_cache()
    db_file = str(tmp_path / "hs_live.db")
    init_db(db_file)
    seed_database(db_file, force=True)

    fake_client = MagicMock()
    fake_client.get_bank_config.return_value = {"bank_id": "cloudmind-finops-prod", "config": {}}
    fake_client.retain.return_value = SimpleNamespace(success=True)
    fake_client.recall.return_value = SimpleNamespace(
        results=[
            SimpleNamespace(
                id="hs-mem-1",
                text="payments-db handles month-end settlement spikes",
                type="world",
                tags=["payments", "settlement"],
                proof_count=2,
                scores=SimpleNamespace(final=0.92),
                metadata={"resource_name": "payments-db", "team": "Payments"},
            ),
            SimpleNamespace(
                id="hs-mem-2",
                text="Payments DBs should not be downsized without check",
                type="observation",
                tags=["payments", "belief"],
                proof_count=3,
                scores=SimpleNamespace(final=0.88),
                metadata={"team": "Payments"},
            ),
        ]
    )
    fake_client.reflect.return_value = SimpleNamespace(text="Avoid downsizing payments-db due to settlement spikes.")

    with patch("hindsight_client.Hindsight", return_value=fake_client):
        adapter = HindsightMemoryAdapter(
            base_url="https://api.hindsight.ai/",
            api_key="hsk_valid_mock_key",
            bank_id="cloudmind-finops-prod",
            db_path=db_file,
        )

    assert adapter.mode == "hindsight_live"
    assert adapter.auth_error is None
    assert adapter.base_url == "https://api.hindsight.ai"

    # retain stores both locally and remotely
    retained = adapter.retain(
        memory_type="experience",
        content="Rejected downsizing payments-db",
        resource_name="payments-db",
        team="Payments",
        tags=["payments"],
    )
    assert retained["adapter_source"] == "hindsight"
    fake_client.retain.assert_called_once()

    # recall maps SDK RecallResult objects into CloudMind format
    recalled = adapter.recall(query="payments settlement", memory_types=["fact", "belief"], limit=5)
    assert len(recalled) == 2
    assert recalled[0]["id"] == "hs-mem-1"
    assert recalled[0]["memory_type"] == "fact"  # world -> fact
    assert recalled[0]["content"] == "payments-db handles month-end settlement spikes"
    assert recalled[0]["adapter_source"] == "hindsight"
    assert recalled[0]["relevance_score"] == 0.92
    assert recalled[0]["evidence_count"] == 2
    assert recalled[1]["memory_type"] == "belief"  # observation -> belief
    call_kwargs = fake_client.recall.call_args.kwargs
    assert call_kwargs["types"] == ["observation", "world"]

    # recall handles empty remote results by falling back to SQLite safely
    fake_client.recall.return_value = SimpleNamespace(results=[])
    fallback_empty = adapter.recall(query="payments settlement", limit=5)
    assert len(fallback_empty) >= 1
    assert fallback_empty[0]["adapter_source"] == "local"

    # recall handles remote exceptions by falling back to SQLite safely
    fake_client.recall.side_effect = RuntimeError("timeout")
    fallback_err = adapter.recall(query="payments settlement", limit=5)
    assert len(fallback_err) >= 1
    assert fallback_err[0]["adapter_source"] == "local"

    # reflect returns remote synthesis
    reflected = adapter.reflect(query="Should I downsize payments-db?")
    assert reflected["adapter_mode"] == "hindsight_live"
    assert "settlement spikes" in reflected["synthesis"]

    # reflect falls back on empty text
    fake_client.reflect.return_value = SimpleNamespace(text="   ")
    reflected_empty = adapter.reflect(query="payments settlement")
    assert reflected_empty["adapter_mode"] == "hindsight_live"
    assert reflected_empty["synthesis"]

    # reflect falls back on exception
    fake_client.reflect.side_effect = RuntimeError("network error")
    reflected_err = adapter.reflect(query="payments settlement")
    assert reflected_err["synthesis"]

    adapter.close()
    fake_client.close.assert_called_once()


def test_groq_provider_supported_and_requires_key(monkeypatch: pytest.MonkeyPatch):
    _clear_cloudmind_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("LLM_API_KEY", "")
    get_settings.cache_clear()
    s = get_settings()
    assert s.llm_provider == "groq"
    assert s.effective_llm_mode == "demo"
    assert s.llm_fallback_reason is not None

    monkeypatch.setenv("LLM_API_KEY", "test-key-placeholder")
    get_settings.cache_clear()
    assert get_settings().effective_llm_mode == "groq"
    get_settings.cache_clear()
