"""Unit-Tests zum Kolonnenkreis von Kollisionspruefung und Matrix (GitHub #216).

Die Matrix las die Kolonne nur aus der Alt-Spalte mitarbeiter.kolonne_id, die
Kollisionsprüfung nur aus kolonne_mitglied. Jetzt lesen beide
KolonneRepo.kolonnenkreis_im_zeitraum. Hier ist das Zusammenspiel von Prüfung
und Matrix über dem Kreis geprüft, ohne Datenbank (Kreis-Doppel aus
urlaubskonto_kreis_fixtures); die Abfrage selbst liegt in
test_kolonne_repo_kreis.py, der Ablauf über echte Routen und PostgreSQL in
tests/integration/test_urlaubskonten_kolonnenkreis.py.
"""
import operator
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import pytest
from sqlalchemy.sql import operators
from sqlalchemy.sql.elements import (
    AsBoolean,
    BooleanClauseList,
    False_,
    Grouping,
    True_,
)

from app.models.antrag import Antrag
from app.services import urlaubskonto_matrix_service as matrix_svc
from app.services import urlaubskonto_service as uks
from tests.unit.urlaubskonto_kreis_fixtures import (
    ADMIN,
    ANTON,
    BERTA,
    BIS,
    LOTTE,
    NORA,
    NORD,
    OLAF,
    PAULA,
    SUED,
    TENANT,
    VERA,
    VON,
    Ergebnis,
    kreis_repo,
    person,
)

# Kolonne Sued: nur Mitgliedschaften, die Alt-Spalte der Stämme bleibt leer
# (das Szenario des Tickets). Lotte steht nur in der Alt-Spalte, Berta und Nora
# zusätzlich in Kolonne Nord (bei Nora die Haupt-Kolonne), Olaf in keiner.
KREIS = {
    PAULA: {SUED},
    ANTON: {SUED},
    BERTA: {SUED, NORD},
    VERA: {SUED},
    NORA: {SUED, NORD},
    LOTTE: {NORD},
}
KOLONNEN = [
    # Fuehrer unter dem Namens-Schluessel der Spalte (die Spalte traegt den Umlaut)
    SimpleNamespace(
        id=NORD, tenant_id=TENANT, name="Kolonne Nord", is_active=True, kolonnenführer_id=None
    ),
    SimpleNamespace(
        id=SUED, tenant_id=TENANT, name="Kolonne Sued", is_active=True, kolonnenführer_id=None
    ),
]


# in der Reihenfolge, die die Matrix bestellt (Name)
MITARBEITER = [
    person(ANTON, "Anton Abwesend"),
    person(BERTA, "Berta Beurlaubt"),
    person(LOTTE, "Lotte Legacies", kolonne_id=NORD),
    person(NORA, "Nora Neben", kolonne_id=NORD),
    person(OLAF, "Olaf Ohne"),
    person(PAULA, "Paula Prüferin"),
    person(VERA, "Vera Vertretung"),
]
KONTEN = [SimpleNamespace(user_id=PAULA, tenant_id=TENANT, jahr=2026, vertreter_id=VERA)]


def _urlaub(user_id: UUID, von: date, bis: date) -> Antrag:
    return Antrag(
        tenant_id=TENANT,
        user_id=user_id,
        typ="urlaub",
        von_datum=von,
        bis_datum=bis,
        status="genehmigt",
    )


ANTRAEGE = [
    _urlaub(BERTA, date(2026, 12, 14), date(2026, 12, 15)),
    _urlaub(ANTON, date(2026, 12, 15), date(2026, 12, 16)),
    _urlaub(LOTTE, date(2026, 12, 15), date(2026, 12, 16)),
    _urlaub(NORA, date(2026, 12, 15), date(2026, 12, 16)),
    _urlaub(VERA, date(2026, 12, 16), date(2026, 12, 18)),
]


_VERGLEICHE = {
    operators.eq: operator.eq,
    operators.ne: operator.ne,
    operators.le: operator.le,
    operators.ge: operator.ge,
    operators.in_op: lambda wert, menge: wert in menge,
}


