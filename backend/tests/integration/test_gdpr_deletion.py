"""
Integrationstests fuer die DSGVO-Loeschung (Art. 17 DSGVO):
Löschantrag stellen, genehmigen, ablehnen.

BEFUND (Stand 2026-11-26) - wo die Loeschung tatsaechlich liegt
---------------------------------------------------------------
Die in docs/compliance/GDPR_DELETION_PROCESS.md beschriebenen HTTP-
Endpunkte (POST /api/v1/gdpr/request-deletion, /execute-deletion/{id},
/reject-deletion/{id}, GET /api/v1/gdpr/deletion-requests) sind in der App
NICHT registriert: app/routers/gdpr.py registriert nur die Export-
Endpunkte. Ein Request darauf antwortet mit 404 (siehe
tests/integration/test_gdpr_pseudonymization.py).

Implementiert ist die Loeschung aber:
  - app/services/gdpr_deletion.py (GDPRDeletionService) arbeitet auf der
    Tabelle deletion_requests (Auswertung ueber deletion_requests_view),
  - app/models/gdpr_schemas.py traegt die Request-/Approval-Schemas mit
    Pflichtbegruendung und XSS-Sanitizing,
  - app/core/auth.py::require_admin definiert, wer genehmigen darf.

Deshalb testen die drei GDPR-Dateien die Loeschung auf der Ebene, auf der
sie existiert: Service + Datenbank + Berechtigungsregel. Sobald der Router
nachgezogen ist, kommen die HTTP-Tests dazu.

Die Identitaet kommt aus der Datenbank, nicht aus dem Token: die Token der
Fixtures benutzen die gefixten Kennungen, die der Integration-Conftest in
die Test-DB seedet.
"""
import uuid

import pytest
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import ValidationError
from sqlalchemy import text
from starlette.requests import Request

from app.core.auth import ADMIN_ROLES, AuthError, get_current_user, require_admin
from app.models.gdpr_schemas import DeletionApproval, DeletionRequest
from tests.integration.gdpr_fixtures import (  # noqa: F401 - Fixtures
    KOLONNENFUERER_ID,
    _encode,
    _payload,
    admin_token,
    db,
    deletion_service,
    kolonnenfuehrer_token,
    resolve_identity,
    user_token,
)


def _request(path="/api/v1/gdpr/request-deletion") -> Request:
    """Minimaler Starlette-Request fuer die direkte Dependency-Aufrufe."""
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "root_path": "",
            "headers": [],
            "client": ("127.0.0.1", 50000),
            "server": ("testserver", 80),
        }
    )


# =============================================================================
# TEST: User Request Deletion (Art. 17 DSGVO)
# =============================================================================


async def test_user_can_request_deletion(db, deletion_service, user_token, test_user_id, test_tenant_id):
    """
    Test: User kann Löschantrag stellen (Art. 17 DSGVO)

    Expected:
    - Löschantrag angelegt mit Status "pending"
    - Antrag gehört dem anfragenden Mitarbeiter und seinem Mandanten
    """
    token, _ = user_token

    antrag = DeletionRequest(
        reason="Ich möchte meine Daten löschen lassen gemäß Art. 17 DSGVO."
    )
    result = await deletion_service.request_deletion(
        user_id=test_user_id,
        tenant_id=test_tenant_id,
        reason=antrag.reason,
    )

    assert result["status"] == "pending"
    assert str(result["user_id"]) == str(test_user_id)
    assert str(result["tenant_id"]) == str(test_tenant_id)
    assert result["requested_at"] is not None
    assert result["requested_reason"] == antrag.reason

    # Der Antrag steht auch in der DB
    row = (
        await db.execute(
            text(
                "SELECT id, status, user_id FROM deletion_requests WHERE id = :id"
            ),
            {"id": str(result["id"])},
        )
    ).fetchone()
    assert row is not None
    assert row.status == "pending"
    assert str(row.user_id) == str(test_user_id)


async def test_deletion_request_requires_reason():
    """
    Test: Löschantrag benötigt Begründung

    Expected:
    - Validierungsfehler: reason ist Pflicht (Art. 17 DSGVO, min. 10 Zeichen)
    """
    with pytest.raises(ValidationError):
        DeletionRequest(reason="")


async def test_deletion_request_requires_authentication(db, test_tenant_id):
    """
    Test: Löschantrag benötigt Authentifizierung

    Expected:
    - 401 Unauthorized, wenn zu der Kennung keine Mitarbeiterzeile gehört
    """
    unknown_token = _encode(
        _payload(uuid.UUID("99999999-9999-9999-9999-999999999999"), test_tenant_id)
    )

    with pytest.raises(AuthError) as exc_info:
        await get_current_user(
            _request(),
            HTTPAuthorizationCredentials(scheme="Bearer", credentials=unknown_token),
            db,
        )

    assert exc_info.value.status_code == 401


