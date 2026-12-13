"""Safety rules of the OpenAPI sweep - a regression here could delete real
rows while the smoke runs against production."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import openapi_sweep  # noqa: E402

REAL = "11111111-1111-1111-1111-111111111111"
_ID = "[0-9a-f-]{36}"


def _path_param(name):
    return [{"name": name, "in": "path", "required": True, "schema": {"type": "string"}}]


def _body(schema):
    return {"requestBody": {"content": {"application/json": {"schema": schema}}}}


SPEC = {
    "paths": {
        "/api/v1/kolonnen": {"get": {}, "post": _body({"$ref": "#/components/schemas/KolonneIn"})},
        "/api/v1/kolonnen/{kolonne_id}": {"parameters": _path_param("kolonne_id"), "get": {}, "delete": {}},
        "/api/v1/antraege/{antrag_id}/approve": {
            "parameters": _path_param("antrag_id"),
            "patch": _body({"$ref": "#/components/schemas/ApproveIn"}),
        },
        "/api/v1/export/jobs/{job_id}/process": {"parameters": _path_param("job_id"), "post": {}},
        "/api/v1/audit/manual-check": {"post": {}},
        "/api/v1/auth/login": {"post": {}},
        "/api/v1/auth/logout": {"post": {}},
        "/api/v1/milog/status": {"get": {"parameters": [
            {"name": "von", "in": "query", "required": True, "schema": {"type": "string"}},
            {"name": "bis", "in": "query", "required": True, "schema": {"type": "string"}},
            {"name": "user_id", "in": "query", "required": False, "schema": {"type": "string"}},
        ]}},
        "/api/v1/arbeitszeitkalender/feiertage/{datum}": {
            "parameters": _path_param("datum"), "delete": {},
        },
        "/health": {"get": {}},
    },
    "components": {"schemas": {
        "KolonneIn": {"required": ["name"]},
        "ApproveIn": {"anyOf": [{"required": []}, {"type": "null"}]},
    }},
}


class _Recorder:
    """Answers like a server would (GET 200, anything else rejected unless
    a pattern says otherwise) and remembers every call."""

    def __init__(self, answers=None):
        self.calls = []
        self.answers = answers or {}

    def __call__(self, method, path, body=None, token=None):
        self.calls.append((method, path, body))
        route = path.split("?")[0]
        default = 200 if method == "GET" else 404
        status = next(
            (code for (wanted, pattern), code in self.answers.items()
             if wanted == method and re.fullmatch(pattern, route)),
            default,
        )
        return status, {}, {}


@pytest.fixture
def recorder():
    return _Recorder()


def test_writes_never_address_real_rows(recorder):
    real = {"kolonne_id": REAL, "antrag_id": REAL, "job_id": REAL}

    openapi_sweep.run(recorder, SPEC, "token", "2026-11-24", real)

    assert ("GET", f"/kolonnen/{REAL}") in [(method, path) for method, path, _ in recorder.calls]
    # every other call carries a generated id, so nothing real can be changed
    assert not [call for call in recorder.calls if call[0] != "GET" and REAL in call[1]]
    kolonne_deletes = [path for method, path, _ in recorder.calls
                       if method == "DELETE" and path.startswith("/kolonnen/")]
    assert len(kolonne_deletes) == 1 and re.fullmatch(r"/kolonnen/" + _ID, kolonne_deletes[0])


def test_empty_bodies_and_deliberate_skips(recorder):
    result = openapi_sweep.run(recorder, SPEC, "token", "2026-11-24")

    assert {} in [body for method, _, body in recorder.calls if method == "POST"]
    assert sorted(result["skipped"]) == [
        "PATCH /antraege/{antrag_id}/approve (optional body)",
        "POST /auth/login",
        "POST /auth/logout",
    ]


def test_query_and_path_values(recorder):
    openapi_sweep.run(recorder, SPEC, "token", "2026-11-24")

    paths = [path for _, path, _ in recorder.calls]
    assert "/milog/status?von=2026-11-24&bis=2026-11-24" in paths
    assert "/arbeitszeitkalender/feiertage/1900-01-01" in paths


def test_findings_by_status():
    answers = {
        ("GET", "/kolonnen"): 500,
        ("POST", "/kolonnen"): 422,
        ("DELETE", f"/kolonnen/{_ID}"): 500,
        ("POST", f"/export/jobs/{_ID}/process"): 204,
        ("GET", "/milog/status"): 429,
        ("GET", f"/kolonnen/{_ID}"): 501,
    }

    result = openapi_sweep.run(_Recorder(answers), SPEC, "token", "2026-11-24")

    assert [item.split(" ->")[0] for item in result["crashed"]] == [
        "GET /kolonnen", "DELETE /kolonnen/{kolonne_id}",
    ]
    assert result["accepted"] == ["POST /export/jobs/{job_id}/process -> 204"]
    assert result["limited"] == ["GET /milog/status"]
    assert result["not_implemented"] == ["GET /kolonnen/{kolonne_id}"]
    assert len(result["statuses"]) == 9


def test_root_routes(recorder):
    root = _Recorder()

    result = openapi_sweep.run(recorder, SPEC, "token", "2026-11-24", call_root=root)

    assert root.calls == [("GET", "/health", None)]
    assert "GET /health" not in [f"{method} {path}" for method, path, _ in recorder.calls]
    assert result["statuses"]["GET /health"] == 200
