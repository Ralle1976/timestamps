"""Unit-Tests fuer das Planungstafel-Repo: Abfrageaufbau ohne Datenbank."""
from datetime import date
from decimal import Decimal
from uuid import uuid4

from sqlalchemy.dialects.postgresql import asyncpg as asyncpg_dialect

from app.repositories.planungstafel_repo import PlanungstafelRepo

TENANT = uuid4()
MITARBEITER = uuid4()
VON, BIS = date(2026, 12, 7), date(2026, 12, 11)
A1, A2 = uuid4(), uuid4()


class _Session:
    """Faengt das Statement ein und liefert vorgegebene Zeilen."""

    def __init__(self, zeilen=()):
        self.zeilen = list(zeilen)
        self.stmts = []

    async def execute(self, stmt):
        self.stmts.append(stmt)
        return self

    def all(self):
        return list(self.zeilen)

    def scalars(self):
        return self

    def scalar_one_or_none(self):
        return self.zeilen[0] if self.zeilen else None


def _sql(stmt) -> str:
    return " ".join(str(stmt.compile(dialect=asyncpg_dialect.dialect())).split())


def _bindwerte(stmt):
    """Alle Bind-Werte, auch die Liste einer expandierenden IN-Klausel."""
    werte = []
    for wert in stmt.compile().params.values():
        if isinstance(wert, (list, tuple)):
            werte.extend(v for e in wert for v in (e if isinstance(e, (list, tuple)) else (e,)))
        else:
            werte.append(wert)
    return werte


async def test_abwesenheit_statusmenge_genehmigt_und_angezeigt():
    """Alle drei Abwesenheits-Abfragen teilen eine Status-Menge: eine nur
    angezeigte Krankmeldung zaehlt mit (§ 5 EFZG) - Board, Sick-Guard und
    Batch-Zuweisung."""
    db = _Session()
    repo = PlanungstafelRepo(db)

    await repo.list_abwesenheiten(tenant_id=TENANT, von=VON, bis=BIS)
    await repo.has_approved_absence(tenant_id=TENANT, mitarbeiter_id=MITARBEITER, datum=VON)
    await repo.list_genehmigte_abwesenheiten(
        tenant_id=TENANT, von=VON, bis=BIS, mitarbeiter_ids=[MITARBEITER],
    )

    assert len(db.stmts) == 3
    for stmt in db.stmts:
        werte = _bindwerte(stmt)
        assert "genehmigt" in werte and "angezeigt" in werte
        assert "abgelehnt" not in werte
        assert TENANT in werte

    sql = _sql(db.stmts[1])
    assert ".user_id = " in sql and ".von_datum <= " in sql and ".bis_datum >= " in sql
    # Der Guard nennt bei mehreren Treffern immer denselben Antrag
    assert "ORDER BY antrag.von_datum, antrag.id" in sql
    werte = _bindwerte(db.stmts[1])
    assert MITARBEITER in werte and VON in werte


async def test_primare_standorte_lesen_den_ersten_pin_je_auftrag_als_float():
    db = _Session(zeilen=[
        (A1, Decimal("52.52"), Decimal("13.405")),
        (A2, Decimal("48.137"), Decimal("11.575")),
        (A1, Decimal("51.0"), Decimal("10.0")),  # zweiter Pin: verliert
    ])
    repo = PlanungstafelRepo(db)

    standorte = await repo.list_primare_standorte(tenant_id=TENANT, auftrag_ids=[A1, A2])

    assert standorte == {A1: (52.52, 13.405), A2: (48.137, 11.575)}
    sql = _sql(db.stmts[0])
    # Mandanten-Filter und nur aktive Pins; primaer zuerst, aeltester zuerst
    assert "auftrag_standort.tenant_id = " in sql
    assert "auftrag_standort.is_active" in sql
    assert (
        "ORDER BY auftrag_standort.is_primary DESC, auftrag_standort.created_at, "
        "auftrag_standort.id"
    ) in sql
    werte = _bindwerte(db.stmts[0])
    assert TENANT in werte and A1 in werte and A2 in werte


async def test_primare_standorte_ohne_auftraege_ohne_query():
    db = _Session()

    assert await PlanungstafelRepo(db).list_primare_standorte(
        tenant_id=TENANT, auftrag_ids=[],
    ) == {}
    assert db.stmts == []