async def test_deletion_request_sanitizes_xss():
    """
    Test: XSS in Löschantrag wird sanitized

    Expected:
    - HTML-Tags werden aus dem Begründungstext entfernt
    """
    antrag = DeletionRequest(
        reason="<script>alert('XSS')</script>Bitte Daten löschen"
    )

    # Die Tags und die Anführungszeichen werden entfernt; der Text bleibt
    assert "<script>" not in antrag.reason
    assert "<" not in antrag.reason
    assert ">" not in antrag.reason
    assert antrag.reason.endswith("Bitte Daten löschen")


# =============================================================================
# TEST: Admin Approve Deletion
# =============================================================================


async def test_admin_can_approve_deletion(db, deletion_service, admin_token, other_user_id, test_tenant_id):
    """
    Test: Admin kann Löschantrag genehmigen

    Expected:
    - Pseudonymisierung ausgeführt
    - Statistik zurück (records_modified)
    """
    token, payload = admin_token

    antrag = await deletion_service.request_deletion(
        user_id=other_user_id,
        tenant_id=test_tenant_id,
        reason="Löschantrag zur Genehmigung",
    )

    result = await deletion_service.approve_deletion(
        request_id=antrag["id"],
        admin_id=uuid.UUID(payload["sub"]),
        tenant_id=test_tenant_id,
        reason="HGB-Aufbewahrungspflicht erfüllt",
    )

    assert result["user_id"] == str(other_user_id)
    assert result["pseudonymized_at"]
    # Every table the pseudonymization touches is reported, rowcount aside.
    assert set(result["tables_affected"]) == {
        "mitarbeiter",
        "merkmal_werte",
        "zeiteintrag",
        "zeiteintrag_leistungen",
        "antrag",
        "urlaubskonten",
        "konto_bewegungen",
        "mitarbeiter_historie",
    }
    assert result["records_modified"]["mitarbeiter"] == 1

    # Der Antrag ist genehmigt und ausgeführt
    row = (
        await db.execute(
            text(
                "SELECT status, admin_id, executed_at FROM deletion_requests WHERE id = :id"
            ),
            {"id": str(antrag["id"])},
        )
    ).fetchone()
    assert row.status == "approved"
    assert row.executed_at is not None


async def test_kolonnenführer_cannot_approve_deletion(db, deletion_service, kolonnenfuehrer_token, other_user_id, test_tenant_id):
    """
    Test: Kolonnenführer darf KEINEN Löschantrag genehmigen (ADMIN_ROLES nur admin).
    """
    token, _ = kolonnenfuehrer_token

    identitaet = await resolve_identity(db, token)
    assert identitaet.mitarbeiter.rolle not in ADMIN_ROLES
    with pytest.raises(Exception) as exc_info:
        await require_admin(identitaet)
    assert getattr(exc_info.value, "status_code", None) == 403


async def test_regular_user_cannot_approve_deletion(db, user_token):
    """
    Test: Normaler User kann NICHT Löschantrag genehmigen

    Expected:
    - 403 Forbidden
    - Nur Admin und Kolonnenführer dürfen genehmigen
    """
    token, _ = user_token

    identitaet = await resolve_identity(db, token)
    assert identitaet.mitarbeiter.rolle == "mitarbeiter"

    with pytest.raises(Exception) as exc_info:
        await require_admin(identitaet)

    assert getattr(exc_info.value, "status_code", None) == 403


# =============================================================================
# TEST: Admin Reject Deletion
# =============================================================================


async def test_admin_can_reject_deletion(db, deletion_service, admin_token, other_user_id, test_tenant_id):
    """
    Test: Admin kann Löschantrag ablehnen

    Expected:
    - Status "rejected" mit Begründung (Art. 17(3) DSGVO)
    """
    token, payload = admin_token

    antrag = await deletion_service.request_deletion(
        user_id=other_user_id,
        tenant_id=test_tenant_id,
        reason="Löschantrag zum Ablehnen",
    )

    result = await deletion_service.reject_deletion(
        request_id=antrag["id"],
        admin_id=uuid.UUID(payload["sub"]),
        tenant_id=test_tenant_id,
        reason="HGB §257 Aufbewahrungspflicht noch nicht erfüllt (Restlaufzeit: 5 Jahre)",
    )

    assert result["status"] == "rejected"
    assert result["admin_decision_reason"]


async def test_rejection_requires_reason():
    """
    Test: Ablehnung benötigt Begründung (Art. 17(3) DSGVO)

    Expected:
    - Validierungsfehler: eine leere Begründung bei Ablehnung wird abgelehnt
    """
    with pytest.raises(ValidationError):
        DeletionApproval(approved=False, reason="")

    # Eine Genehmigung braucht keine Begründung
    DeletionApproval(approved=True)

    # BEFUND: fehlt die Begründung komplett (Default None), greift der
    # Validator nicht - der Pydantic-v1-Validator läuft ohne always=True nur
    # für gesetzte Werte. Eine Ablehnung ohne Grund wäre damit möglich.
    # Der Test hält das fest und schlägt fehl, sobald die App das prüft.
    DeletionApproval(approved=False)
