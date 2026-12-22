"""Unit-Tests der Team-Kollisionspruefung ohne Datenbank (Issues #119, #214, #215, #216).

Die Namens-Query wird gegen mitarbeiter-Zeilen zweier Mandanten gefiltert
(#119), und der Vertreter aus dem Urlaubskonto gehoert zur Pruefung, auch
ohne Kolonne-Mitgliedschaft (#215). Seit #216 liefert der Kolonnenkreis die
fremde Person nicht mehr (tests/integration/test_urlaubskonten_kollision.py);
der Kreis ist hier dennoch mit ihr nachgebildet, damit die Namens-Query als
zweite Sicherung geprueft bleibt - und ohne Stammsatz im eigenen Mandanten
steht der Grund statt der Kennung in der Liste (#214). Der Ablauf ueber die
echten Routen liegt in tests/integration/test_urlaubskonten_kollision.py.
"""
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import UUID

import pytest

from app.models.mitarbeiter import Mitarbeiter
from app.models.urlaubskonto import Urlaubskonto
from app.services import urlaubskonto_service as uks
from tests.unit.urlaubskonto_kreis_fixtures import kreis_repo

TENANT_ID = UUID("87654321-4321-4321-4321-210987654321")
FREMD_TENANT_ID = UUID("22222222-2222-2222-2222-222222222222")
USER_ID = UUID("12345678-1234-1234-1234-123456789012")
KOLONNE_ID = UUID("aaaaaaaa-0000-4000-8000-000000000001")
KOLLEGE_ID = UUID("aaaaaaaa-0000-4000-8000-000000000002")
FREMDER_ID = UUID("aaaaaaaa-0000-4000-8000-000000000003")
VERTRETERIN_ID = UUID("aaaaaaaa-0000-4000-8000-000000000004")

# The other tenant's person is a member of the own Kolonne: the schema
# does not bind kolonne_mitglied.user_id to the tenant.
MITARBEITER = [
    {"id": USER_ID, "tenant_id": TENANT_ID, "name": "Antragsteller"},
    {"id": KOLLEGE_ID, "tenant_id": TENANT_ID, "name": "Kollege Heim"},
    {"id": FREMDER_ID, "tenant_id": FREMD_TENANT_ID, "name": "Fremdname Gast"},
]
KREIS = {user_id: {KOLONNE_ID} for user_id in (USER_ID, KOLLEGE_ID, FREMDER_ID)}
# Erika Vertretung is the account's deputy and not a member of the Kolonne.
VERTRETERIN = {"id": VERTRETERIN_ID, "tenant_id": TENANT_ID, "name": "Erika Vertretung"}
ANTRAEGE = [
    SimpleNamespace(user_id=KOLLEGE_ID, typ="urlaub", von_datum=date(2026, 7, 8), bis_datum=date(2026, 7, 9)),
    SimpleNamespace(user_id=FREMDER_ID, typ="urlaub", von_datum=date(2026, 7, 8), bis_datum=date(2026, 7, 10)),
]
ALLE_ANTRAEGE = ANTRAEGE + [
    SimpleNamespace(user_id=VERTRETERIN_ID, typ="urlaub", von_datum=date(2026, 7, 9), bis_datum=date(2026, 7, 10)),
    SimpleNamespace(user_id=USER_ID, typ="urlaub", von_datum=date(2026, 7, 6), bis_datum=date(2026, 7, 10)),
]
ZEITRAUM = (date(2026, 7, 6), date(2026, 7, 10))

# Kollege Heim belongs to the own tenant. The other tenant's person gets no
# name from this tenant: the entry names the reason, not her id.
NAME_OHNE_STAMMSATZ = "Person nicht im Mandant"


class _Result:
    def __init__(self, zeilen: list):
        self._zeilen = zeilen

    def scalars(self) -> "_Result":
        return self

    def all(self) -> list:
        return self._zeilen

    def scalar_one_or_none(self):
        return self._zeilen[0] if self._zeilen else None


class _KollisionsDb:
    """Fake-Session fuer kollisionen_pruefen: das Urlaubskonto des Antragstellers
    mit Vertreterin (vertreter_id) und die Namens-Query, gegen die
    mitarbeiter-Zeilen aller Mandanten. Den Kolonnenkreis liefert das
    Kreis-Doppel (kreis_repo), nicht die Session."""

    def __init__(self, mitarbeiter: list, *, vertreter_id: UUID = None):
        self._mitarbeiter = mitarbeiter
        self._vertreter_id = vertreter_id
        self.namen_stmt = None

    async def execute(self, stmt):
        tabelle = stmt.column_descriptions[0]["entity"]
        if tabelle is Urlaubskonto:
            if not self._vertreter_id:
                return _Result([])
            return _Result([SimpleNamespace(vertreter_id=self._vertreter_id)])
        if tabelle is Mitarbeiter:
            self.namen_stmt = stmt
            return _Result(self._gefiltert(stmt))
        return _Result([])

    def _gefiltert(self, stmt) -> list:
        zeilen = self._mitarbeiter
        # several criteria arrive as an and_-list, a single one as itself
        kriterien = getattr(stmt.whereclause, "clauses", None) or [stmt.whereclause]
        for kriterium in kriterien:
            spalte, wert = kriterium.left.key, kriterium.right.value
            if isinstance(wert, (set, frozenset, list, tuple)):
                zeilen = [z for z in zeilen if z[spalte] in wert]
            else:
                zeilen = [z for z in zeilen if z[spalte] == wert]
        return [(z["id"], z["name"]) for z in zeilen]


