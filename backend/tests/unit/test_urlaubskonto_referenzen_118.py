"""Regression #118: references and dates on the Urlaubskonten admin routes.

POST/PATCH /urlaubskonten took any user_id/vertreter_id. The foreign key on
mitarbeiter.id is global, so an employee of another tenant was stored, and an
unknown or nil UUID only failed at the database (500 with the FK text). PATCH
also accepted a leaving date before the hire date: only the create schema
validated the window, and a patch with one date never sees the stored other.

Runs without Postgres; the workflow against the real database is in
tests/integration/test_urlaubskonten.py.
"""
import uuid
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request

from app.routers import urlaubskonten as urlaub_router
from app.schemas.urlaubskonto import UrlaubskontoCreateRequest, UrlaubskontoUpdateRequest
from app.services import urlaubskonto_service

TENANT = uuid.uuid4()
KONTO_ID = uuid.uuid4()
INHABER, STELLVERTRETER = uuid.uuid4(), uuid.uuid4()
FREMDES, UNBEKANNTES = uuid.uuid4(), uuid.uuid4()  # other tenant / no row at all
NIL = uuid.UUID(int=0)
FENSTER_UMGEKEHRT = "austrittsdatum liegt vor eintrittsdatum"

KENNUNGEN = pytest.mark.parametrize("kennung", [FREMDES, UNBEKANNTES, NIL], ids=["fremd", "unbekannt", "nil"])

STAND = {
    "jahr": 2031,
    "jahresanspruch_tage": 30.0,
    "anspruch_anteilig_tage": 30.0,
    "uebertrag_tage": 0.0,
    "uebertrag_verfallen": False,
    "verfallen_am": date(2032, 3, 31),
    "verbraucht_tage": 0.0,
    "bewegungen_tage": 0.0,
    "verbleibend_tage": 30.0,
    "gesamtkontingent_tage": 30.0,
}


class _Db:
    """Answers the tenant lookup, the master window and the account load;
    records writes."""

    def __init__(self, mitglieder=(), konto=None, fenster=None):
        self.mitglieder = set(mitglieder)
        self.konto = konto
        self.fenster = fenster  # (eintrittsdatum, austrittsdatum) of the master, None without a row
        self.added = []
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.flush = AsyncMock()
        self.execute = AsyncMock(side_effect=self._execute)

    async def _execute(self, stmt):
        result = MagicMock()
        if "FROM mitarbeiter" in str(stmt):
            result.all.return_value = [
                (uid, "Name", "P-1", uid != STELLVERTRETER) for uid in self.mitglieder
            ]
            result.scalars.return_value.all.return_value = list(self.mitglieder)
            result.one_or_none.return_value = self.fenster
        else:
            result.scalar_one_or_none.return_value = self.konto
        return result

    def add(self, eintrag):
        self.added.append(eintrag)


def _konto(**felder):
    werte = dict(
        id=KONTO_ID,
        tenant_id=TENANT,
        user_id=INHABER,
        vertreter_id=None,
        jahr=2031,
        jahresanspruch_tage=Decimal("30.0"),
        uebertrag_tage=Decimal("0"),
        eintrittsdatum=None,
        austrittsdatum=None,
        verfallen_am=date(2032, 3, 31),
        verreichte_tage_snapshot=None,
        notiz=None,
        created_at=None,
        updated_at=None,
    )
    werte.update(felder)
    return SimpleNamespace(**werte)


def _anfrage(method):
    return Request(
        {
            "type": "http",
            "method": method,
            "path": "/api/v1/urlaubskonten",
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "query_string": b"",
            "server": ("testserver", 80),
            "scheme": "http",
        }
    )


async def _anlegen(db, **felder):
    data = UrlaubskontoCreateRequest(
        **{"user_id": INHABER, "jahr": 2031, "jahresanspruch_tage": 30, **felder}
    )
    return await urlaub_router.create_konto(
        request=_anfrage("POST"), data=data, current_user=MagicMock(), tenant_id=TENANT, db=db
    )