def _trifft(kriterium, zeile) -> bool:
    """Wertet eine WHERE-Klausel gegen eine Zeile aus (=, !=, <=, >=, IN, AND, OR):
    wer in der Matrix sichtbar ist, entscheidet allein diese Klausel."""
    # ein OR innerhalb eines AND kommt geklammert, ein alleiniges false() verpackt
    if isinstance(kriterium, (AsBoolean, Grouping)):
        kriterium = kriterium.element
    if isinstance(kriterium, (True_, False_)):
        return isinstance(kriterium, True_)
    if isinstance(kriterium, BooleanClauseList):
        werte = [_trifft(k, zeile) for k in kriterium.clauses]
        return any(werte) if kriterium.operator is operators.or_ else all(werte)
    rechts = kriterium.right
    # spalte == True (is_active) bringt die Konstante ohne .value
    if isinstance(rechts, (True_, False_)):
        wert = isinstance(rechts, True_)
    else:
        wert = rechts.value
    return _VERGLEICHE[kriterium.operator](getattr(zeile, kriterium.left.key), wert)


class _Db:
    """Session-Doppel für Prüfung und Matrix: beantwortet die Statements der
    Services mit den Tabellen oben, die WHERE-Klausel ausgewertet."""

    def __init__(self):
        self.abfragen = []

    async def execute(self, stmt):
        s = str(stmt)
        self.abfragen.append(s)
        where = stmt.whereclause
        kriterien = () if where is None else getattr(where, "clauses", None) or (where,)

        def treffer(zeilen):
            return [z for z in zeilen if all(_trifft(k, z) for k in kriterien)]

        if s.startswith("SELECT mitarbeiter.id, mitarbeiter.name"):
            return Ergebnis(paare=[(m.id, m.name) for m in treffer(MITARBEITER)])
        if s.startswith("SELECT kolonnen.id \nFROM kolonnen"):
            # Fuehrer-Abfrage: nur die IDs
            return Ergebnis(zeilen=[k.id for k in treffer(KOLONNEN)])
        if s.startswith("SELECT kolonnen.id,"):
            return Ergebnis(zeilen=treffer(KOLONNEN))
        if s.startswith("SELECT mitarbeiter"):
            return Ergebnis(zeilen=treffer(MITARBEITER))
        if s.startswith("SELECT urlaubskonten"):
            return Ergebnis(zeilen=treffer(KONTEN))
        if s.startswith("SELECT antrag"):
            return Ergebnis(zeilen=treffer(ANTRAEGE))
        return Ergebnis()


def _token(user_id: UUID, rolle: str = "mitarbeiter") -> SimpleNamespace:
    return SimpleNamespace(
        user_id=user_id,
        tenant_id=TENANT,
        role=rolle,
        mitarbeiter=SimpleNamespace(
            id=user_id, tenant_id=TENANT, rolle=rolle, abteilung=None, kolonne_id=None, is_active=True
        ),
    )


async def _pruefung(db, user_id: UUID = PAULA) -> list:
    with patch.object(uks, "KolonneRepo", kreis_repo(KREIS)):
        return await uks.kollisionen_pruefen(db, TENANT, user_id, VON, BIS)


async def _matrix(db, user_id: UUID = PAULA, rolle: str = "mitarbeiter", **params) -> dict:
    with patch.object(matrix_svc, "KolonneRepo", kreis_repo(KREIS)), patch.object(
        matrix_svc,
        "ArbeitszeitkalenderRepo",
        lambda _db: SimpleNamespace(list_feiertage=AsyncMock(return_value=[])),
    ), patch.object(matrix_svc, "betriebsferien_lesen", AsyncMock(return_value=[])), patch.object(
        matrix_svc, "konten_staende_batch", AsyncMock(return_value={})
    ):
        return await matrix_svc.lade_abwesenheits_matrix(
            db, tenant_id=TENANT, current_user=_token(user_id, rolle), von=VON, bis=BIS, **params
        )


def _kollisionen(daten: dict) -> list:
    return [
        (k["datum"], k["kolonne_name"], sorted(k["mitarbeiter_namen"])) for k in daten["kollisionen"]
    ]


# --- kollisionen_pruefen ---------------------------------------------------


