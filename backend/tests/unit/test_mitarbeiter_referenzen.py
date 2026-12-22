"""Employee references in write routes must belong to the caller's tenant.

Gate S of #118: besides /urlaubskonten four more routes took an employee id
from the body without a tenant check. A foreign id was written with 201, an
unknown one reached the flush and answered 500. No Postgres here: the db
double answers the lookup with the given employees of the tenant only.
"""
import uuid
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.core import identity
from app.models.schichtplan_schemas import SchichtTauschRequest, SchichtZuordnungRequest
from app.models.schemas import AntragCreateRequest
from app.routers import antraege, schichtplan, zeitmodelle
from app.schemas.zeitmodell import ZuweisungCreate

TENANT, ADMIN, INHABER, STELLVERTRETER = (uuid.uuid4() for _ in range(4))
FREMDES, UNBEKANNTES = uuid.uuid4(), uuid.uuid4()
NIL = uuid.UUID(int=0)
MELDUNG = "Mitarbeiter nicht gefunden"

KENNUNGEN = pytest.mark.parametrize(
    "kennung", [FREMDES, UNBEKANNTES, NIL], ids=["fremd", "unbekannt", "nil"]
)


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


# --- the shared check ------------------------------------------------------------


@KENNUNGEN
@pytest.mark.asyncio
async def test_ausserhalb_des_mandants_404(kennung):
    with pytest.raises(HTTPException) as fehler:
        await identity.assert_mitarbeiter_im_mandanten(_db(), TENANT, {"Mitarbeiter": kennung})

    assert (fehler.value.status_code, fehler.value.detail) == (404, MELDUNG)


@pytest.mark.asyncio
async def test_nennt_die_fehlende_rolle():
    db = _db(mitglieder=[INHABER])

    with pytest.raises(HTTPException) as fehler:
        await identity.assert_mitarbeiter_im_mandanten(
            db, TENANT, {"Mitarbeiter": INHABER, "Vertreter": FREMDES}
        )

    assert fehler.value.detail == "Vertreter nicht gefunden"


@pytest.mark.asyncio
async def test_abfrage_ist_mandantenbezogen():
    db = _db(mitglieder=[INHABER, STELLVERTRETER])
    referenzen = {"Mitarbeiter": INHABER, "Vertreter": STELLVERTRETER}

    await identity.assert_mitarbeiter_im_mandanten(db, TENANT, referenzen)

    db.execute.assert_awaited_once()
    stmt = db.execute.await_args.args[0]
    assert "mitarbeiter.tenant_id =" in str(stmt)
    werte = list(stmt.compile().params.values())
    assert TENANT in werte
    assert [w for w in werte if isinstance(w, list)] == [[INHABER, STELLVERTRETER]]


@pytest.mark.asyncio
async def test_gleiche_kennung_wird_einmal_gesucht():
    db = _db(mitglieder=[INHABER])

    await identity.assert_mitarbeiter_im_mandanten(
        db, TENANT, {"Mitarbeiter": INHABER, "Vertreter": INHABER}
    )

    ids = [w for w in db.execute.await_args.args[0].compile().params.values() if isinstance(w, list)]
    assert ids == [[INHABER]]


@pytest.mark.asyncio
async def test_ohne_referenz_keine_abfrage():
    db = _db()

    await identity.assert_mitarbeiter_im_mandanten(db, TENANT, {"Vertreter": None})

    db.execute.assert_not_awaited()


# --- call sites ----------------------------------------------------------------


@pytest.fixture
def antrag_router(monkeypatch):
    monkeypatch.setattr(antraege, "berechne_abwesenheit", AsyncMock())
    return antraege


@KENNUNGEN
@pytest.mark.asyncio
async def test_antrag_fuer_mitarbeiter(antrag_router, kennung):
    db = _db()
    data = AntragCreateRequest(
        typ="urlaub", von_datum=date(2031, 3, 2), bis_datum=date(2031, 3, 6), mitarbeiter_id=kennung
    )

    with pytest.raises(HTTPException) as fehler:
        await antrag_router.create_antrag(
            request=_anfrage(),
            data=data,
            region=None,
            current_user=_administrator(),
            tenant_id=TENANT,
            db=db,
        )

    assert (fehler.value.status_code, fehler.value.detail) == (404, MELDUNG)
    antrag_router.berechne_abwesenheit.assert_not_awaited()
    db.add.assert_not_called()
    db.commit.assert_not_awaited()


