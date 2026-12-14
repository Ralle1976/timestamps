"""Wave 4 Slice 2C: Tests fuer den 1-Jahres-Demo-Seed (Mustermann Bau GmbH)."""
import ast
import sys
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

_TIMESTAMPS_ROOT = Path(__file__).resolve().parents[3]
_SCRIPTS = _TIMESTAMPS_ROOT / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import seed_demo  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.models.antrag import Antrag  # noqa: E402
from app.models.arbeitszeitkonto import Arbeitszeitkonto  # noqa: E402
from app.models.arbeitstag import Arbeitstag  # noqa: E402
from app.models.auftrag import Auftrag  # noqa: E402
from app.models.kolonne import Kolonne  # noqa: E402
from app.models.mitarbeiter import Mitarbeiter  # noqa: E402
from app.models.monatsabschluss import Monatsabschluss  # noqa: E402
from app.models.planung_eintrag import PlanEintrag  # noqa: E402
from app.models.tenant import Tenant, TenantSettings  # noqa: E402
from app.models.zeiteintrag import Zeiteintrag  # noqa: E402
from demo_seed import jahres_daten  # noqa: E402

_JAHRES_DATEN_PATH = _SCRIPTS / "demo_seed" / "jahres_daten.py"
_SEED_DEMO_PATH = _SCRIPTS / "seed_demo.py"

_ORM_MODELLE = {
    "Antrag": Antrag,
    "Arbeitszeitkonto": Arbeitszeitkonto,
    "Arbeitstag": Arbeitstag,
    "Auftrag": Auftrag,
    "Kolonne": Kolonne,
    "Mitarbeiter": Mitarbeiter,
    "Monatsabschluss": Monatsabschluss,
    "PlanEintrag": PlanEintrag,
    "Tenant": Tenant,
    "TenantSettings": TenantSettings,
    "Zeiteintrag": Zeiteintrag,
}