@pytest.mark.asyncio
async def test_pruefung_zaehlt_die_kollegen_der_hauptkolonne_aus_der_altspalte():
    kollisionen = await _pruefung(_Db(), user_id=LOTTE)

    assert [(k["name"], k["von_datum"], k["bis_datum"]) for k in kollisionen] == [
        ("Berta Beurlaubt", date(2026, 12, 14), date(2026, 12, 15)),
        ("Nora Neben", date(2026, 12, 15), date(2026, 12, 16)),
    ]


@pytest.mark.asyncio
async def test_pruefung_markiert_die_vertreterin():
    kollisionen = await _pruefung(_Db())

    assert [(k["name"], k["ist_vertreter"]) for k in kollisionen] == [
        ("Vera Vertretung", True),
        ("Berta Beurlaubt", False),
        ("Anton Abwesend", False),
        # Neben-Kolonne ohne Alt-Spalte: vorher fand sie nur die Pruefung, die Matrix verpasste sie
        ("Nora Neben", False),
    ]


@pytest.mark.asyncio
async def test_pruefung_liest_den_kreis_im_geprueften_zeitraum():
    kreis = AsyncMock(side_effect=[{PAULA: {SUED}}, {PAULA: {SUED}, ANTON: {SUED}}])
    db = _Db()

    with patch.object(uks, "KolonneRepo", lambda _db: SimpleNamespace(kolonnenkreis_im_zeitraum=kreis)):
        await uks.kollisionen_pruefen(db, TENANT, PAULA, VON, BIS)

    assert [call.kwargs for call in kreis.await_args_list] == [
        {"tenant_id": TENANT, "von": VON, "bis": BIS, "user_ids": [PAULA]},
        {"tenant_id": TENANT, "von": VON, "bis": BIS, "kolonne_ids": [SUED]},
    ]


@pytest.mark.asyncio
async def test_ohne_kolonne_liest_nur_das_konto():
    kreis = AsyncMock(return_value={})
    db = _Db()

    with patch.object(uks, "KolonneRepo", lambda _db: SimpleNamespace(kolonnenkreis_im_zeitraum=kreis)):
        kollisionen = await uks.kollisionen_pruefen(db, TENANT, OLAF, VON, BIS)

    assert kollisionen == []
    assert kreis.await_count == 1
    # Ohne Kolonne bleibt nur das Konto des Antragstellers (Vertreter, #215).
    assert len(db.abfragen) == 1 and db.abfragen[0].startswith("SELECT urlaubskonten")


# --- Abwesenheitsmatrix ----------------------------------------------------


@pytest.mark.asyncio
async def test_matrix_und_pruefung_nennen_dieselben_kollegen():
    daten = await _matrix(_Db())
    pruefung = await _pruefung(_Db())

    assert {z["name"] for z in daten["zeilen"]} == {
        "Paula Prüferin", "Anton Abwesend", "Berta Beurlaubt", "Nora Neben", "Vera Vertretung",
    }
    assert {z["user_id"] for z in daten["zeilen"]} == {PAULA} | {
        UUID(k["user_id"]) for k in pruefung
    }
    assert _kollisionen(daten) == [
        (date(2026, 12, 15), "Kolonne Sued", ["Anton Abwesend", "Berta Beurlaubt", "Nora Neben"]),
        (date(2026, 12, 16), "Kolonne Sued", ["Anton Abwesend", "Nora Neben", "Vera Vertretung"]),
    ]
    # Etikett ohne Haupt-Kolonne: die Kolonne des Zeitraums statt "ohne Kolonne";
    # Kolonne Nord geht Paula nichts an, obwohl Berta und Nora dort fehlen - auch
    # nicht als kolonne_id, obwohl Noras Haupt-Kolonne dort steht
    assert {z["kolonne_name"] for z in daten["zeilen"]} == {"Kolonne Sued"}
    assert {z["kolonne_id"] for z in daten["zeilen"]} == {None}
    assert daten["kolonnen"] == [{"id": str(SUED), "name": "Kolonne Sued"}]


