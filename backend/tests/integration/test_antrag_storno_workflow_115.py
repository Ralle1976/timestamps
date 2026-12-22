"""Guided E2E workflow test against real Postgres for Issue #115:
Approved leave cancellation/revocation updates account balance, matrix, calendar,
collision check, overlap check, and GoBD audit/change history.
"""
from datetime import date, datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import settings
from app.core.limiter import limiter
from tests.integration.db_support import ADMIN_ID, OTHER_USER_ID, TENANT_ID, USER_ID, connect

pytestmark = pytest.mark.integration

_HEUTE = date.today()
_MONTAG = _HEUTE - timedelta(days=_HEUTE.weekday() + 7)
JAHR = _MONTAG.year
VON = _MONTAG
BIS = _MONTAG + timedelta(days=4)   # Monday..Friday (5 working days)


@pytest.fixture(autouse=True)
def _reset_limiter():
    limiter.reset()


def _token_headers(user_id, tenant_id=TENANT_ID):
    now = datetime.now(timezone.utc)
    tok = jwt.encode(
        {
            "sub": str(user_id),
            "tenant_id": str(tenant_id),
            "aud": "authenticated",
            "role": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "iat": int(now.timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    return {"Authorization": f"Bearer {tok}"}


def _sql(query, params=()):
    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall()
    finally:
        conn.close()


class TestApprovedLeaveCancellationWorkflow115:
    def test_full_cancellation_clears_balance_matrix_calendar_collisions_and_logs_gobd(
        self, client, auth_headers, auth_headers_admin
    ):
        # 1. Open vacation account for USER_ID (30 days) and put OTHER_USER_ID in same Kolonne
        konto_res = client.post(
            "/api/v1/urlaubskonten",
            headers=auth_headers_admin,
            json={"user_id": str(USER_ID), "jahr": JAHR, "jahresanspruch_tage": 30},
        )
        assert konto_res.status_code == 201, konto_res.text

        # Link colleague as deputy so collision check covers USER_ID without needing Kolonne setup
        other_konto = client.post(
            "/api/v1/urlaubskonten",
            headers=auth_headers_admin,
            json={
                "user_id": str(OTHER_USER_ID),
                "jahr": JAHR,
                "jahresanspruch_tage": 30,
                "vertreter_id": str(USER_ID),
            },
        )
        assert other_konto.status_code == 201, other_konto.text
        other_headers = _token_headers(OTHER_USER_ID)

        # 2. Employee creates leave request & Admin approves it
        create_res = client.post(
            "/api/v1/antraege",
            headers=auth_headers,
            json={
                "typ": "urlaub",
                "von_datum": VON.isoformat(),
                "bis_datum": BIS.isoformat(),
                "grund": "Sommerurlaub 2032",
            },
        )
        assert create_res.status_code == 201, create_res.text
        antrag_id = create_res.json()["id"]

        approve_res = client.patch(
            f"/api/v1/antraege/{antrag_id}/approve",
            headers=auth_headers_admin,
            json={"status": "genehmigt"},
        )
        assert approve_res.status_code == 200, approve_res.text

        # 3. Verify downstream impact while approved: balance = 25, matrix/calendar/collisions show it, overlap blocked
        me_before = client.get("/api/v1/urlaubskonten/me", headers=auth_headers, params={"jahr": JAHR})
        assert me_before.status_code == 200
        assert me_before.json()["stand"]["verbraucht_tage"] == 5.0
        assert me_before.json()["stand"]["verbleibend_tage"] == 25.0

        matrix_before = client.get(
            "/api/v1/urlaubskonten/matrix",
            headers=auth_headers_admin,
            params={"von": VON.isoformat(), "bis": BIS.isoformat()},
        )
        assert matrix_before.status_code == 200
        zeile_before = next(z for z in matrix_before.json()["zeilen"] if z["user_id"] == str(USER_ID))
        assert len(zeile_before["eintraege"]) == 1

        koll_before = client.get(
            "/api/v1/urlaubskonten/kollisionen",
            headers=other_headers,
            params={"von": VON.isoformat(), "bis": BIS.isoformat()},
        )
        assert koll_before.status_code == 200
        assert len(koll_before.json()) == 1

        cal_before = client.get(
            "/api/v1/kalender/matrix",
            headers=auth_headers_admin,
            params={"von_datum": VON.isoformat(), "bis_datum": BIS.isoformat()},
        )
        assert cal_before.status_code == 200
        cal_row_before = next(m for m in cal_before.json()["mitarbeiter"] if m["id"] == str(USER_ID))
        assert cal_row_before["tage"][VON.isoformat()]["status"] == "abwesend"

        # withdraw still rejects approved request
        w_res = client.patch(f"/api/v1/antraege/{antrag_id}/withdraw", headers=auth_headers)
        assert w_res.status_code == 400

        # 4. Foreign non-admin cannot cancel; Admin cancels with mandatory reason
        forbid_res = client.patch(
            f"/api/v1/antraege/{antrag_id}/stornieren",
            headers=other_headers,
            json={"grund": "Unbefugter Versuch"},
        )
        assert forbid_res.status_code == 403

        storno_res = client.patch(
            f"/api/v1/antraege/{antrag_id}/stornieren",
            headers=auth_headers_admin,
            json={"grund": "Projekttermin verschoben"},
        )
        assert storno_res.status_code == 200, storno_res.text
        storno_body = storno_res.json()
        assert storno_body["status"] == "storniert"
        assert storno_body["storno_grund"] == "Projekttermin verschoben"
        assert storno_body["storniert_von"] == str(ADMIN_ID)
        assert storno_body["storniert_am"] is not None
        assert storno_body["genehmigt_von"] == str(ADMIN_ID)
        assert storno_body["genehmigt_am"] is not None

        # Double-storno -> 409
        again_res = client.patch(
            f"/api/v1/antraege/{antrag_id}/stornieren",
            headers=auth_headers,
            json={"grund": "Zweiter Versuch"},
        )
        assert again_res.status_code == 409

        # 5. Verify all downstream views cleared
        me_after = client.get("/api/v1/urlaubskonten/me", headers=auth_headers, params={"jahr": JAHR})
        assert me_after.json()["stand"]["verbraucht_tage"] == 0.0
        assert me_after.json()["stand"]["verbleibend_tage"] == 30.0

        matrix_after = client.get(
            "/api/v1/urlaubskonten/matrix",
            headers=auth_headers_admin,
            params={"von": VON.isoformat(), "bis": BIS.isoformat()},
        )
        zeile_after = next(z for z in matrix_after.json()["zeilen"] if z["user_id"] == str(USER_ID))
        assert zeile_after["eintraege"] == []

        koll_after = client.get(
            "/api/v1/urlaubskonten/kollisionen",
            headers=other_headers,
            params={"von": VON.isoformat(), "bis": BIS.isoformat()},
        )
        assert koll_after.json() == []

        # Calendar matrix also excludes the cancelled leave
        cal_after = client.get(
            "/api/v1/kalender/matrix",
            headers=auth_headers_admin,
            params={"von_datum": VON.isoformat(), "bis_datum": BIS.isoformat()},
        )
        assert cal_after.status_code == 200
        cal_row = next(m for m in cal_after.json()["mitarbeiter"] if m["id"] == str(USER_ID))
        assert all(cell["status"] != "abwesend" for cell in cal_row["tage"].values())

        # Same days can be requested again without 409 overlap
        rebook_res = client.post(
            "/api/v1/antraege",
            headers=auth_headers,
            json={
                "typ": "urlaub",
                "von_datum": VON.isoformat(),
                "bis_datum": BIS.isoformat(),
                "grund": "Neu beantragt nach Storno",
            },
        )
        assert rebook_res.status_code == 201, rebook_res.text

        # GoBD AuditLog + AuditChangeHistory persisted
        audit_rows = _sql(
            "SELECT aktion FROM audit_log WHERE entitaet_id = %s::uuid ORDER BY timestamp",
            (antrag_id,),
        )
        assert [r[0] for r in audit_rows] == ["create_antrag", "approve_antrag", "storniere_antrag"]

        hist_rows = _sql(
            "SELECT action, reason FROM audit_change_history WHERE entity_id = %s ORDER BY changed_at_utc",
            (antrag_id,),
        )
        assert ("STORNO", "Projekttermin verschoben") in hist_rows
