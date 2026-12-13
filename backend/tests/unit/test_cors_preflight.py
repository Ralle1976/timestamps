"""
CORS-Preflight-Regression (TimeStamps v2 MS 1 Live-Verifikation).

Der OPTIONS-Preflight des Browsers geht ohne Authorization-Header raus und
blieb vorher an tenant_context_middleware haengen (401 ohne CORS-Header).
Folge: jeder authentifizierte Cross-Origin-Call aus dem Dev-Frontend
(localhost:5173 -> localhost:8000) scheiterte, bevor er die Route erreichte.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.unit
@pytest.mark.integration
class TestCorsPreflightPassthrough:
    """OPTIONS muss die Auth-Middleware unbehindert passieren."""

    def test_preflight_get_history_passes(self):
        client = TestClient(app)
        response = client.options(
            "/api/v1/zeiterfassung/history",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert response.status_code == 200
        assert (
            response.headers.get("access-control-allow-origin")
            == "http://localhost:5173"
        )