async def _aendern(db, **felder):
    return await urlaub_router.update_konto(
        request=_anfrage("PATCH"),
        konto_id=KONTO_ID,
        data=UrlaubskontoUpdateRequest(**felder),
        current_user=MagicMock(),
        tenant_id=TENANT,
        db=db,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("feld", ["user_id", "vertreter_id"])
@KENNUNGEN
async def test_anlage_referenz_ungueltig_404(feld, kennung):
    db = _Db(mitglieder=[INHABER])
    with (
        patch.object(urlaub_router, "konto_erstellen", new=AsyncMock(return_value=_konto())) as erstellen,
        patch.object(urlaub_router, "konto_stand", new=AsyncMock(return_value=STAND)),
        pytest.raises(HTTPException) as fehler,
    ):
        await _anlegen(db, **{feld: kennung})

    assert (fehler.value.status_code, fehler.value.detail) == (
        404,
        "Mitarbeiter nicht gefunden" if feld == "user_id" else "Vertreter nicht gefunden",
    )
    # Rejected before any write and before the master window is read:
    # the lookup is the only statement, no service call, no row, no audit entry.
    assert db.execute.await_count == 1
    erstellen.assert_not_awaited()
    assert db.added == []
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_anlage_gueltiger_vertreter():
    """A former employee stays a valid deputy: is_active is not part of the check."""
    db = _Db(mitglieder=[INHABER, STELLVERTRETER])
    with (
        patch.object(urlaub_router, "konto_erstellen", new=AsyncMock(return_value=_konto())) as erstellen,
        patch.object(urlaub_router, "konto_stand", new=AsyncMock(return_value=STAND)),
    ):
        await _anlegen(db, vertreter_id=STELLVERTRETER)

    assert erstellen.await_args.kwargs["vertreter_id"] == STELLVERTRETER
    db.commit.assert_awaited_once()
    assert [eintrag.aktion for eintrag in db.added] == ["urlaubskonto_create"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "form, stamm, erwartet",
    [
        ({}, (date(2031, 2, 1), date(2031, 6, 30)), (date(2031, 2, 1), date(2031, 6, 30))),
        ({"austrittsdatum": date(2031, 3, 31)}, (date(2031, 2, 1), None), (date(2031, 2, 1), date(2031, 3, 31))),
        ({}, None, (None, None)),
    ],
    ids=["leer_nimmt_den_stamm", "formseite_gewinnt", "ohne_stammzeile_offen"],
)
async def test_anlage_nimmt_das_stammfenster(form, stamm, erwartet):
    """A blank form side takes the employment window of the employee master (#117),
    after the tenant lookup accepted the references."""
    db = _Db(mitglieder=[INHABER], fenster=stamm)
    with (
        patch.object(urlaub_router, "konto_erstellen", new=AsyncMock(return_value=_konto())) as erstellen,
        patch.object(urlaub_router, "konto_stand", new=AsyncMock(return_value=STAND)),
    ):
        await _anlegen(db, **form)

    werte = erstellen.await_args.kwargs
    assert (werte["eintrittsdatum"], werte["austrittsdatum"]) == erwartet
    # And it is the owner's window: his id and the tenant are bound on the read.
    fenster_lesen = db.execute.await_args_list[1].args[0].compile().params.values()
    assert set(fenster_lesen) == {TENANT, INHABER}


@pytest.mark.asyncio
async def test_nachschlag_ist_mandantenbezogen():
    db = _Db(mitglieder=[INHABER])
    with (
        patch.object(urlaub_router, "konto_erstellen", new=AsyncMock(return_value=_konto())),
        patch.object(urlaub_router, "konto_stand", new=AsyncMock(return_value=STAND)),
        pytest.raises(HTTPException) as fehler,
    ):
        await _anlegen(db, user_id=UNBEKANNTES, vertreter_id=FREMDES)

    # The account owner is reported first; both references share one lookup.
    assert fehler.value.detail == "Mitarbeiter nicht gefunden"
    assert db.execute.await_count == 1
    werte = list(db.execute.await_args.args[0].compile().params.values())
    assert TENANT in werte
    assert [UNBEKANNTES, FREMDES] in werte


@pytest.mark.asyncio
@KENNUNGEN
async def test_patch_vertreter_ungueltig_404(kennung):
    db = _Db(mitglieder=[INHABER])
    with (
        patch.object(urlaub_router, "konto_aktualisieren", new=AsyncMock(return_value=_konto())) as aktualisieren,
        patch.object(urlaub_router, "konto_stand", new=AsyncMock(return_value=STAND)),
        pytest.raises(HTTPException) as fehler,
    ):
        await _aendern(db, vertreter_id=kennung)

    assert (fehler.value.status_code, fehler.value.detail) == (404, "Vertreter nicht gefunden")
    aktualisieren.assert_not_awaited()
    assert db.added == []
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("vertreter", [None, STELLVERTRETER], ids=["entfernt", "gesetzt"])
async def test_patch_vertreter_zum_service(vertreter):
    db = _Db(mitglieder=[INHABER, STELLVERTRETER])
    with (
        patch.object(urlaub_router, "konto_aktualisieren", new=AsyncMock(return_value=_konto())) as aktualisieren,
        patch.object(urlaub_router, "konto_stand", new=AsyncMock(return_value=STAND)),
    ):
        await _aendern(db, vertreter_id=vertreter)

    aktualisieren.assert_awaited_once_with(db, TENANT, KONTO_ID, vertreter_id=vertreter)


@pytest.mark.parametrize("schema", [UrlaubskontoCreateRequest, UrlaubskontoUpdateRequest])
def test_fensterregel_beide_schemata(schema):
    """One rule and one message for create and update (the payload contradicts itself)."""
    stamm = (
        {"user_id": INHABER, "jahr": 2031, "jahresanspruch_tage": 30}
        if schema is UrlaubskontoCreateRequest
        else {}
    )
    with pytest.raises(ValidationError) as fehler:
        schema(**stamm, eintrittsdatum=date(2031, 3, 1), austrittsdatum=date(2031, 2, 1))

    assert FENSTER_UMGEKEHRT in str(fehler.value)
    # An open side and an empty patch are fine, the same day on both sides too.
    for offen in (
        {},
        {"eintrittsdatum": date(2031, 3, 1)},
        {"austrittsdatum": date(2031, 2, 1)},
        {"eintrittsdatum": None, "austrittsdatum": None},
        {"eintrittsdatum": date(2031, 2, 1), "austrittsdatum": date(2031, 2, 1)},
    ):
        schema(**stamm, **offen)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "gespeichert, felder",
    [
        ({"eintrittsdatum": date(2031, 3, 1)}, {"austrittsdatum": date(2031, 2, 1)}),
        ({"austrittsdatum": date(2031, 6, 30)}, {"eintrittsdatum": date(2031, 7, 1)}),
        (
            {"eintrittsdatum": date(2031, 3, 1), "austrittsdatum": date(2031, 6, 30)},
            {"eintrittsdatum": date(2031, 7, 1)},
        ),
        (
            {"eintrittsdatum": date(2031, 5, 1), "austrittsdatum": date(2031, 2, 1)},
            {"eintrittsdatum": date(2031, 6, 1)},
        ),
    ],
    ids=["austritt_vor_eintritt", "eintritt_nach_austritt", "hinter_das_alte_ende", "alt_fenster_bleibt_umgekehrt"],
)
async def test_patch_teilfenster_400(gespeichert, felder):
    """A single valid date can still end up behind the stored other one."""
    konto = _konto(**gespeichert)
    db = _Db(konto=konto)
    vorher = (konto.eintrittsdatum, konto.austrittsdatum)

    with (
        patch.object(urlaub_router, "konto_stand", new=AsyncMock(return_value=STAND)),
        pytest.raises(HTTPException) as fehler,
    ):
        await _aendern(db, **felder)

    assert (fehler.value.status_code, fehler.value.detail) == (400, FENSTER_UMGEKEHRT)
    db.rollback.assert_awaited_once()
    db.flush.assert_not_awaited()
    db.commit.assert_not_awaited()
    assert db.added == []
    assert (konto.eintrittsdatum, konto.austrittsdatum) == vorher


