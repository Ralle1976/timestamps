"""Regression #222: the account response names the deputy and tells whether he left.

Deactivating an employee writes is_active only to the Mitarbeiter row, never to
the Urlaubskonto row. /kalender/mitarbeiter lists active employees only, so an
exited deputy has no option in the select of the edit form: it showed "kein
Vertreter" while the form still sent his id. The response now carries
vertreter_name and vertreter_aktiv, resolved within the tenant like the owner
(#125). A deputy without a row in the tenant stays unnamed.
"""
import uuid
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from starlette.requests import Request
from starlette.responses import Response

from app.routers import urlaubskonten as urlaub_router
from app.routers import urlaubskonten_abfragen as abfragen_router
from app.routers import urlaubskonten_common as urlaub_common
from app.schemas.urlaubskonto import UrlaubskontoUpdateRequest

TENANT = uuid.uuid4()
ANNA, BEN, NINA, CHRIS, DORIS, OHNE_STAMMSATZ = (uuid.uuid4() for _ in range(6))

STAND = {
    "jahr": 2026,
    "jahresanspruch_tage": 30.0,
    "anspruch_anteilig_tage": 30.0,
    "uebertrag_tage": 0.0,
    "uebertrag_verfallen": False,
    "verfallen_am": date(2027, 3, 31),
    "verbraucht_tage": 0.0,
    "bewegungen_tage": 0.0,
    "verbleibend_tage": 30.0,
    "gesamtkontingent_tage": 30.0,
}


def _konto(user_id, vertreter_id=None):
    return SimpleNamespace(
        id=uuid.uuid4(),
        tenant_id=TENANT,
        user_id=user_id,
        vertreter_id=vertreter_id,
        jahr=2026,
        jahresanspruch_tage=Decimal("30.0"),
        uebertrag_tage=Decimal("0"),
        eintrittsdatum=None,
        austrittsdatum=None,
        verfallen_am=date(2027, 3, 31),
        verreichte_tage_snapshot=None,
        notiz=None,
        created_at=None,
        updated_at=None,
    )


def _anfrage(methode="GET", pfad="/api/v1/urlaubskonten"):
    return Request(
        {
            "type": "http",
            "method": methode,
            "path": pfad,
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "query_string": b"",
            "server": ("testserver", 80),
            "scheme": "http",
        }
    )


def _db(stamm):
    """Db that answers the lookup of the master rows with `stamm`."""
    db = MagicMock()
    db.commit = AsyncMock()
    resultat = MagicMock()
    resultat.all.return_value = stamm
    db.execute = AsyncMock(return_value=resultat)
    return db


@contextmanager
def _liste_gepatcht(zeilen):
    """Die Liste liefert genau `zeilen`; nur die Vertreter-suche bleibt echt."""
    inhaber = [zeile[0].user_id for zeile in zeilen]
    with (
        patch.object(
            urlaub_router, "konten_fuer_jahr_seite", new=AsyncMock(return_value=(zeilen, len(zeilen)))
        ),
        patch.object(
            urlaub_router,
            "konten_staende_batch",
            new=AsyncMock(return_value={uid: dict(STAND) for uid in inhaber}),
        ),
    ):
        yield


async def _liste(db):
    return await urlaub_router.get_konten(
        request=_anfrage(),
        response=Response(),
        jahr=2026,
        current_user=MagicMock(),
        tenant_id=TENANT,
        db=db,
    )


@pytest.mark.asyncio
async def test_stamm_angaben_nennt_den_vertreter():
    db = _db([(ANNA, "Anna Aktiv", "1001", True), (BEN, "Ben Bande", "1002", False)])

    angaben = await urlaub_common._stamm_angaben(db, TENANT, _konto(ANNA, BEN))

    assert angaben == {
        "mitarbeiter_name": "Anna Aktiv",
        "personalnummer": "1001",
        "mitarbeiter_aktiv": True,
        "vertreter_name": "Ben Bande",
        "vertreter_aktiv": False,
    }
    # Owner and deputy come from one lookup.
    assert db.execute.await_count == 1


@pytest.mark.asyncio
async def test_stamm_angaben_ohne_fund():
    db = _db([(ANNA, "Anna Aktiv", "1001", True)])

    ohne = await urlaub_common._stamm_angaben(db, TENANT, _konto(ANNA))
    fremd = await urlaub_common._stamm_angaben(db, TENANT, _konto(ANNA, OHNE_STAMMSATZ))

    assert (ohne["vertreter_name"], ohne["vertreter_aktiv"]) == (None, None)
    assert (fremd["vertreter_name"], fremd["vertreter_aktiv"]) == (None, None)


