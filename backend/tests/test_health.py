"""Health endpoint tests."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


def test_health_local_mode(local_client: TestClient) -> None:
    response = local_client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "purvai"
    assert body["version"] == "0.1.0"
    assert body["mode"] == "local"
    assert body["ai_available"] is False
    assert body["database"] == {
        "status": "ok",
        "storage": "persistent",
        "schema_revision": "0003_emission_factor_seed",
    }
    assert body["cpcb"] == {
        "configured": False,
        "breaker_open": False,
        "last_success_at": None,
    }
    assert isinstance(body["time"], str) and body["time"].endswith("Z")
    assert ".db" not in response.text
    assert "SECRET" not in response.text.upper()


def test_health_cpcb_configured_and_breaker_status(tmp_path: Path) -> None:
    """Health exposes CPCB configured/breaker status without leaking the API key."""
    settings = Settings(
        purvai_mode="demo",
        database_path=str(tmp_path / "cpcb_health.db"),
        data_gov_in_api_key="super-secret-cpcb-key-value",  # type: ignore[arg-type]
    )
    app = create_app(settings)
    with TestClient(app) as client:
        res_initial = client.get("/api/v1/health")
        assert res_initial.status_code == 200
        assert res_initial.json()["cpcb"] == {
            "configured": True,
            "breaker_open": False,
            "last_success_at": None,
        }
        assert "super-secret-cpcb-key-value" not in res_initial.text

        breaker = app.state.cpcb_breaker
        breaker.record_failure()
        res_open = client.get("/api/v1/health")
        assert res_open.json()["cpcb"]["breaker_open"] is True

        breaker.record_success(datetime(2026, 11, 29, 10, 0, 0, tzinfo=UTC))
        res_recovered = client.get("/api/v1/health")
        assert res_recovered.json()["cpcb"] == {
            "configured": True,
            "breaker_open": False,
            "last_success_at": "2026-11-29T10:00:00Z",
        }


def test_health_demo_mode(demo_client: TestClient) -> None:
    response = demo_client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["mode"] == "demo"
    assert body["database"]["storage"] == "temporary"
    assert body["database"]["schema_revision"] == "0003_emission_factor_seed"


def test_health_degraded_when_db_check_fails(
    local_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.health.run_quick_check", lambda _engine: False)
    response = local_client.get("/api/v1/health")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"]["status"] == "error"
    assert ".db" not in response.text
