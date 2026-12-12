"""TimeStamps v2 (MS 11): Cockpit-Kennzahlen.

Drei Dinge sind hier wichtig und werden ohne DB geprueft:
- Der Vertrag (GET /cockpit/kpi) hat die erwartete Form.
- Jede Kennzahl ist tenant-scoped — ein fehlender Tenant-Filter waere ein
  Mandantenleck und faellt hier auf.
- Eine Kennzahl, die nicht berechenbar ist, kippt nicht die ganze Antwort,
  sondern landet in ``fehler``.
"""
from uuid import uuid4

import pytest

from app.core.auth import require_backoffice
from app.schemas.cockpit import CockpitKpiResponse
from app.services import cockpit_kennzahlen as kennzahlen
from app.services.cockpit_service import _sicher, cockpit_kpi

TENANT = uuid4()
USER = uuid4()


class FakeResult:
    """Ergebnis einer Abfrage: scalar/scalars/mappings je nach Aufruf."""

    def __init__(self, scalar=0, rows=(), first=None):
        self._scalar = scalar
        self._rows = list(rows)
        self._first = first

    def scalar(self):
        return self._scalar

    def scalars(self):
        return self

    def all(self):
        return self._rows

    def mappings(self):
        return self

    def first(self):
        return self._first


class FakeSession:
    """Sammelt alle Statements, damit der Tenant-Filter pruefbar wird."""

    def __init__(self, *, fail_on=None):
        self.statements: list[str] = []
        self.params: list[dict] = []
        self.fail_on = fail_on
        self.rollbacks = 0

    async def rollback(self):
        self.rollbacks += 1

    async def execute(self, stmt, params=None):
        self.statements.append(str(stmt))
        gebunden = {}
        # ORM-Statements tragen ihre Bind-Parameter im Statement selbst.
        if hasattr(stmt, "compile"):
            try:
                gebunden.update(stmt.compile().params)
            except Exception:  # pragma: no cover - nicht alle Stmts sind kompilierbar
                pass
        # Explizit uebergebene Parameter gewinnen (text() bindet erst zur Ausfuehrung).
        gebunden.update(params or {})
        self.params.append(gebunden)
        if self.fail_on and self.fail_on in str(stmt):
            raise RuntimeError(f"DB-Fehler bei {self.fail_on}")
        return FakeResult()


def test_vertrag_hat_alle_gruppen():
    felder = set(CockpitKpiResponse.model_fields)
    assert felder == {
        "stand",
        "mitarbeiter",
        "heute",
        "antraege",
        "korrekturen",
        "monatsabschluss",
        "audit",
        "ueberstunden_stunden",
        "urlaub",
        "export",
        "hinweise",
        "fehler",
    }


def test_vertrag_der_untergruppen():
    from app.schemas.cockpit import CockpitKpiResponse as Schema

    leer = Schema(
        stand="2026-12-09T10:00:00Z",
        mitarbeiter={"gesamt": 0, "aktiv": 0, "heute_im_dienst": 0, "heute_offen": 0},
        heute={"gekommen": 0, "gegangen": 0, "offene_schichten": 0},
        antraege={"offen": 0, "krank": 0},
        korrekturen={"offen": 0, "rueckfrage": 0},
        monatsabschluss={"stufe": "keine", "stufe_nummer": 0, "abgeschlossen": 0, "gesamt": 0},
        audit={"integritaet_prozent": 0.0, "eintraege": 0},
        ueberstunden_stunden=0.0,
        urlaub={"offene_antraege_tage": 0.0, "resturlaub_tage": 0.0},
        export={"gesperrt": False, "letzter_lauf": None},
        hinweise={"offen": 0},
        fehler=[],
    )
    assert leer.export.gesperrt is False
    assert leer.fehler == []


async def test_kennzahlen_sind_tenant_scoped():
    """Jede Abfrage filtert auf den Mandanten."""
    db = FakeSession()
    await cockpit_kpi(db, TENANT, user_id=USER, rolle="admin")
    assert db.statements, "es wurden keine Abfragen ausgefuehrt"
    for stmt, params in zip(db.statements, db.params):
        assert "tenant_id" in stmt, f"Statement ohne Tenant-Filter: {stmt}"
        # SQLAlchemy bindet UUIDs entweder als Parameter oder als Literal.
        assert TENANT in params.values() or str(TENANT) in stmt, (
            f"Statement ohne Mandant: {stmt}"
        )


async def test_fehler_kippt_antwort_nicht():
    """Eine kaputte Kennzahl landet in ``fehler``, die Antwort bleibt gueltig."""
    db = FakeSession(fail_on="audit_log")
    antwort = await cockpit_kpi(db, TENANT, user_id=USER, rolle="admin")
    assert "audit" in antwort.fehler
    assert antwort.mitarbeiter.gesamt == 0
    assert antwort.heute.gekommen == 0


async def test_sicher_sammelt_fehler_und_liefert_standardwert():
    fehler: list[str] = []

    async def kaputt():
        raise RuntimeError("boom")

    wert = await _sicher(FakeSession(), fehler, "test", kaputt, 42)
    assert wert == 42
    assert fehler == ["test"]


async def test_sicher_gibt_wert_durch():
    fehler: list[str] = []

    async def ok():
        return 7

    assert await _sicher(FakeSession(), fehler, "test", ok, 0) == 7
    assert fehler == []


async def test_sicher_rollt_nach_db_fehler_zurueck():
    """Nach einem DB-Fehler muss die Transaktion zurueckgerollt werden —
    sonst ist die Session in PostgreSQL abgebrochen (25P02) und jede
    weitere Kennzahl faellt ebenfalls aus."""
    db = FakeSession()
    fehler: list[str] = []

    async def kaputt():
        raise RuntimeError("boom")

    await _sicher(db, fehler, "test", kaputt, 0)
    assert db.rollbacks == 1


async def test_require_backoffice_sperrt_feld_rolle():
    from types import SimpleNamespace

    from fastapi import HTTPException

    mitarbeiter = SimpleNamespace(
        id=USER, tenant_id=TENANT, rolle="mitarbeiter", is_active=True
    )
    payload = SimpleNamespace(user_id=USER, tenant_id=TENANT, mitarbeiter=mitarbeiter)
    with pytest.raises(HTTPException) as exc:
        await require_backoffice(current_user=payload)
    assert exc.value.status_code == 403


async def test_require_backoffice_lässt_verwaltungsrolle_zu():
    from types import SimpleNamespace

    mitarbeiter = SimpleNamespace(
        id=USER, tenant_id=TENANT, rolle="admin", is_active=True
    )
    payload = SimpleNamespace(user_id=USER, tenant_id=TENANT, mitarbeiter=mitarbeiter)
    assert await require_backoffice(current_user=payload) is payload
