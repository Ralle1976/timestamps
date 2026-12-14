"""Tests fuer den eigenstaendigen TimeStamps API-Sandbox Container."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

SHOWCASE_DIR = Path(__file__).resolve().parents[1]
if str(SHOWCASE_DIR) not in sys.path:
    sys.path.insert(0, str(SHOWCASE_DIR))

from app import UPSTREAM_SANDBOX_COOKIE, create_app  # noqa: E402


def _make_mock_app():
    recorded_requests = []
    seen_orders = {}

    def handler(request: httpx.Request) -> httpx.Response:
        recorded_requests.append(
            {
                "method": request.method,
                "path": request.url.path,
                "cookie": request.headers.get("cookie", ""),
                "api_key": request.headers.get("x-api-key", ""),
                "auth": request.headers.get("authorization", ""),
            }
        )
        if request.method == "POST" and request.url.path == "/api/v1/auth/demo-sandbox":
            return httpx.Response(
                200,
                headers={
                    "Set-Cookie": f"{UPSTREAM_SANDBOX_COOKIE}=signed-sandbox-cookie; Path=/; HttpOnly"
                },
                json={
                    "sandbox_id": "11111111-1111-1111-1111-111111111111",
                    "sandbox_slug": "demo-sb-abc123",
                    "sandbox_ttl_sec": 3600,
                    "privacy_notice": "Auto-Delete nach 60 Min.",
                    "tokens": {"access_token": "jwt-admin-demo-token"},
                },
            )

        if request.method == "POST" and request.url.path == "/api/v1/integrations/api-keys":
            assert request.headers.get("authorization") == "Bearer jwt-admin-demo-token"
            return httpx.Response(
                201,
                json={
                    "id": "22222222-2222-2222-2222-222222222222",
                    "prefix": "zr_mock12345",
                    "scope": "read_write",
                    "api_key": "zr_mock1234567890_secret_sandbox_only",
                },
            )

        if request.method == "POST" and request.url.path == "/api/v1/integrations/orders/sync":
            assert request.headers.get("x-api-key") == "zr_mock1234567890_secret_sandbox_only"
            assert UPSTREAM_SANDBOX_COOKIE in request.headers.get("cookie", "")
            payload = json.loads(request.content.decode("utf-8"))
            ergebnisse = []
            counts = {"angelegt": 0, "aktualisiert": 0, "unveraendert": 0, "fehler": 0}
            for item in payload["auftraege"]:
                ext_id = item["extern_id"]
                if ext_id in seen_orders:
                    counts["unveraendert"] += 1
                    ergebnisse.append({"referenz": ext_id, "status": "unveraendert"})
                else:
                    seen_orders[ext_id] = item
                    counts["angelegt"] += 1
                    ergebnisse.append({"referenz": ext_id, "status": "angelegt"})
            return httpx.Response(
                200,
                json={
                    "extern_quelle": payload["extern_quelle"],
                    "anzahl": counts,
                    "ergebnisse": ergebnisse,
                },
            )

        if request.method == "GET" and request.url.path == "/api/v1/auftraege":
            assert request.headers.get("x-api-key") == "zr_mock1234567890_secret_sandbox_only"
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "33333333-3333-3333-3333-333333333333",
                        "nummer": v.get("nummer", ""),
                        "name": v["name"],
                        "kunde": v.get("kunde", ""),
                        "status": v.get("status", "aktiv"),
                        "extern_quelle": "api-showcase-erp",
                        "extern_id": k,
                    }
                    for k, v in seen_orders.items()
                ],
            )

        if request.method == "GET" and request.url.path == "/api/v1/integrations/zeitbuchungen/export":
            return httpx.Response(
                200,
                json={"count": 1, "zeitbuchungen": [{"dauer_minuten": 480}]},
            )

        if request.method == "DELETE" and request.url.path == "/api/v1/auth/demo-sandbox":
            assert UPSTREAM_SANDBOX_COOKIE in request.headers.get("cookie", "")
            return httpx.Response(
                200,
                json={
                    "deleted": True,
                    "sandbox_id": "11111111-1111-1111-1111-111111111111",
                    "message": "Demo-Sandbox sofort geloescht.",
                },
            )

        return httpx.Response(404, json={"detail": f"Unhandled {request.method} {request.url.path}"})

    transport = httpx.MockTransport(handler)
    app = create_app(
        api_base_url="http://demo-backend:8000/api/v1",
        http_client_factory=lambda: httpx.AsyncClient(transport=transport),
    )
    return app, recorded_requests


def test_api_showcase_lifecycle_push_idempotency_pull_pii_and_dsgvo_delete():
    app, recorded = _make_mock_app()
    client = TestClient(app)

    # 1. Start session -> creates sandbox + read_write API key
    r_start = client.post("/api/session/start")
    assert r_start.status_code == 200
    data_start = r_start.json()
    assert data_start["active"] is True
    assert data_start["scope"] == "read_write"
    assert "zr_mock1" in data_start["api_key_masked"]
    assert "zr_mock1234567890_secret_sandbox_only" not in r_start.text

    # 2. PII Guard blocks real-looking emails or IBAN before backend call
    r_pii = client.post(
        "/api/actions/push-orders",
        json={
            "extern_quelle": "api-showcase-erp",
            "auftraege": [
                {
                    "extern_id": "PII-1",
                    "name": "Testauftrag",
                    "kunde": "max.person@example.com",
                }
            ],
        },
    )
    assert r_pii.status_code == 422
    assert "PII-Schutz" in r_pii.text

    # 3. Push mock order -> angelegt; retry -> unveraendert (Idempotency proof)
    order_payload = {
        "extern_quelle": "api-showcase-erp",
        "auftraege": [
            {
                "extern_id": "MOCK-1",
                "nummer": "API-01",
                "name": "Bauhof Sued",
                "kunde": "Stadtbauhof",
                "status": "aktiv",
            }
        ],
    }
    r_push1 = client.post("/api/actions/push-orders", json=order_payload)
    assert r_push1.status_code == 200
    assert r_push1.json()["result"]["anzahl"]["angelegt"] == 1

    r_push2 = client.post("/api/actions/push-orders", json=order_payload)
    assert r_push2.status_code == 200
    assert r_push2.json()["result"]["anzahl"]["unveraendert"] == 1

    # 4. Pull orders in JSON and CSV + bookings
    r_pull_json = client.get("/api/actions/pull/auftraege?format=json")
    assert r_pull_json.status_code == 200
    assert r_pull_json.json()["data"][0]["extern_id"] == "MOCK-1"

    r_pull_csv = client.get("/api/actions/pull/auftraege?format=csv")
    assert r_pull_csv.status_code == 200
    assert "MOCK-1" in r_pull_csv.json()["data"]

    r_pull_zb = client.get("/api/actions/pull/zeitbuchungen?format=json")
    assert r_pull_zb.status_code == 200
    assert r_pull_zb.json()["data"]["count"] == 1

    # 5. DSGVO Immediate Delete -> clears sandbox + invalidates session
    r_del = client.delete("/api/session/delete")
    assert r_del.status_code == 200
    assert r_del.json()["deleted"] is True

    r_status_after = client.get("/api/session/status")
    assert r_status_after.status_code == 200
    assert r_status_after.json()["active"] is False

    r_pull_after = client.get("/api/actions/pull/auftraege")
    assert r_pull_after.status_code == 401
    assert any(r["method"] == "DELETE" and r["path"] == "/api/v1/auth/demo-sandbox" for r in recorded)
