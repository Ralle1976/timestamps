"""Workflow of the issue #236 integration test, run in its own process.

asyncpg takes a naive datetime as local time of the app process, and the
local zone of a running process cannot be changed on Windows. The test
therefore starts this module with ``TZ`` set, and the module writes two rows
over the real routes and reports what the API answered on the way in, on the
way out, and which zone the database session had.

Called as ``python -m tests.integration.zeitstempel_support <ausgabe.json>``.
"""
import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone

import asyncpg
import jwt
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from tests.integration.db_support import (
    ADMIN_ID,
    TENANT_ID,
    USER_ID,
    connect,
    database_url,
)

JAHR = 2031
KONTEN = "/api/v1/urlaubskonten"
VIER_AUGEN = "/api/v1/vier-augen"
ZWEITER_ADMIN = "12345678-1234-1234-1234-123456789014"  # decides; never the requester


def _kopf(sub: str) -> dict:
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": sub,
            "tenant_id": str(TENANT_ID),
            "aud": "authenticated",
            "role": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "iat": int(now.timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    return {"Authorization": f"Bearer {token}"}


def _zweiter_admin_anlegen() -> None:
    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO mitarbeiter
                    (id, tenant_id, auth_user_id, email, name, rolle, is_active)
                VALUES (%s, %s, %s, 'test.zweitadmin@testbetrieb.de', 'Zweite Person',
                        'admin', true)
                ON CONFLICT (id) DO UPDATE SET rolle = 'admin', is_active = true
                """,
                (ZWEITER_ADMIN, str(TENANT_ID), ZWEITER_ADMIN),
            )
    finally:
        conn.close()


async def _sitzungszone() -> str:
    """Zone of a session of the same role the app connects with."""
    conn = await asyncpg.connect(database_url().replace("+asyncpg", ""))
    try:
        return await conn.fetchval("SHOW TimeZone")
    finally:
        await conn.close()


def main() -> None:
    _zweiter_admin_anlegen()
    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        anlage = client.post(
            KONTEN,
            headers=_kopf(str(ADMIN_ID)),
            json={"user_id": str(USER_ID), "jahr": JAHR, "jahresanspruch_tage": 30},
        )
        assert anlage.status_code == 201, anlage.text
        konto = anlage.json()["konto"]

        liste = client.get(KONTEN, headers=_kopf(str(ADMIN_ID)), params={"jahr": JAHR})
        assert liste.status_code == 200, liste.text
        gelesen = next(z["konto"] for z in liste.json() if z["konto"]["id"] == konto["id"])

        anforderung = client.post(
            f"{VIER_AUGEN}/anfordern",
            headers=_kopf(str(ADMIN_ID)),
            json={
                "aktion": "sammel_storno",
                "ziel_referenz": {"hinweis": "Zeitstempel-Test #236"},
                "payload": {"zeiteintrag_ids": [], "storno_grund": "Test"},
                "grund": "Zeitstempel-Test",
            },
        )
        assert anforderung.status_code == 201, anforderung.text
        freigabe_id = anforderung.json()["id"]
        entscheidung = client.post(
            f"{VIER_AUGEN}/{freigabe_id}/entscheiden",
            headers=_kopf(ZWEITER_ADMIN),
            json={"entscheidung": "freigegeben"},
        )
        assert entscheidung.status_code == 200, entscheidung.text
    freigabe = entscheidung.json()

    befund = {
        "ortszeit_offset": datetime.now(timezone.utc).astimezone().utcoffset().total_seconds(),
        "sitzungszone": asyncio.run(_sitzungszone()),
        "konto_id": konto["id"],
        "freigabe_id": freigabe_id,
        "post_created_at": konto["created_at"],
        "get_created_at": gelesen["created_at"],
        "get_updated_at": gelesen["updated_at"],
        "angefordert_am": freigabe["angefordert_am"],
        "entschieden_am": freigabe["entschieden_am"],
    }
    with open(sys.argv[1], "w", encoding="utf-8") as datei:
        json.dump(befund, datei)


if __name__ == "__main__":
    main()
