"""Unit-Tests fuer den Wunschbericht-Service: Abfrageaufbau, Mandant, Formatierung."""
from datetime import date
from uuid import uuid4

import pytest
from sqlalchemy.dialects.postgresql import asyncpg as asyncpg_dialect

from app.schemas.wunschbericht import WunschberichtFilter, WunschberichtSpec
from app.services.wunschbericht_filter import WunschberichtFehler
from app.services.wunschbericht_service import lade_zeilen, wunschbericht

TENANT = uuid4()
VON, BIS = date(2026, 3, 1), date(2026, 3, 31)
ZEILE = ("Ana Archer", date(2026, 3, 14))


class _Db:
    """Faengt das Statement ein und liefert vorgegebene Zeilen."""

    def __init__(self, zeilen=()):
        self.zeilen = list(zeilen)
        self.stmts = []

    async def execute(self, stmt):
        self.stmts.append(stmt)
        return self

    def all(self):
        return list(self.zeilen)


def _spec(**kwargs):
    return WunschberichtSpec(**{"spalten": ["mitarbeiter", "tag"], "von": VON, "bis": BIS, **kwargs})


def _sql(stmt) -> str:
    return " ".join(str(stmt.compile(dialect=asyncpg_dialect.dialect())).split())


async def test_buchungen_sind_auf_den_mandanten_begrenzt():
    db = _Db()

    await lade_zeilen(
        db,
        tenant_id=TENANT,
        spec=_spec(spalten=["mitarbeiter", "auftrag", "kolonne", "leistung", "dauer_stunden"]),
    )

    sql = _sql(db.stmts[0])
    # Mandant auf der Basistabelle und in jedem Join
    assert "WHERE zeiteintrag_leistungen.tenant_id = " in sql
    for tabelle in ("mitarbeiter", "auftraege", "kolonnen", "auftrag_leistungen"):
        assert f"{tabelle}.tenant_id = zeiteintrag_leistungen.tenant_id" in sql
    assert "LEFT OUTER JOIN" in sql and "INNER JOIN" not in sql
    assert "zeiteintrag_leistungen.start_zeit >= " in sql
    assert "ORDER BY zeiteintrag_leistungen.start_zeit, zeiteintrag_leistungen.id" in sql
    werte = list(db.stmts[0].compile().params.values())
    assert TENANT in werte and 5001 in werte


async def test_stempelungen_lesen_andere_tabelle_ohne_leistungen():
    db = _Db()

    await lade_zeilen(db, tenant_id=TENANT, spec=_spec(quelle="stempelungen"))

    sql = _sql(db.stmts[0])
    assert "FROM zeiteintrag LEFT OUTER JOIN mitarbeiter" in sql
    assert "zeiteintrag.timestamp >=" in sql and "zeiteintrag.timestamp <=" in sql
    assert "auftrag_leistungen" not in sql
    assert "ORDER BY zeiteintrag.timestamp, zeiteintrag.id" in sql


async def test_gruppiert_nach_identitaet_sortiert_nach_anzeige():
    db = _Db()
    spec = _spec(
        spalten=["mitarbeiter", "auftrag", "summe_stunden"],
        gruppiere_nach=["auftrag", "mitarbeiter"],
        filter=[WunschberichtFilter(spalte="storniert", operator="eq", wert=False)],
    )

    await lade_zeilen(db, tenant_id=TENANT, spec=spec)

    stmt = db.stmts[0]
    sql = _sql(stmt)
    # identitaet (Auftrags- und Personenkennung) und Anzeige je Gruppe, Spalten der inneren Abfrage
    assert (
        "GROUP BY anon_1.schluessel__auftrag, anon_1.auftrag, "
        "anon_1.schluessel__mitarbeiter, anon_1.mitarbeiter" in sql
    )
    assert "ORDER BY anon_1.auftrag, anon_1.mitarbeiter" in sql
    assert "sum(anon_1.eingang__summe_stunden)" in sql
    # Filter und Mandant bleiben bei den Zeilen, vor der Gruppierung
    assert "is_storniert = " in sql and False in stmt.compile().params.values()


async def test_kalenderspalten_gruppieren_ohne_doppelten_ausdruck():
    """Gebundene Literale machen gleiche Ausdruecke in SELECT und GROUP BY
    fuer PostgreSQL verschieden; jeder Ausdruck steht darum genau einmal."""
    db = _Db()
    spec = _spec(spalten=["monat", "woche", "jahr", "anzahl"], gruppiere_nach=["monat", "woche", "jahr"])

    await lade_zeilen(db, tenant_id=TENANT, spec=spec)

    sql = _sql(db.stmts[0])
    assert sql.count("substr(") == 1
    assert sql.count("week FROM") == 1
    assert sql.count("year FROM") == 1
    assert "GROUP BY anon_1.monat, anon_1.woche, anon_1.jahr" in sql
    assert "SELECT anon_1.monat, anon_1.woche, anon_1.jahr, count(*) AS anzahl" in sql


async def test_antwort_ist_formatiert():
    db = _Db([ZEILE, (None, None)])

    antwort = await wunschbericht(db, tenant_id=TENANT, spec=_spec(gruppiere_nach=["mitarbeiter", "tag"]))

    assert antwort.spalten == ["Mitarbeiter", "Tag"]
    assert antwort.zeilen == [["Ana Archer", "14.03.2026"], [None, None]]
    assert antwort.zeilen_anzahl == 2
    assert antwort.zeitraum == "01.03.2026 – 31.03.2026"
    assert antwort.gruppiert_nach == ["Mitarbeiter", "Tag"]


async def test_zeilenlimit():
    voll = _Db([ZEILE] * 5000)
    assert len((await lade_zeilen(voll, tenant_id=TENANT, spec=_spec()))[1]) == 5000

    with pytest.raises(WunschberichtFehler, match="mehr als 5000 Zeilen"):
        await lade_zeilen(_Db([ZEILE] * 5001), tenant_id=TENANT, spec=_spec())