@pytest.mark.asyncio
async def test_kolonnenfilter_der_admin_folgt_dem_kreis():
    daten = await _matrix(_Db(), user_id=ADMIN, rolle="admin", kolonne_id=SUED)

    assert daten["total_zeilen"] == 5
    assert [z["name"] for z in daten["zeilen"]] == [
        "Anton Abwesend", "Berta Beurlaubt", "Nora Neben", "Paula Prüferin", "Vera Vertretung",
    ]
    # mit Filter nur die Kollisionen dieser Kolonne: Berta und Nora fehlen am 15.12.
    # auch in Kolonne Nord, die Admin hat aber Sued gewaehlt
    assert _kollisionen(daten) == [
        (date(2026, 12, 15), "Kolonne Sued", ["Anton Abwesend", "Berta Beurlaubt", "Nora Neben"]),
        (date(2026, 12, 16), "Kolonne Sued", ["Anton Abwesend", "Nora Neben", "Vera Vertretung"]),
    ]
    # eine Kolonne ohne Mitglieder im Zeitraum: leer, kein Fehler
    leer = await _matrix(_Db(), user_id=ADMIN, rolle="admin", kolonne_id=uuid4())
    assert leer["zeilen"] == [] and leer["total_zeilen"] == 0


@pytest.mark.asyncio
async def test_matrix_gruppiert_jede_kolonne_und_betitelt_die_hauptkolonne():
    daten = await _matrix(_Db(), user_id=ADMIN, rolle="admin")

    assert _kollisionen(daten) == [
        (date(2026, 12, 15), "Kolonne Nord", ["Berta Beurlaubt", "Lotte Legacies", "Nora Neben"]),
        (date(2026, 12, 15), "Kolonne Sued", ["Anton Abwesend", "Berta Beurlaubt", "Nora Neben"]),
        (date(2026, 12, 16), "Kolonne Nord", ["Lotte Legacies", "Nora Neben"]),
        (date(2026, 12, 16), "Kolonne Sued", ["Anton Abwesend", "Nora Neben", "Vera Vertretung"]),
    ]
    assert {z["name"]: z["kolonne_name"] for z in daten["zeilen"]} == {
        "Anton Abwesend": "Kolonne Sued",
        "Berta Beurlaubt": "Kolonne Nord, Kolonne Sued",
        "Lotte Legacies": "Kolonne Nord",
        "Nora Neben": "Kolonne Nord",
        "Olaf Ohne": None,
        "Paula Prüferin": "Kolonne Sued",
        "Vera Vertretung": "Kolonne Sued",
    }
    # fuer die Admin bleibt kolonne_id die Haupt-Kolonne
    assert {z["name"]: z["kolonne_id"] for z in daten["zeilen"]} == {
        "Anton Abwesend": None,
        "Berta Beurlaubt": None,
        "Lotte Legacies": NORD,
        "Nora Neben": NORD,
        "Olaf Ohne": None,
        "Paula Prüferin": None,
        "Vera Vertretung": None,
    }


@pytest.mark.asyncio
async def test_mitarbeiterin_bekommt_die_fremde_kolonne_nicht():
    with pytest.raises(PermissionError):
        await _matrix(_Db(), kolonne_id=NORD)


@pytest.mark.asyncio
async def test_fuehrer_sieht_seine_kolonne_ohne_mitglied(monkeypatch):
    """Kolonnenfuehrer, der selbst weder Mitglied noch Haupt-Kolonne hat: Die
    Kolonne gehoert ihm trotzdem (kolonnenfuehrer_id)."""
    monkeypatch.setattr(KOLONNEN[0], "kolonnenführer_id", PAULA)
    # wie load_scoped_user_ids den Scope eines Fuehrers bestimmt: die Mitglieder
    # der Kolonne, die er fuehrt
    mitglieder = {m.id for m in MITARBEITER if NORD in KREIS.get(m.id, ())}
    with patch.object(matrix_svc, "load_scoped_user_ids", AsyncMock(return_value=mitglieder)):
        daten = await _matrix(_Db(), user_id=PAULA, rolle="kolonnenführer", kolonne_id=NORD)

    assert daten["total_zeilen"] == 3
    assert [z["name"] for z in daten["zeilen"]] == [
        "Berta Beurlaubt", "Lotte Legacies", "Nora Neben",
    ]