def _collect_orm_calls(pfad: Path) -> dict[str, list[set[str]]]:
    tree = ast.parse(pfad.read_text(encoding="utf-8"), filename=str(pfad))
    calls: dict[str, list[set[str]]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            continue
        if node.func.id not in _ORM_MODELLE:
            continue
        fields = {kw.arg for kw in node.keywords if kw.arg}
        calls.setdefault(node.func.id, []).append(fields)
    return calls


@pytest.mark.parametrize("pfad", [_JAHRES_DATEN_PATH, _SEED_DEMO_PATH])
def test_ast_orm_felder_existieren_und_pflichtfelder_gesetzt(pfad: Path):
    calls = _collect_orm_calls(pfad)
    assert calls, f"Keine ORM-Aufrufe in {pfad.name} gefunden"
    for model_name, call_fields_list in calls.items():
        table = _ORM_MODELLE[model_name].__table__
        valid_cols = set(table.columns.keys())
        for fields in call_fields_list:
            unknown = fields - valid_cols
            assert not unknown, f"{pfad.name}: {model_name} kennt {sorted(unknown)} nicht"
            for col in table.columns:
                if col.default is not None or col.server_default is not None or col.nullable:
                    continue
                if col.name in ("id", "tenant_id"):
                    continue
                assert col.name in fields, (
                    f"{pfad.name}: Pflichtfeld {model_name}.{col.name} fehlt"
                )


def test_jahres_daten_instanziiert_alle_zielmodelle():
    calls = _collect_orm_calls(_JAHRES_DATEN_PATH)
    erwartet = {"Zeiteintrag", "Arbeitstag", "Arbeitszeitkonto", "Monatsabschluss", "Antrag", "PlanEintrag"}
    assert erwartet <= set(calls.keys())


@pytest.mark.parametrize("today", [date(2026, 12, 12), date(2026, 3, 15), date(2026, 1, 5)])
def test_build_jahres_plan_deterministisch_und_mindestens_240_werktage(today: date):
    plan_a = jahres_daten.build_jahres_plan(today)
    plan_b = jahres_daten.build_jahres_plan(today)
    assert plan_a == plan_b
    assert len(plan_a.company_workdays) >= 240
    assert len(plan_a.month_starts) == 12
    assert len(plan_a.closed_months) == 11
    assert plan_a.open_month == date(today.year, today.month, 1)
    assert plan_a.open_month not in plan_a.closed_months


def test_saisonale_variation_sommer_vs_winter():
    plan = jahres_daten.build_jahres_plan(date(2026, 12, 12))
    field_shifts = [s for s in plan.shifts if s.emp_idx < 5 and not s.is_night and not s.is_saturday_emergency]
    summer_hours = [s.netto_sek / 3600.0 for s in field_shifts if s.tag.month in (6, 7, 8)]
    winter_hours = [s.netto_sek / 3600.0 for s in field_shifts if s.tag.month in (12, 1, 2)]
    assert summer_hours and winter_hours
    avg_summer = sum(summer_hours) / len(summer_hours)
    avg_winter = sum(winter_hours) / len(winter_hours)
    assert avg_summer >= 8.5
    assert avg_winter <= 8.0
    assert avg_summer > avg_winter + 0.75


def test_sondereinsaetze_storno_feiertage_und_abwesenheiten():
    plan = jahres_daten.build_jahres_plan(date(2026, 12, 12))
    assert any(s.is_night for s in plan.shifts)
    assert any(s.is_saturday_emergency for s in plan.shifts)
    stornos = [s for s in plan.shifts if s.has_storno]
    assert len(stornos) >= 4
    assert all(s.storno_grund and len(s.storno_grund) >= 5 for s in stornos)

    # Feiertage (z. B. Tag der Arbeit, Karfreitag) enthalten keine regulaeren Schichten
    shift_days = {s.tag for s in plan.shifts}
    for h in plan.holidays:
        assert h not in shift_days

    ab_typen = {ab.typ for ab in plan.absences}
    assert {"urlaub", "krank"} <= ab_typen
    assert any(ab.status == "angezeigt" for ab in plan.absences if ab.typ == "krank")


def test_keine_echten_pii_oder_fremddomains_im_demo_seed():
    seed_src = _SEED_DEMO_PATH.read_text(encoding="utf-8")
    jahres_src = _JAHRES_DATEN_PATH.read_text(encoding="utf-8")
    for text_blob in (seed_src, jahres_src):
        for forbidden in ("@gmail.", "@gmx.", "@web.de", "@t-online.", "192.168.", "C:\\", "/home/"):
            assert forbidden not in text_blob
    assert "@demo.timestamps.local" in seed_src


class _FakeDbSession:
    """In-Memory-Session, die UUID-Defaults wie Postgres beim Flush vergibt."""

    def __init__(self) -> None:
        self.added: list = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    def add(self, obj) -> None:
        self.added.append(obj)

    def add_all(self, objects) -> None:
        self.added.extend(objects)

    async def execute(self, *args, **kwargs):
        return SimpleNamespace(scalar_one_or_none=lambda: None)

    async def flush(self) -> None:
        for obj in self.added:
            if hasattr(obj, "id") and getattr(obj, "id") is None:
                setattr(obj, "id", uuid4())

    async def commit(self) -> None:
        return None


@pytest.mark.asyncio
async def test_vollstaendiger_1jahres_seed_end_to_end(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(seed_demo, "seed_schichtplan_demo", AsyncMock())
    monkeypatch.setattr(settings, "EXPORT_DIR", str(tmp_path / "exports"))
    monkeypatch.setattr(
        "demo_seed.wave3a_daten.bauakte_root",
        lambda: tmp_path / "bauakte",
    )

    session = _FakeDbSession()
    await seed_demo._seed_demo_session(lambda: session, pw_hash="hash-placeholder")

    mitarbeiter = [o for o in session.added if isinstance(o, Mitarbeiter)]
    assert len(mitarbeiter) == 9
    abteilungen = {m.abteilung for m in mitarbeiter}
    assert {"Hochbau", "Tiefbau", "Bauleitung", "Verwaltung"} == abteilungen

    arbeitstage = [o for o in session.added if isinstance(o, Arbeitstag)]
    # Keine doppelten (user_id, tag)-Schluessel
    at_keys = [(a.user_id, a.tag) for a in arbeitstage]
    assert len(at_keys) == len(set(at_keys))
    # Mindestens 240 Arbeitstage mit saldierung_typ='arbeit' je Stempel-Mitarbeiter?
    # (Urlaub/Krank/Feiertag abziehen -> pruefe eindeutige Arbeitstage im Jahr >= 240)
    unique_work_dates = {a.tag for a in arbeitstage if a.saldierung_typ == "arbeit"}
    assert len(unique_work_dates) >= 240

    konten = [o for o in session.added if isinstance(o, Arbeitszeitkonto)]
    k_keys = [(k.user_id, k.monat) for k in konten]
    assert len(k_keys) == len(set(k_keys))
    assert len({k.monat for k in konten}) == 12

    abschluesse = [o for o in session.added if isinstance(o, Monatsabschluss)]
    ma_keys = [(m.user_id, m.jahr, m.monat) for m in abschluesse]
    assert len(ma_keys) == len(set(ma_keys))
    today = datetime.now(seed_demo.BERLIN_TZ).date()
    closed_lohn = [m for m in abschluesse if m.stufe == "lohn"]
    assert len({(m.jahr, m.monat) for m in closed_lohn}) == 11
    assert all((m.jahr, m.monat) != (today.year, today.month) for m in closed_lohn)

    zeiteintraege = [o for o in session.added if isinstance(o, Zeiteintrag)]
    assert any(z.is_storniert and z.storno_grund for z in zeiteintraege)
    assert any(z.herkunft == "korrektur" and z.korrektur_von_id is not None for z in zeiteintraege)

    plan_eintraege = [o for o in session.added if isinstance(o, PlanEintrag)]
    assert any(p.start.date() < today for p in plan_eintraege)
    assert any(p.start.date() >= today for p in plan_eintraege)
    assert all(p.ende > p.start for p in plan_eintraege)