def _abwesenheiten(_db, _tenant_id, _von, _bis, user_ids):
    """Doppel der Abwesenheits-Query: nur Antraege der angefragten Personen."""
    return [a for a in ALLE_ANTRAEGE if a.user_id in user_ids]


async def _pruefen(db) -> list:
    with patch.object(uks, "KolonneRepo", kreis_repo(KREIS)), patch.object(
        uks, "genehmigte_urlaubs_antraege_im_zeitraum", new=AsyncMock(return_value=ANTRAEGE)
    ):
        return await uks.kollisionen_pruefen(db, TENANT_ID, USER_ID, *ZEITRAUM)


@pytest.mark.asyncio
async def test_fremdname_wird_nicht_aufgeloest():
    db = _KollisionsDb(MITARBEITER)

    kollisionen = await _pruefen(db)

    assert "mitarbeiter.tenant_id =" in str(db.namen_stmt.compile())
    assert {k["user_id"]: k["name"] for k in kollisionen} == {
        str(KOLLEGE_ID): "Kollege Heim",
        str(FREMDER_ID): NAME_OHNE_STAMMSATZ,
    }


@pytest.mark.asyncio
async def test_kennung_erscheint_nicht_als_name():
    """/urlaubskonto and the approval panel print the name in bold (#214)."""
    kollisionen = await _pruefen(_KollisionsDb(MITARBEITER))

    fremd = next(k for k in kollisionen if k["user_id"] == str(FREMDER_ID))
    assert fremd["name"] == NAME_OHNE_STAMMSATZ
    # The absence still occupies the Kolonne: the entry stays, the identity does not.
    assert len(kollisionen) == 2
    assert "Fremdname Gast" not in [k["name"] for k in kollisionen]


@pytest.mark.asyncio
async def test_vertreter_ausserhalb_der_kolonne():
    """#215: die Vertreterin steht nicht in der Kolonne und gehoert trotzdem dazu."""
    db = _KollisionsDb(MITARBEITER + [VERTRETERIN], vertreter_id=VERTRETERIN_ID)
    with patch.object(uks, "KolonneRepo", kreis_repo(KREIS)), patch.object(
        uks, "genehmigte_urlaubs_antraege_im_zeitraum", new=AsyncMock(side_effect=_abwesenheiten)
    ) as abwesenheiten:
        kollisionen = await uks.kollisionen_pruefen(db, TENANT_ID, USER_ID, *ZEITRAUM)

    assert abwesenheiten.await_args.kwargs["user_ids"] == sorted(
        [KOLLEGE_ID, FREMDER_ID, VERTRETERIN_ID]
    )
    assert [(k["name"], k["ist_vertreter"]) for k in kollisionen] == [
        ("Erika Vertretung", True),
        ("Kollege Heim", False),
        (NAME_OHNE_STAMMSATZ, False),
    ]


@pytest.mark.asyncio
async def test_vertreter_ohne_eigene_kolonne():
    """#215: ohne Kolonne blieb frueher alles leer - die Vertreterin zaehlt trotzdem."""
    db = _KollisionsDb([VERTRETERIN], vertreter_id=VERTRETERIN_ID)
    with patch.object(uks, "KolonneRepo", kreis_repo({})), patch.object(
        uks, "genehmigte_urlaubs_antraege_im_zeitraum", new=AsyncMock(side_effect=_abwesenheiten)
    ) as abwesenheiten:
        kollisionen = await uks.kollisionen_pruefen(db, TENANT_ID, USER_ID, *ZEITRAUM)

    assert abwesenheiten.await_args.kwargs["user_ids"] == [VERTRETERIN_ID]
    assert [(k["name"], k["ist_vertreter"]) for k in kollisionen] == [("Erika Vertretung", True)]


@pytest.mark.asyncio
async def test_eigene_person_als_vertreter():
    """Altdaten mit Vertreter = Person selbst: der eigene Urlaub bleibt draussen."""
    db = _KollisionsDb(MITARBEITER, vertreter_id=USER_ID)
    with patch.object(uks, "KolonneRepo", kreis_repo(KREIS)), patch.object(
        uks, "genehmigte_urlaubs_antraege_im_zeitraum", new=AsyncMock(side_effect=_abwesenheiten)
    ) as abwesenheiten:
        kollisionen = await uks.kollisionen_pruefen(db, TENANT_ID, USER_ID, *ZEITRAUM)

    assert abwesenheiten.await_args.kwargs["user_ids"] == sorted([KOLLEGE_ID, FREMDER_ID])
    assert [(k["name"], k["ist_vertreter"]) for k in kollisionen] == [
        ("Kollege Heim", False),
        (NAME_OHNE_STAMMSATZ, False),
    ]
