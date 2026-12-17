"""Unit & schema completeness tests for the SüdWerk 2-year simulator (2025–2026)."""
from __future__ import annotations

import sys
from collections import Counter
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Tuple
from uuid import uuid4

import pytest

_SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from app.core.config import settings
from app.models.antrag import Antrag
from app.models.arbeitstag import Arbeitstag
from app.models.arbeitszeitkonto import Arbeitszeitkonto
from app.models.auftrag import Auftrag
from app.models.aussendienst import AussendienstBuchung
from app.models.einsatz import Einsatz
from app.models.export_batches import ExportBatch
from app.models.hinweis import HinweisQuittung
from app.models.kolonne import Kolonne
from app.models.korrektur_antrag import KorrekturAntrag
from app.models.maschinen_zeit import MaschinenZeiteintrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.monatsabschluss import Monatsabschluss
from app.models.planung_eintrag import PlanEintrag, PlanEintragRessource
from app.models.planung_serie import PlanSerie
from app.models.qualifikation import Qualifikation
from app.models.regiebericht import Regiebericht
from app.models.ressource import Ressource
from app.models.ressource_details import (
    RessourceQualifikation,
    RessourceSperrzeit,
    RessourceStundensatz,
)
from app.models.schichtplan import (
    SchichtDefinition,
    SchichtGruppe,
    SchichtZuordnung,
    SchichtZyklus,
)
from app.models.stundenzettel import Stundenzettel, StundenzettelPos
from app.models.tenant import Tenant, TenantSettings
from app.models.urlaubskonto import Urlaubskonto
from app.models.vier_augen import VierAugenFreigabe
from app.models.wave2a import AutoPauseKonflikt, NachbearbeitungAntrag
from app.models.wave3a import AuftragAkteEintrag
from app.models.wave5 import KontoBewegung
from app.models.zeitbuchung import Zeitbuchung
from app.models.zeiteintrag import Zeiteintrag
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell
from app.services.zeitmodell_service import pruefe_konfiguration


class _SimResult:
    def __init__(self, rows: List[Any] | None = None):
        self._rows = list(rows or ())

    def scalar_one_or_none(self) -> Any:
        return self._rows[0] if self._rows else None

    def scalar(self) -> Any:
        return self._rows[0] if self._rows else None