@pytest.mark.asyncio
async def test_liste_bennt_den_vertreter():
    db = _db([(BEN, "Ben Bande", "1002", False), (NINA, "Nina Neu", "1005", True)])
    zeilen = [
        (_konto(ANNA, BEN), "Anna Aktiv", "1001", True),
        (_konto(BEN, NINA), "Ben Bande", "1002", False),
        (_konto(CHRIS, OHNE_STAMMSATZ), "Chris Center", "1003", True),
        (_konto(DORIS), "Doris Dauer", "1004", True),
    ]
    with _liste_gepatcht(zeilen):
        result = await _liste(db)

    assert {r.konto.user_id: (r.konto.vertreter_name, r.konto.vertreter_aktiv) for r in result} == {
        ANNA: ("Ben Bande", False),
        BEN: ("Nina Neu", True),
        CHRIS: (None, None),
        DORIS: (None, None),
    }
    assert [r.konto.mitarbeiter_name for r in result] == [
        "Anna Aktiv", "Ben Bande", "Chris Center", "Doris Dauer"
    ]


@pytest.mark.asyncio
async def test_liste_eine_frage_pro_seite():
    db = _db([])
    zeilen = [(_konto(ANNA, BEN), "Anna", None, True), (_konto(DORIS), "Doris", None, True)]
    with _liste_gepatcht(zeilen):
        await _liste(db)

    # One lookup for the page, not one per account; accounts without a deputy add nothing.
    assert db.execute.await_count == 1
    params = db.execute.await_args.args[0].compile().params
    assert TENANT in params.values()
    assert [BEN] in params.values()


@pytest.mark.asyncio
async def test_liste_ohne_vertreter_ohne_frage():
    db = _db([])
    zeilen = [(_konto(ANNA), "Anna", None, True), (_konto(DORIS), "Doris", None, True)]
    with _liste_gepatcht(zeilen):
        result = await _liste(db)

    assert [(r.konto.vertreter_name, r.konto.vertreter_aktiv) for r in result] == [(None, None)] * 2
    assert db.execute.await_count == 0


@pytest.mark.asyncio
async def test_me_nennt_den_eigenen_vertreter():
    db = _db([(ANNA, "Anna Aktiv", "1001", True), (BEN, "Ben Bande", "1002", False)])
    with (
        patch.object(abfragen_router, "konto_holen", new=AsyncMock(return_value=_konto(ANNA, BEN))),
        patch.object(abfragen_router, "konto_stand", new=AsyncMock(return_value=dict(STAND))),
    ):
        result = await abfragen_router.get_mein_konto(
            request=_anfrage("GET", "/api/v1/urlaubskonten/me"),
            jahr=2026,
            current_user=MagicMock(),
            tenant_id=TENANT,
            db=db,
        )

    assert (result.konto.vertreter_name, result.konto.vertreter_aktiv) == ("Ben Bande", False)


@pytest.mark.asyncio
async def test_patch_antwort_traegt_den_vertreter():
    konto = _konto(ANNA, BEN)
    db = _db([(ANNA, "Anna Aktiv", "1001", True), (BEN, "Ben Bande", "1002", False)])
    aktualisieren = AsyncMock(return_value=konto)
    with (
        patch.object(urlaub_router, "assert_mitarbeiter_im_mandanten", new=AsyncMock()),
        patch.object(urlaub_router, "konto_aktualisieren", new=aktualisieren),
        patch.object(urlaub_router, "konto_stand", new=AsyncMock(return_value=dict(STAND))),
        patch.object(urlaub_router, "AuditRepo") as audit_repo,
    ):
        audit_repo.return_value.log = AsyncMock()
        result = await urlaub_router.update_konto(
            request=_anfrage("PATCH", f"/api/v1/urlaubskonten/{konto.id}"),
            konto_id=konto.id,
            data=UrlaubskontoUpdateRequest(vertreter_id=BEN),
            current_user=MagicMock(),
            tenant_id=TENANT,
            db=db,
        )

    # Saving without a change hands the exited deputy through; nothing clears him.
    assert aktualisieren.await_args.kwargs["vertreter_id"] == BEN
    assert (result.konto.vertreter_name, result.konto.vertreter_aktiv) == ("Ben Bande", False)
