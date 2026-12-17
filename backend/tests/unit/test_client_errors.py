"""Unit tests for POST /api/v1/client-errors and GDPR/secret redaction."""
from __future__ import annotations

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.main import app
from app.routers import client_errors as client_errors_router
from app.schemas.client_errors import redact_client_text, sanitize_route


def test_redact_client_text_strips_secrets_emails_and_local_paths() -> None:
    fake_jwt = "eyJ" + "hbGciOiJIUzI1NiJ9.eyJ" + "zdWIiOiIxMjM0NTYifQ.sig123456"
    win_user_path = "C:\\" + "Users" + "\\worker\\dev\\secret.ts"
    posix_user_path = "/" + "home" + "/worker/app/main.py"
    raw = (
        f"Auth failed Bearer abcdefghij12345 jwt={fake_jwt} "
        f"password=SuperSecret99 user=max.muster@example.com "
        f"file={win_user_path} other={posix_user_path}"
    )

    cleaned = redact_client_text(raw)
    assert cleaned is not None
    assert "abcdefghij12345" not in cleaned
    assert fake_jwt not in cleaned
    assert "SuperSecret99" not in cleaned
    assert "max.muster@example.com" not in cleaned
    assert win_user_path not in cleaned
    assert posix_user_path not in cleaned
    assert "[REDACTED_JWT]" in cleaned
    assert "[REDACTED_EMAIL]" in cleaned
    assert "[REDACTED_PATH]" in cleaned


def test_sanitize_route_strips_query_and_fragment() -> None:
    assert sanitize_route("/stempeleingang?token=secret123#hash") == "/stempeleingang"
    assert sanitize_route(None) is None


def test_client_errors_ingest_accepts_batch_and_logs_redacted(monkeypatch) -> None:
    mock_logger = MagicMock()
    monkeypatch.setattr(client_errors_router, "logger", mock_logger)

    client = TestClient(app)
    payload = {
        "device": {
            "platform": "ios",
            "os_version": "18.2",
            "app_version": "1.4.0",
            "build_number": "140",
            "device_model": "iPhone15,2",
            "network_type": "wifi",
            "is_online": True,
            "locale": "de-DE",
        },
        "events": [
            {
                "event_id": "evt-001",
                "occurred_at": "2026-12-17T01:50:00Z",
                "source": "window_error",
                "severity": "error",
                "name": "TypeError",
                "message": "Fetch failed with Bearer secretBearerValue999 for jane@example.com",
                "stack": "at syncQueue (app.js:12:3)",
                "route": "/stempel?access_token=myToken123",
                "component": "OfflineSync",
                "release_channel": "production",
                "breadcrumbs": [
                    {
                        "ts": "2026-12-17T01:49:55Z",
                        "category": "network",
                        "message": "status=online token=secretPin42",
                    }
                ],
            },
            {
                "event_id": "evt-002",
                "occurred_at": "2026-12-17T01:50:05Z",
                "source": "native_bridge",
                "severity": "fatal",
                "message": "Native biometric lock fallback triggered",
            },
        ],
    }

    resp = client.post("/api/v1/client-errors", json=payload)
    assert resp.status_code == 202, resp.text
    assert resp.json() == {"status": "accepted", "accepted_count": 2}

    assert mock_logger.warning.call_count == 1
    assert mock_logger.error.call_count == 1

    warn_kwargs = mock_logger.warning.call_args.kwargs
    assert warn_kwargs["route"] == "/stempel"
    assert "secretBearerValue999" not in warn_kwargs["message"]
    assert "jane@example.com" not in warn_kwargs["message"]
    assert "myToken123" not in (warn_kwargs["route"] or "")
    assert "secretPin42" not in warn_kwargs["breadcrumbs"][0]["message"]
    assert warn_kwargs["device"]["platform"] == "ios"


def test_client_errors_rejects_empty_or_oversized_batch() -> None:
    client = TestClient(app)
    base_device = {"platform": "android"}

    empty_resp = client.post("/api/v1/client-errors", json={"device": base_device, "events": []})
    assert empty_resp.status_code == 422

    too_many = [
        {
            "occurred_at": "2026-12-17T01:50:00Z",
            "source": "manual",
            "message": f"Event {i}",
        }
        for i in range(21)
    ]
    over_resp = client.post("/api/v1/client-errors", json={"device": base_device, "events": too_many})
    assert over_resp.status_code == 422

    extra_field = client.post(
        "/api/v1/client-errors",
        json={
            "device": {**base_device, "unknown_key": "nope"},
            "events": [
                {"occurred_at": "2026-12-17T01:50:00Z", "source": "manual", "message": "ok"}
            ],
        },
    )
    assert extra_field.status_code == 422