class _SimAsyncSession:
    """In-memory async session recording every ORM entity seeded by seed_suedwerk."""

    def __init__(self) -> None:
        self.objects: List[Any] = []
        self.committed = False
        self.executed_sql: List[str] = []

    def add(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None and hasattr(type(obj), "id"):
            obj.id = uuid4()
        self.objects.append(obj)

    def add_all(self, objs: List[Any]) -> None:
        for obj in objs:
            self.add(obj)

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        self.committed = True

    async def execute(self, stmt: Any, params: Any = None) -> _SimResult:
        self.executed_sql.append(str(stmt))
        return _SimResult([])

    def by_type(self, cls: type) -> List[Any]:
        return [o for o in self.objects if isinstance(o, cls)]


@pytest.mark.asyncio
async def test_suedwerk_2y_full_seed_completeness_and_constraints(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setenv("DEMO_SEED_PASSWORD", "test-only-suedwerk-password")

    import seed_suedwerk as sw

    db = _SimAsyncSession()

    @asynccontextmanager
    async def _factory():
        yield db

    fixed_today = date(2026, 12, 17)
    summary = await sw._seed_suedwerk_session(
        _factory,
        pw_hash="fake-bcrypt-hash-for-unit-test",
        reset=False,
        branche="bau_handwerk",
        years=2,
        start_date=date(2025, 1, 1),
        today=fixed_today,
    )

    assert db.committed is True
    assert summary is not None
    assert summary["tenant_slug"] == "suedwerk-technik-bau"

    # 1. Mandant, 105 Mitarbeiter über 6 Abteilungen, alle Kolonnen inkl. Team 2 mit Führer
    tenants = db.by_type(Tenant)
    assert len(tenants) == 1
    assert len(db.by_type(TenantSettings)) == 1

    employees = db.by_type(Mitarbeiter)
    assert len(employees) == 105
    abteilungen = Counter(e.abteilung for e in employees)
    assert len(abteilungen) == 6
    assert sum(abteilungen.values()) == 105
    emails = [e.email for e in employees]
    assert len(set(emails)) == 105
    assert all(all(ch in "abcdefghijklmnopqrstuvwxyz0123456789._-@" for ch in em) for em in emails)
    for emp in employees:
        if emp.rolle in ("admin", "pruefer_readonly"):
            assert emp.erfasst_eigene_zeit is False

    kolonnen = db.by_type(Kolonne)
    assert len(kolonnen) >= 9
    operative_kolonnen = [k for k in kolonnen if k.name != "BDL Team"]
    assert len(operative_kolonnen) == 8
    assert all(k.kolonnenfuehrer_id is not None for k in operative_kolonnen)
    for team2 in ("MHB Team 2", "ANS Team 2", "ELS Team 2"):
        k2 = next(k for k in kolonnen if k.name == team2)
        assert k2.kolonnenfuehrer_id is not None

    # 2. Validierte Zeitmodelle & 105 Zuordnungen
    zeitmodelle = db.by_type(Zeitmodell)
    assert len(zeitmodelle) == 6
    for zm in zeitmodelle:
        assert pruefe_konfiguration(zm.typ, zm.konfiguration) == []
    assert len(db.by_type(MitarbeiterZeitmodell)) == 105

    # 3. Vollständige Schichtplan-Tiefe (Definitionen, Zyklen, Gruppen mit kolonne_id, Zuordnungen)
    sdefs = db.by_type(SchichtDefinition)
    assert {d.code for d in sdefs} == {"F", "S", "N", "WE"}
    szyklen = db.by_type(SchichtZyklus)
    assert len(szyklen) == 3
    assert all(z.zyklus_startdatum <= date(2025, 1, 1) for z in szyklen)
    sgruppen = db.by_type(SchichtGruppe)
    assert len(sgruppen) >= 7
    assert all(g.kolonne_id is not None for g in sgruppen)
    szuordnungen = db.by_type(SchichtZuordnung)
    assert {z.typ for z in szuordnungen} == {"manuell", "tausch", "ausnahme"}
    assert any(z.datum.year == 2025 for z in szuordnungen)
    assert any(z.datum.year == 2026 for z in szuordnungen)

    # 4. Volle Planer 2.0 Tiefe (Ressourcen, PlanSerien, PlanEintraege, Einsätze, Maschinenzeit)
    ressourcen = db.by_type(Ressource)
    res_typen = {r.typ for r in ressourcen}
    assert res_typen == {"mitarbeiter", "fahrzeug", "maschine", "extern"}
    for r in ressourcen:
        if r.typ == "mitarbeiter":
            assert r.mitarbeiter_id is not None
        else:
            assert r.mitarbeiter_id is None and r.name
        if r.kategorie is not None:
            assert r.typ == "fahrzeug"
        if r.benoetigte_qualifikation_id is not None:
            assert r.typ == "maschine"

    assert len(db.by_type(RessourceQualifikation)) >= 10
    assert len(db.by_type(RessourceStundensatz)) >= 10
    sperrzeiten = db.by_type(RessourceSperrzeit)
    assert len(sperrzeiten) >= 4
    assert all(sp.typ != "abwesenheit" or sp.bezeichnung is None for sp in sperrzeiten)

    serien = db.by_type(PlanSerie)
    assert len(serien) >= 5
    assert all(isinstance(s.ressourcen_ids, list) and len(s.ressourcen_ids) >= 2 for s in serien)
    plan_eintraege = db.by_type(PlanEintrag)
    assert len(plan_eintraege) >= 40
    assert any(p.start.year == 2025 for p in plan_eintraege)
    assert any(p.start.year == 2026 for p in plan_eintraege)
    assert any(p.serie_id is None and ("Meilenstein" in p.titel or "Phase" in p.titel) for p in plan_eintraege)
    assert len(db.by_type(PlanEintragRessource)) >= 80

    einsaetze = db.by_type(Einsatz)
    assert len(einsaetze) >= 100
    assert any(e.mitarbeiter_id is not None and e.ressource_id is None for e in einsaetze)
    assert any(e.mitarbeiter_id is None and e.ressource_id is not None for e in einsaetze)
    assert all((e.mitarbeiter_id is not None) != (e.ressource_id is not None) for e in einsaetze)
    assert len(db.by_type(MaschinenZeiteintrag)) >= 10

    # 5. 3x >42 Tage EFZG Langzeitkrankmeldungen (Tag 42 exakt, ab Tag 43 krank_ohne_lfz)
    antraege = db.by_type(Antrag)
    krank_lfz = [a for a in antraege if a.typ == "krank" and "Tag 42" in (a.grund or "")]
    krank_ohne = [a for a in antraege if a.typ == "krank_ohne_lfz"]
    assert len(krank_lfz) == 3
    assert len(krank_ohne) == 3
    for a_lfz, a_kg in zip(krank_lfz, krank_ohne):
        assert (a_lfz.bis_datum - a_lfz.von_datum).days + 1 == 42
        assert (a_kg.von_datum - a_lfz.bis_datum).days == 1
        assert (a_kg.bis_datum - a_lfz.von_datum).days + 1 > 42

    # 6. Historische Zeiteinträge, Zeitbuchungen, eindeutige Arbeitstage, Konten & Bautagebuch
    zeiteintraege = db.by_type(Zeiteintrag)
    assert len(zeiteintraege) > 100_000
    assert all(z.herkunft in ("stempel", "manuell", "geklont", "korrektur") for z in zeiteintraege)
    assert all(z.occurred_at_utc is not None and z.server_received_at_utc is not None for z in zeiteintraege)
    assert max(z.timestamp.date() for z in zeiteintraege) < fixed_today

    zeitbuchungen = db.by_type(Zeitbuchung)
    assert len(zeitbuchungen) > 20_000
    assert any(zb.start_zeit.year == 2025 for zb in zeitbuchungen)
    assert any(zb.start_zeit.year == 2026 for zb in zeitbuchungen)

    arbeitstage = db.by_type(Arbeitstag)
    at_keys: List[Tuple[Any, date]] = [(a.user_id, a.tag) for a in arbeitstage]
    assert len(at_keys) == len(set(at_keys))

    assert len(db.by_type(Urlaubskonto)) == 105 * 2
    assert len(db.by_type(Arbeitszeitkonto)) > 1500
    assert len(db.by_type(Monatsabschluss)) > 1000
    assert len(db.by_type(Regiebericht)) >= 6
    assert len(db.by_type(AuftragAkteEintrag)) >= 6
    assert len(db.by_type(AussendienstBuchung)) >= 20
    assert len(db.by_type(ExportBatch)) >= 10
    assert len(db.by_type(Stundenzettel)) >= 12
    assert len(db.by_type(StundenzettelPos)) >= 30
    assert len(db.by_type(VierAugenFreigabe)) >= 4
    assert all(v.freigegeben_von is None or v.freigegeben_von != v.angefordert_von for v in db.by_type(VierAugenFreigabe))
    assert len(db.by_type(AutoPauseKonflikt)) >= 6
    assert len(db.by_type(NachbearbeitungAntrag)) >= 6
    assert len(db.by_type(KorrekturAntrag)) >= 4
    assert len(db.by_type(KontoBewegung)) >= 20
    assert len(db.by_type(HinweisQuittung)) >= 4


def test_app_has_zero_dependency_on_suedwerk_scripts():
    app_root = Path(__file__).resolve().parents[2] / "app"
    offenders = []
    for py in app_root.rglob("*.py"):
        text = py.read_text(encoding="utf-8", errors="ignore")
        if "seed_suedwerk" in text or "demo_seed_suedwerk" in text:
            offenders.append(str(py))
    assert offenders == []