@pytest.fixture
def plan_router(monkeypatch):
    zuordnung = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=INHABER,
        datum=date(2031, 3, 2),
        schicht_definition_id=None,
        typ="manuell",
        grund=None,
        tausch_partner=None,
        is_storniert=False,
    )
    service = SimpleNamespace(
        zuordnung_speichern=AsyncMock(return_value=(zuordnung, (), None)),
        tauschen=AsyncMock(return_value=(zuordnung, ())),
    )
    monkeypatch.setattr(schichtplan, "SchichtplanService", lambda session: service)
    monkeypatch.setattr(schichtplan, "AuditRepo", lambda session: SimpleNamespace(log=AsyncMock()))
    return schichtplan, service


@KENNUNGEN
@pytest.mark.asyncio
async def test_zuordnung_fuer_mitarbeiter(plan_router, kennung):
    router, service = plan_router

    with pytest.raises(HTTPException) as fehler:
        await router.create_zuordnung(
            request=_anfrage(),
            data=SchichtZuordnungRequest(user_id=kennung, datum=date(2031, 3, 2)),
            current_user=SimpleNamespace(user_id=ADMIN),
            tenant_id=TENANT,
            db=_db(),
        )

    assert (fehler.value.status_code, fehler.value.detail) == (404, MELDUNG)
    service.zuordnung_speichern.assert_not_awaited()


@KENNUNGEN
@pytest.mark.asyncio
async def test_tausch_auf_mitarbeiter(plan_router, kennung):
    router, service = plan_router

    with pytest.raises(HTTPException) as fehler:
        await router.tausche_schicht(
            request=_anfrage(),
            data=SchichtTauschRequest(zuordnung_id=uuid.uuid4(), neuer_user_id=kennung, grund="Tausch"),
            current_user=SimpleNamespace(user_id=ADMIN),
            tenant_id=TENANT,
            db=_db(),
        )

    assert (fehler.value.status_code, fehler.value.detail) == (404, MELDUNG)
    # a rejected swap must not have storniert the original
    service.tauschen.assert_not_awaited()


@pytest.fixture
def zuweisung_router(monkeypatch):
    monkeypatch.setattr(zeitmodelle, "_modell_scoped", AsyncMock(return_value=SimpleNamespace()))
    monkeypatch.setattr(zeitmodelle, "record_change_history", AsyncMock())
    return zeitmodelle


@KENNUNGEN
@pytest.mark.asyncio
async def test_zuweisung_an_mitarbeiter(zuweisung_router, kennung):
    db = _db()
    tenant = SimpleNamespace(tenant_id=TENANT, user_id=ADMIN, mitarbeiter=None)

    with pytest.raises(HTTPException) as fehler:
        await zuweisung_router.zuweisung_anlegen(
            uuid.uuid4(),
            ZuweisungCreate(mitarbeiter_id=kennung, gueltig_von=date(2031, 1, 1)),
            db,
            tenant,
        )

    assert (fehler.value.status_code, fehler.value.detail) == (404, MELDUNG)
    zuweisung_router.record_change_history.assert_not_awaited()
    db.add.assert_not_called()
    db.commit.assert_not_awaited()


@KENNUNGEN
@pytest.mark.asyncio
async def test_eigener_mitarbeiter_passiert(plan_router, kennung):
    """The same ids are fine once the lookup knows them - the tenant is what counts."""
    router, service = plan_router

    await router.create_zuordnung(
        request=_anfrage(),
        data=SchichtZuordnungRequest(user_id=kennung, datum=date(2031, 3, 2)),
        current_user=SimpleNamespace(user_id=ADMIN),
        tenant_id=TENANT,
        db=_db(mitglieder=[kennung]),
    )

    assert service.zuordnung_speichern.await_count == 1
