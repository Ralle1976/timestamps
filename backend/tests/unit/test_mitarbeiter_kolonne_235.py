"""The crew of an employee on the Stammblatt (issue #235): POST /mitarbeiter
answers an unknown, nil or foreign kolonne_id with a 422 instead of a 500 or a
row, and moving an employee to another crew ends the previous main membership.

The session is a double: a lookup filters the rows the test lists by the values
bound in the statement, and a flush meets the foreign key on
mitarbeiter.kolonne_id. The 500s of the original against PostgreSQL are in
tests/integration/test_mitarbeiter_kolonne_235.py.
"""
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from asyncpg.exceptions import ForeignKeyViolationError
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.mitarbeiter as mitarbeiter_mod
from app.models.kolonne import Kolonne
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.mitarbeiter import Mitarbeiter
from app.repositories.kolonne_repo import KolonneRepo
from app.services.mitarbeiter_kolonne import sync_kolonne_membership

MANDANT = uuid.uuid4()
MANDANT_FREMD = uuid.uuid4()
MELDUNG = "Kolonne gehoert nicht zum eigenen Mandanten"
NIL = uuid.UUID(int=0)
FREMD = uuid.uuid4()


class Treffer:
    def __init__(self, zeilen):
        self._zeilen = list(zeilen)

    def scalar_one_or_none(self):
        return self._zeilen[0] if self._zeilen else None


class KolonneDb:
    """A session with the crews, the employees and the memberships the test
    lists. A lookup filters them by tenant and by the id or email in the
    statement, as the database would."""

    def __init__(self, *, kolonnen=(), mitarbeiter=(), mitglieder=()):
        self.kolonnen = list(kolonnen)
        self.mitarbeiter = list(mitarbeiter)
        self.mitglieder = list(mitglieder)
        self.hinzugefuegt = []
        self.commits = 0

    async def execute(self, stmt):
        werte = stmt.compile().params
        tabelle = stmt.column_descriptions[0]["entity"]
        if tabelle is Kolonne:
            return Treffer(
                [
                    k
                    for k in self.kolonnen
                    if k.id == werte["id_1"] and k.tenant_id == werte["tenant_id_1"]
                ]
            )
        if tabelle is KolonneMitglied:
            return Treffer(
                [
                    m
                    for m in self.mitglieder
                    if m.kolonne_id == werte["kolonne_id_1"] and m.user_id == werte["user_id_1"]
                ]
            )
        if tabelle is Mitarbeiter and "email_1" in werte:
            return Treffer([m for m in self.mitarbeiter if m.email == werte["email_1"]])
        raise AssertionError(f"ungeahnte Abfrage: {stmt}")

    def add(self, zeile):
        self.hinzugefuegt.append(zeile)

    async def flush(self):
        for zeile in self.hinzugefuegt:
            # the database assigns the id when the row is written
            if getattr(zeile, "id", None) is None:
                zeile.id = uuid.uuid4()
            # the foreign key is global: it knows ids, not tenants
            kolonne_id = getattr(zeile, "kolonne_id", None)
            if kolonne_id is not None and kolonne_id not in (k.id for k in self.kolonnen):
                raise ForeignKeyViolationError("mitarbeiter.kolonne_id")

    async def commit(self):
        self.commits += 1


def _kolonne(mandant=MANDANT, kennung=None):
    return SimpleNamespace(
        id=kennung or uuid.uuid4(), tenant_id=mandant, kolonnenfuehrer_id=None
    )


def _mitglied(kolonne, person, ist_haupt=True):
    return SimpleNamespace(
        id=uuid.uuid4(),
        tenant_id=MANDANT,
        kolonne_id=kolonne.id,
        user_id=person.id,
        rolle="mitglied",
        ist_haupt=ist_haupt,
    )


async def _anlegen(db, kolonne_id):
    """POST /mitarbeiter as admin, without the audit writes."""
    admin = SimpleNamespace(
        user_id=uuid.uuid4(), mitarbeiter=SimpleNamespace(rolle="admin", is_active=True)
    )
    with (
        patch.object(mitarbeiter_mod.AuditRepo, "log", new=AsyncMock()),
        patch.object(mitarbeiter_mod, "record_change_history", new=AsyncMock()),
    ):
        return await mitarbeiter_mod.create_mitarbeiter(
            Request(
                {
                    "type": "http",
                    "method": "POST",
                    "path": "/api/v1/mitarbeiter",
                    "headers": [],
                    "client": ("127.0.0.1", 12345),
                }
            ),
            mitarbeiter_mod.MitarbeiterCreateRequest(
                vorname="Nora",
                nachname="Neu",
                email="nora.neu@testbetrieb.de",
                password="Gate-S-235-gutes-Passwort",
                kolonne_id=kolonne_id,
            ),
            admin,
            MANDANT,
            db,
        )


