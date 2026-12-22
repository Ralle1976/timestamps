"""Integration tests for /api/v1/help/scenarios against PostgreSQL (#299)."""
from __future__ import annotations

import uuid


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_create_help_scenario_without_steps_returns_201(client, admin_token):
    slug = f"ohne-schritte-{uuid.uuid4().hex[:8]}"
    res = client.post(
        "/api/v1/help/scenarios",
        headers=_auth(admin_token),
        json={"slug": slug, "title": "QS Szenario ohne Schritte", "category": "qs-audit"},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["slug"] == slug
    assert body["step_count"] == 0
    assert body["steps"] == []

    listed = client.get("/api/v1/help/scenarios", headers=_auth(admin_token))
    assert listed.status_code == 200, listed.text
    assert any(item["slug"] == slug and item["step_count"] == 0 for item in listed.json())


def test_create_help_scenario_with_empty_steps_list_returns_201(client, admin_token):
    slug = f"leere-schritte-{uuid.uuid4().hex[:8]}"
    res = client.post(
        "/api/v1/help/scenarios",
        headers=_auth(admin_token),
        json={
            "slug": slug,
            "title": "QS Szenario leere Liste",
            "category": "qs-audit",
            "steps": [],
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["slug"] == slug
    assert body["step_count"] == 0
    assert body["steps"] == []


def test_create_and_replace_steps_with_empty_list(client, admin_token):
    slug = f"mit-schritt-{uuid.uuid4().hex[:8]}"
    res = client.post(
        "/api/v1/help/scenarios",
        headers=_auth(admin_token),
        json={
            "slug": slug,
            "title": "QS Szenario mit Schritt",
            "category": "qs-audit",
            "steps": [
                {
                    "step_order": 1,
                    "title": "Schritt",
                    "body": "Text",
                    "route": "/cockpit",
                }
            ],
        },
    )
    assert res.status_code == 201, res.text
    created = res.json()
    assert created["step_count"] == 1
    assert len(created["steps"]) == 1

    cleared = client.put(
        f"/api/v1/help/scenarios/{created['id']}/steps",
        headers=_auth(admin_token),
        json={"steps": []},
    )
    assert cleared.status_code == 200, cleared.text
    body = cleared.json()
    assert body["step_count"] == 0
    assert body["steps"] == []