@pytest.mark.asyncio
async def test_altes_fenster_oeffnen():
    """A window stored reversed before the fix stays editable."""
    konto = _konto(eintrittsdatum=date(2031, 5, 1), austrittsdatum=date(2031, 2, 1))
    with patch.object(urlaub_router, "konto_stand", new=AsyncMock(return_value=STAND)):
        antwort = await _aendern(_Db(konto=konto), austrittsdatum=None)

    assert antwort.konto.austrittsdatum is None


@pytest.mark.asyncio
async def test_altes_fenster_ohne_datum_editierbar():
    """A row stored reversed before the fix stays editable while the patch leaves the dates alone."""
    konto = _konto(eintrittsdatum=date(2031, 5, 1), austrittsdatum=date(2031, 2, 1))
    with patch.object(urlaub_router, "konto_stand", new=AsyncMock(return_value=STAND)):
        await _aendern(_Db(konto=konto), notiz="Altbestand")

    assert konto.notiz == "Altbestand"
    assert (konto.eintrittsdatum, konto.austrittsdatum) == (date(2031, 5, 1), date(2031, 2, 1))


@pytest.mark.asyncio
async def test_service_anlage_prueft_fenster():
    """The service guards the window itself, not only the schema that answers 422."""
    db = _Db()
    with pytest.raises(ValueError) as fehler:
        await urlaubskonto_service.konto_erstellen(
            db,
            TENANT,
            user_id=INHABER,
            jahr=2031,
            jahresanspruch_tage=Decimal("30"),
            eintrittsdatum=date(2031, 3, 1),
            austrittsdatum=date(2031, 2, 1),
        )

    assert str(fehler.value) == FENSTER_UMGEKEHRT
    db.execute.assert_not_awaited()
    assert db.added == []