@pytest.mark.parametrize(
    "kennung", [uuid.uuid4(), NIL, FREMD], ids=["unbekannt", "nil", "fremd"]
)
async def test_anlage_422_vor_der_zeile(kennung):
    # the foreign crew exists, so the foreign key would let its id through
    fremde = [_kolonne(MANDANT_FREMD, kennung=FREMD)] if kennung == FREMD else []
    db = KolonneDb(kolonnen=fremde)

    with pytest.raises(HTTPException) as fehler:
        await _anlegen(db, kennung)

    assert fehler.value.status_code == 422
    assert fehler.value.detail == MELDUNG
    assert db.hinzugefuegt == []


async def test_anlage_mit_eigener_kolonne():
    kolonne = _kolonne()
    db = KolonneDb(kolonnen=[kolonne])

    antwort = await _anlegen(db, kolonne.id)

    assert antwort.kolonne_id == kolonne.id
    # with the first crew comes its main membership
    (mitglied,) = [zeile for zeile in db.hinzugefuegt if type(zeile) is KolonneMitglied]
    assert (mitglied.kolonne_id, mitglied.user_id, mitglied.ist_haupt) == (
        kolonne.id,
        antwort.id,
        True,
    )
    assert db.commits == 1


def _person(alte_kolonne=None):
    return SimpleNamespace(id=uuid.uuid4(), kolonne_id=alte_kolonne, rolle="mitarbeiter")


async def _sync(db, person, ziel):
    """The sync with the repo method as a stand-in: it reports the call and
    ends the main membership, as the real one does."""
    async def _beenden(*, tenant_id, mitarbeiter):
        db.mitglieder = [
            m for m in db.mitglieder if not (m.user_id == mitarbeiter.id and m.ist_haupt)
        ]
        mitarbeiter.kolonne_id = None

    aufheben = AsyncMock(side_effect=_beenden)
    with patch.object(KolonneRepo, "haupt_kolonne_aufheben", new=aufheben):
        await sync_kolonne_membership(
            db, tenant_id=MANDANT, mitarbeiter=person, target_kolonne_id=ziel
        )
    return aufheben


async def test_wechsel_beendet_alte_kolonne():
    alte, neue = _kolonne(), _kolonne()
    person = _person(alte.id)
    db = KolonneDb(kolonnen=[alte, neue], mitglieder=[_mitglied(alte, person)])

    aufheben = await _sync(db, person, neue.id)

    aufheben.assert_awaited_once()
    assert person.kolonne_id == neue.id
    (zeile,) = db.hinzugefuegt
    assert (zeile.kolonne_id, zeile.user_id, zeile.ist_haupt) == (neue.id, person.id, True)


async def test_gleiche_kolonne_laesst_die_mitgliedschaft():
    kolonne = _kolonne()
    person = _person(kolonne.id)
    db = KolonneDb(kolonnen=[kolonne], mitglieder=[_mitglied(kolonne, person)])

    aufheben = await _sync(db, person, kolonne.id)

    aufheben.assert_not_called()
    assert db.hinzugefuegt == []


@pytest.mark.parametrize("ziel", [uuid.uuid4(), NIL, FREMD], ids=["unbekannt", "nil", "fremd"])
async def test_abgewiesen_laesst_alte_kolonne(ziel):
    alte = _kolonne()
    person = _person(alte.id)
    db = KolonneDb(
        kolonnen=[alte, _kolonne(MANDANT_FREMD, kennung=FREMD)],
        mitglieder=[_mitglied(alte, person)],
    )

    with pytest.raises(HTTPException) as fehler:
        await _sync(db, person, ziel)

    assert fehler.value.status_code == 422
    assert fehler.value.detail == MELDUNG
    assert person.kolonne_id == alte.id
    assert [m.kolonne_id for m in db.mitglieder] == [alte.id]
    assert db.hinzugefuegt == []
