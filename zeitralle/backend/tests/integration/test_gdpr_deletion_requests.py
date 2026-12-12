"""
Integrationstests fuer die Löschanträge (Art. 17 DSGVO):
Liste, einzelner Antrag, Rate-Limit, Mandantentrennung.

Siehe tests/integration/gdpr_fixtures.py fuer die gemeinsamen Fixtures und
tests/integration/test_gdpr_deletion.py fuer den Antrag selbst. Die
HTTP-Endpunkte, die docs/compliance/GDPR_DELETION_PROCESS.md beschreibt,
sind in der App nicht registriert - getestet wird die Service-Ebene.
"""
import uuid

import pytest

from app.core.auth import require_admin
from tests.integration.gdpr_fixtures import (  # noqa: F401 - Fixtures
    KOLONNENFUERER_ID,
    admin_token,
    db,
    deletion_service,
    kolonnenfuehrer_token,
    resolve_identity,
    user_token,
)


# =============================================================================
# TEST: List Deletion Requests (Admin)
# =============================================================================


async def test_admin_can_list_deletion_requests(db, deletion_service, admin_token, other_user_id, test_tenant_id):
    """
    Test: Admin kann alle Löschanträge sehen

    Expected:
    - Liste der Löschanträge des Mandanten
    """
    token, _ = admin_token

    await deletion_service.request_deletion(
        user_id=other_user_id,
        tenant_id=test_tenant_id,
        reason="Antrag für die Liste",
    )

    anträge = await deletion_service.get_deletion_requests(tenant_id=test_tenant_id)

    assert len(anträge) == 1
    assert anträge[0]["status"] == "pending"
    assert str(anträge[0]["tenant_id"]) == str(test_tenant_id)


async def test_admin_can_filter_deletion_requests(db, deletion_service, admin_token, other_user_id, test_tenant_id):
    """
    Test: Admin kann Löschanträge filtern (status)

    Expected:
    - Nur Anträge mit passendem Status
    """
    token, _ = admin_token

    await deletion_service.request_deletion(
        user_id=other_user_id,
        tenant_id=test_tenant_id,
        reason="Antrag für den Statusfilter",
    )

    pending = await deletion_service.get_deletion_requests(
        tenant_id=test_tenant_id, status="pending"
    )
    approved = await deletion_service.get_deletion_requests(
        tenant_id=test_tenant_id, status="approved"
    )

    assert len(pending) == 1
    assert approved == []


async def test_invalid_status_filter_returns_empty_list(db, deletion_service, admin_token, other_user_id, test_tenant_id):
    """
    Test: Unbekannter Status-Filter liefert keine Anträge

    Expected:
    - Die Liste bleibt leer (der Service validiert den Status nicht - die
      HTTP-Schicht, die 400 liefern würde, fehlt; siehe Modul-Docstring)
    """
    token, _ = admin_token

    await deletion_service.request_deletion(
        user_id=other_user_id,
        tenant_id=test_tenant_id,
        reason="Antrag für den unbekannten Status",
    )

    anträge = await deletion_service.get_deletion_requests(
        tenant_id=test_tenant_id, status="invalid"
    )

    assert anträge == []


async def test_regular_user_cannot_list_deletion_requests(db, user_token):
    """
    Test: Normaler User kann NICHT alle Löschanträge sehen

    Expected:
    - 403 Forbidden
    - Nur Admin und Kolonnenführer dürfen die Liste abrufen
    """
    token, _ = user_token

    identitaet = await resolve_identity(db, token)

    with pytest.raises(Exception) as exc_info:
        await require_admin(identitaet)

    assert getattr(exc_info.value, "status_code", None) == 403


# =============================================================================
# TEST: Get Single Deletion Request
# =============================================================================


async def test_admin_can_get_deletion_request(db, deletion_service, admin_token, other_user_id, test_tenant_id):
    """
    Test: Admin kann einzelnen Löschantrag abrufen

    Expected:
    - Antrag mit seinen Daten (oder None, wenn es ihn nicht gibt)
    """
    token, _ = admin_token

    antrag = await deletion_service.request_deletion(
        user_id=other_user_id,
        tenant_id=test_tenant_id,
        reason="Antrag zum Abrufen",
    )

    gefunden = await deletion_service.get_deletion_request(
        request_id=antrag["id"], tenant_id=test_tenant_id
    )
    assert gefunden is not None
    assert str(gefunden["id"]) == str(antrag["id"])
    assert gefunden["status"] == "pending"

    unbekannt = await deletion_service.get_deletion_request(
        request_id=uuid.uuid4(), tenant_id=test_tenant_id
    )
    assert unbekannt is None


# =============================================================================
# TEST: Rate Limiting
# =============================================================================


async def test_second_pending_request_is_rejected(db, deletion_service, user_token, test_user_id, test_tenant_id):
    """
    Test: Pro Mitarbeiter ist nur ein offener Löschantrag möglich

    Expected:
    - Der zweite offene Antrag wird abgelehnt

    Ein Rate-Limit auf dem Löschpfad ist nicht testbar: der HTTP-Endpunkt
    existiert nicht (siehe Modul-Docstring). Die Ablehnung des zweiten
    Antrags ist die Guard, die der Service selbst hat.
    """
    token, _ = user_token

    await deletion_service.request_deletion(
        user_id=test_user_id,
        tenant_id=test_tenant_id,
        reason="Erster Löschantrag",
    )

    with pytest.raises(ValueError):
        await deletion_service.request_deletion(
            user_id=test_user_id,
            tenant_id=test_tenant_id,
            reason="Zweiter Löschantrag",
        )


# =============================================================================
# TEST: Tenant Isolation
# =============================================================================


async def test_tenant_isolation_deletion_requests(db, deletion_service, admin_token, other_user_id, other_tenant_id, test_tenant_id):
    """
    Test: Tenant-Isolation bei Löschanträgen

    Expected:
    - Ein Antrag des eigenen Mandanten ist im fremden Mandanten nicht sichtbar
    """
    token, _ = admin_token

    antrag = await deletion_service.request_deletion(
        user_id=other_user_id,
        tenant_id=test_tenant_id,
        reason="Antrag des eigenen Mandanten",
    )

    fremder = await deletion_service.get_deletion_request(
        request_id=antrag["id"], tenant_id=other_tenant_id
    )

    assert fremder is None
