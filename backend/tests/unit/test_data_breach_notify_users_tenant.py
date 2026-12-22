"""Data Breach notify-users tenant check (Gate S of #118).

The POST /data-breach/{id}/notify-users endpoint accepts user_ids from the body
without verifying they belong to the caller's tenant. A foreign or unknown id
was written with 201, an unknown one reached the flush and answered 500.

This test ensures assert_mitarbeiter_im_mandanten is called for every user_id.
"""
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.routers import data_breach
from app.schemas.data_breach import NotificationRequest

TENANT, ADMIN = (uuid.uuid4() for _ in range(2))
FREMDES, UNBEKANNTES = uuid.uuid4(), uuid.uuid4()
NIL = uuid.UUID(int=0)
MELDUNG = "user_.* nicht gefunden"


def _db(mitglieder=()):
    """Double whose lookup knows exactly the given employees of the tenant."""
    db = AsyncMock()
    erg = MagicMock()
    erg.scalars.return_value.all.return_value = list(mitglieder)
    db.execute.return_value = erg
    return db


def _anfrage():
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1",
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "query_string": b"",
        }
    )


def _administrator():
    return SimpleNamespace(user_id=ADMIN, mitarbeiter=SimpleNamespace(is_active=True, rolle="admin"))


@pytest.fixture
def breach_router(monkeypatch):
    """Mock the DataBreachService to isolate the tenant check."""
    service = SimpleNamespace(
        notify_affected_users=AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(data_breach, "DataBreachService", lambda session: service)
    return data_breach, service


KENNUNGEN = pytest.mark.parametrize(
    "kennung", [FREMDES, UNBEKANNTES, NIL], ids=["fremd", "unbekannt", "nil"]
)


@KENNUNGEN
@pytest.mark.asyncio
async def test_notify_users_fremder_mitarbeiter_404(breach_router, kennung):
    """A user_id from another tenant must be rejected with 404."""
    router, service = breach_router

    breach_id = uuid.uuid4()
    notification_data = NotificationRequest(user_ids=[str(kennung)])

    with pytest.raises(HTTPException) as fehler:
        await router.notify_users(
            request=_anfrage(),
            breach_id=breach_id,
            notification_data=notification_data,
            current_user=_administrator(),
            tenant_id=TENANT,
            db=_db(),
        )

    assert fehler.value.status_code == 404
    assert "nicht gefunden" in fehler.value.detail
    service.notify_affected_users.assert_not_awaited()


@pytest.mark.asyncio
async def test_notify_users_multiple_user_ids_one_unknown_404(breach_router):
    """If any user_id is unknown, all must be rejected with 404."""
    router, service = breach_router

    breach_id = uuid.uuid4()
    notification_data = NotificationRequest(user_ids=[str(FREMDES), str(UNBEKANNTES)])

    with pytest.raises(HTTPException) as fehler:
        await router.notify_users(
            request=_anfrage(),
            breach_id=breach_id,
            notification_data=notification_data,
            current_user=_administrator(),
            tenant_id=TENANT,
            db=_db(),
        )

    assert fehler.value.status_code == 404
    service.notify_affected_users.assert_not_awaited()


@pytest.mark.asyncio
async def test_notify_users_nennt_fehlende_rolle(breach_router):
    """The error message must identify which user_id failed."""
    router, service = breach_router
    db = _db(mitglieder=[ADMIN])  # known user in this tenant

    breach_id = uuid.uuid4()
    notification_data = NotificationRequest(user_ids=[str(ADMIN), str(FREMDES)])

    with pytest.raises(HTTPException) as fehler:
        await router.notify_users(
            request=_anfrage(),
            breach_id=breach_id,
            notification_data=notification_data,
            current_user=_administrator(),
            tenant_id=TENANT,
            db=db,
        )

    assert fehler.value.status_code == 404
    assert "user_" in fehler.value.detail and "nicht gefunden" in fehler.value.detail
    service.notify_affected_users.assert_not_awaited()


@pytest.mark.asyncio
async def test_notify_users_abfrage_ist_mandantenbezogen(breach_router):
    """The DB lookup must be scoped to the caller's tenant."""
    router, service = breach_router
    db = _db(mitglieder=[ADMIN, FREMDES])  # both "known" but only ADMIN belongs to TENANT

    breach_id = uuid.uuid4()
    notification_data = NotificationRequest(user_ids=[str(ADMIN)])

    await router.notify_users(
        request=_anfrage(),
        breach_id=breach_id,
        notification_data=notification_data,
        current_user=_administrator(),
        tenant_id=TENANT,
        db=db,
    )

    # The lookup should have been scoped to TENANT
    db.execute.assert_awaited_once()
    stmt = db.execute.await_args.args[0]
    assert "mitarbeiter.tenant_id =" in str(stmt)
    werte = list(stmt.compile().params.values())
    assert TENANT in werte
    assert [w for w in werte if isinstance(w, list)] == [[ADMIN]]
    service.notify_affected_users.assert_awaited_once()


@pytest.mark.asyncio
async def test_notify_users_gleiche_kennung_wird_einmal_gesucht(breach_router):
    """Duplicate user_ids must be de-duplicated before the DB lookup."""
    router, service = breach_router
    db = _db(mitglieder=[ADMIN])

    breach_id = uuid.uuid4()
    notification_data = NotificationRequest(user_ids=[str(ADMIN), str(ADMIN)])

    await router.notify_users(
        request=_anfrage(),
        breach_id=breach_id,
        notification_data=notification_data,
        current_user=_administrator(),
        tenant_id=TENANT,
        db=db,
    )

    ids = [w for w in db.execute.await_args.args[0].compile().params.values() if isinstance(w, list)]
    assert ids == [[ADMIN]]
    service.notify_affected_users.assert_awaited_once()


@pytest.mark.asyncio
async def test_notify_users_leere_liste_400(breach_router):
    """Empty user_ids list must be rejected with 400 before DB lookup."""
    router, service = breach_router

    breach_id = uuid.uuid4()
    notification_data = NotificationRequest(user_ids=[])

    with pytest.raises(HTTPException) as fehler:
        await router.notify_users(
            request=_anfrage(),
            breach_id=breach_id,
            notification_data=notification_data,
            current_user=_administrator(),
            tenant_id=TENANT,
            db=_db(),
        )

    assert fehler.value.status_code == 400
    assert "user_ids required" in fehler.value.detail
    service.notify_affected_users.assert_not_awaited()


@pytest.mark.asyncio
async def test_notify_users_eigene_mitarbeiter_passieren(breach_router):
    """User_ids that belong to the tenant pass the check and the service is called."""
    router, service = breach_router

    breach_id = uuid.uuid4()
    notification_data = NotificationRequest(user_ids=[str(ADMIN)])

    await router.notify_users(
        request=_anfrage(),
        breach_id=breach_id,
        notification_data=notification_data,
        current_user=_administrator(),
        tenant_id=TENANT,
        db=_db(mitglieder=[ADMIN]),
    )

    service.notify_affected_users.assert_awaited_once()