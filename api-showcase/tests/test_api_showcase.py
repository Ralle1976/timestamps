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


def test_api_showcase_serves_guided_ux_and_suedwerk_presets():
    app, _ = _make_mock_app()
    client = TestClient(app)

    r_html = client.get("/")
    assert r_html.status_code == 200
    assert "btn-run-guided-tour" in r_html.text
    assert "btn-push-batch" in r_html.text
    assert "SW-MOCK-2026-01" in r_html.text
    assert "trace-summary" in r_html.text
    assert "/landing?demo=admin&next=/planer" in r_html.text

    r_start = client.post("/api/session/start")
    assert r_start.status_code == 200
    assert r_start.json().get("reused") is not True
    r_reuse = client.post("/api/session/start", json={"force_new": False})
    assert r_reuse.status_code == 200
    assert r_reuse.json()["reused"] is True
    r_force = client.post("/api/session/start", json={"force_new": True})
    assert r_force.status_code == 200
    assert r_force.json().get("reused") is not True

    r_pull_365 = client.get("/api/actions/pull/zeitbuchungen?days=365")
    assert r_pull_365.status_code == 200
    assert r_pull_365.json()["data"]["count"] == 1


def test_api_showcase_serves_all_static_theme_and_script_assets():
    app, _ = _make_mock_app()
    client = TestClient(app)

    expected_assets = {
        "/theme.css": "text/css",
        "/controls.css": "text/css",
        "/styles.css": "text/css",
        "/theme.js": "javascript",
        "/app.js": "javascript",
    }
    html = client.get("/")
    assert html.status_code == 200
    for path, expected_ct in expected_assets.items():
        assert f"./{path.lstrip('/')}" in html.text
        resp = client.get(path)
        assert resp.status_code == 200, f"{path} returned {resp.status_code}"
        assert expected_ct in resp.headers.get("content-type", "")
        assert len(resp.text.strip()) > 0


def test_api_showcase_730d_pull_limit_and_csv_conversions():
    import app as showcase_mod
    import httpx
    import json

    recorded = []

    async def _handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        q = dict(request.url.params)
        recorded.append({"method": request.method, "path": path, "params": q})
        if path.endswith("/auth/demo-sandbox") and request.method == "POST":
            return httpx.Response(
                200,
                json={
                    "sandbox_id": "22222222-2222-2222-2222-222222222222",
                    "sandbox_slug": "sandbox-suedwerk730",
                    "sandbox_name": "SüdWerk Technik & Bau AG (Sandbox)",
                    "sandbox_ttl_sec": 3600,
                    "privacy_notice": "Sandbox-Test",
                    "tokens": {"access_token": "tok-admin-730"},
                },
                headers={"Set-Cookie": "timestamps_demo_sandbox=sb.1.sig; Path=/"},
            )
        if path.endswith("/integrations/api-keys") and request.method == "POST":
            return httpx.Response(
                201,
                json={"id": "k1", "prefix": "zr_730_key", "scope": "read_write", "api_key": "zr_730_key_secret_abcdef"},
            )
        if path.endswith("/integrations/zeitbuchungen/export"):
            return httpx.Response(
                200,
                json={
                    "api_version": "v1",
                    "anzahl": {"zeitbuchungen": 1, "zeiteintraege": 2},
                    "zeitbuchungen": [{"id": "zb-1"}],
                    "zeiteintraege": [{"id": "ze-1"}, {"id": "ze-2"}],
                },
            )
        if path.endswith("/integrations/abwesenheiten/export"):
            return httpx.Response(
                200,
                json={
                    "api_version": "v1",
                    "anzahl": 1,
                    "abwesenheiten": [
                        {
                            "id": "ab-1",
                            "mitarbeiter_id": "m-1",
                            "personalnummer": "MHB2000",
                            "mitarbeiter_name": "Max Bau",
                            "abteilung": "Montage & Hallenbau",
                            "typ": "krank_ohne_lfz",
                            "status": "angezeigt",
                            "von_datum": "2025-04-12",
                            "bis_datum": "2025-09-30",
                            "dauer_stunden": "960.00",
                        }
                    ],
                },
            )
        if path.endswith("/integrations/mitarbeiter/export"):
            return httpx.Response(
                200,
                json={
                    "api_version": "v1",
                    "anzahl": 1,
                    "mitarbeiter": [
                        {
                            "id": "m-1",
                            "personalnummer": "MHB2000",
                            "name": "Max Bau",
                            "email": "max.bau@suedwerk.demo.timestamps.local",
                            "rolle": "kolonnenführer",
                            "abteilung": "Montage & Hallenbau",
                            "employment_type": "FULL_TIME",
                            "is_active": True,
                        }
                    ],
                },
            )
        return httpx.Response(404, json={"detail": f"unmocked {path}"})

    app = showcase_mod.create_app(
        api_base_url="https://mock.upstream/api/v1",
        http_client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(_handler)),
    )
    client = TestClient(app)

    html = client.get("/")
    assert html.status_code == 200
    assert 'data-days="730"' in html.text

    r_start = client.post("/api/session/start")
    assert r_start.status_code == 200
    assert r_start.json()["sandbox_name"] == "SüdWerk Technik & Bau AG (Sandbox)"

    r_730 = client.get("/api/actions/pull/zeitbuchungen?days=730&limit=500")
    assert r_730.status_code == 200
    assert r_730.json()["data"]["anzahl"]["zeitbuchungen"] == 1
    zb_call = next(r for r in recorded if r["path"].endswith("/integrations/zeitbuchungen/export"))
    assert zb_call["params"]["limit"] == "500"
    from datetime import date as _d
    span = (_d.fromisoformat(zb_call["params"]["bis_datum"]) - _d.fromisoformat(zb_call["params"]["von_datum"])).days
    assert span == 730

    r_too_many = client.get("/api/actions/pull/zeitbuchungen?days=900")
    assert r_too_many.status_code == 422

    r_abw_csv = client.get("/api/actions/pull/abwesenheiten?days=730&format=csv")
    assert r_abw_csv.status_code == 200
    assert "krank_ohne_lfz" in r_abw_csv.json()["data"]
    assert "MHB2000" in r_abw_csv.json()["data"]

    r_ma_csv = client.get("/api/actions/pull/mitarbeiter?format=csv")
    assert r_ma_csv.status_code == 200
    assert "kolonnenführer" in r_ma_csv.json()["data"]
    assert "MHB2000" in r_ma_csv.json()["data"]

