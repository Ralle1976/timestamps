"""Regressionstests gegen Demo-Seed ArbZG-§5-Ruhezeit-Lockout & Sandbox-Kloning."""
from __future__ import annotations

import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi import Request

_TIMESTAMPS_ROOT = Path(__file__).resolve().parents[3]
_SCRIPTS = _TIMESTAMPS_ROOT / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import seed_demo as seed_demo_mod  # noqa: E402
from demo_seed import gps_osm_daten as gps_osm_mod  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.models.auftrag import Auftrag  # noqa: E402
from app.models.auftrag_standort import AuftragStandort  # noqa: E402
from app.models.gps_consent import GPSConsent  # noqa: E402
from app.models.mitarbeiter import Mitarbeiter  # noqa: E402
from app.models.schemas import ClockInRequest  # noqa: E402
from app.models.tenant import Tenant  # noqa: E402
from app.models.zeitbuchung import Zeitbuchung  # noqa: E402
from app.models.zeiteintrag import Zeiteintrag  # noqa: E402
from app.routers import zeiterfassung_secure as ze_router_mod  # noqa: E402
import app.services.clockin_service as clockin_service  # noqa: E402
from app.services.arbzg_service import ArbZGService  # noqa: E402
from app.services.demo_sandbox_service import clone_sandbox_from_template  # noqa: E402

BERLIN_TZ = ZoneInfo("Europe/Berlin")


def _fake_request(path: str = "/api/v1/zeiterfassung/clockin") -> Request:
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": path,
            "headers": [(b"user-agent", b"pytest-demo-arbzg")],
            "client": ("127.0.0.1", 12345),
        }
    )


class _ScalarResult:
    def __init__(self, rows):
        self._rows = list(rows)

    def scalars(self):
        return self

    def all(self):
        return list(self._rows)

    def first(self):
        return self._rows[0] if self._rows else None

    def scalar_one_or_none(self):
        return self._rows[0] if self._rows else None

    def scalar(self):
        return self._rows[0] if self._rows else None


class _TriggerSimSession:
    """In-Memory Session mit echter enforce_server_timestamp_and_round Trigger-Simulation."""

    def __init__(self, *, now_utc: datetime):
        self.bind = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))
        self.now_utc = now_utc
        self.hist_bypass = False
        self.pending: list = []
        self.store: dict[type, list] = {}
        self.executed_sql: list[str] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    def add(self, obj):
        self.pending.append(obj)

    def add_all(self, objs):
        self.pending.extend(objs)

    async def flush(self):
        flushed_new = list(self.pending)
        self.pending.clear()
        for obj in flushed_new:
            cls = type(obj)
            if getattr(obj, "id", None) is None and hasattr(cls, "id"):
                obj.id = uuid4()
            if cls is Zeiteintrag and not self.hist_bypass:
                # Simuliert exakt den DB-Trigger enforce_server_timestamp_and_round!
                obj.timestamp = self.now_utc
                obj.timestamp_gerundet = self.now_utc
            bucket = self.store.setdefault(cls, [])
            if obj not in bucket:
                bucket.append(obj)

    async def commit(self):
        await self.flush()

    async def rollback(self):
        self.pending.clear()

    async def execute(self, stmt, params=None):
        sql = str(stmt)
        self.executed_sql.append(sql)
        lowered = sql.lower()
        if "app.erlaube_historischen_stempel = 'on'" in lowered:
            self.hist_bypass = True
            return _ScalarResult([])
        if "app.erlaube_historischen_stempel = 'off'" in lowered:
            self.hist_bypass = False
            return _ScalarResult([])

        # Tenant count or lookup queries used by seed_demo / clone_sandbox_from_template
        if hasattr(stmt, "column_descriptions") and stmt.column_descriptions:
            desc = stmt.column_descriptions[0]
            entity = desc.get("entity")
            expr_str = str(stmt)
            if entity is None and "count(" in expr_str.lower():
                active = [
                    t for t in self.store.get(Tenant, []) if getattr(t, "is_demo_sandbox", False)
                ]
                return _ScalarResult([len(active)])
            if entity is Tenant:
                tenants = self.store.get(Tenant, [])
                if expr_str.startswith("SELECT tenants.id "):
                    expired = [
                        t.id
                        for t in tenants
                        if getattr(t, "is_demo_sandbox", False)
                        and getattr(t, "sandbox_expires_at", None) is not None
                        and t.sandbox_expires_at < self.now_utc
                    ]
                    return _ScalarResult(expired)
                if "tenants.slug" in expr_str:
                    slug = getattr(stmt.whereclause.right, "value", None)
                    matches = [t for t in tenants if t.slug == slug]
                    return _ScalarResult(matches)
                return _ScalarResult(tenants)
            if entity is not None:
                rows = self.store.get(entity, [])
                # Filter by tenant_id if a whereclause compares tenant_id
                tid_val = None
                wc = getattr(stmt, "whereclause", None)
                if wc is not None and hasattr(wc, "right") and getattr(wc.left, "name", "") == "tenant_id":
                    tid_val = getattr(wc.right, "value", None)
                if tid_val is not None:
                    rows = [r for r in rows if getattr(r, "tenant_id", None) == tid_val]
                return _ScalarResult(rows)
        return _ScalarResult([])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "now_berlin",
    [
        datetime(2026, 12, 15, 0, 30, tzinfo=BERLIN_TZ),  # Fruehmorgens Werktag (kritisches 11h-Fenster!)
        datetime(2026, 12, 15, 12, 15, tzinfo=BERLIN_TZ),  # Mittags Werktag
        datetime(2026, 12, 13, 12, 0, tzinfo=BERLIN_TZ),  # Sonntag
    ],
)
async def test_gps_osm_seed_bypasses_trigger_and_keeps_lukas_ready_24_7(
    monkeypatch, now_berlin: datetime
):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "staging")

    class _FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now_berlin.astimezone(tz) if tz else now_berlin.replace(tzinfo=None)

    monkeypatch.setattr(gps_osm_mod, "datetime", _FrozenDateTime)

    db = _TriggerSimSession(now_utc=now_berlin.astimezone(timezone.utc))
    tenant = Tenant(id=uuid4(), name="Mustermann Bau GmbH", slug="mustermann-bau")
    employees = [
        Mitarbeiter(id=uuid4(), tenant_id=tenant.id, name="Thomas Admin", email="admin@demo.timestamps.local", password_hash="h", rolle="admin"),
        Mitarbeiter(id=uuid4(), tenant_id=tenant.id, name="Markus Weber", email="kolonnenfuehrer@demo.timestamps.local", password_hash="h", rolle="kolonnenfuehrer"),
        Mitarbeiter(id=uuid4(), tenant_id=tenant.id, name="Lukas Becker", email="mitarbeiter@demo.timestamps.local", password_hash="h", rolle="mitarbeiter"),
        Mitarbeiter(id=uuid4(), tenant_id=tenant.id, name="Anna Schmidt", email="anna@demo.timestamps.local", password_hash="h", rolle="mitarbeiter"),
        Mitarbeiter(id=uuid4(), tenant_id=tenant.id, name="Jan Hoffmann", email="jan@demo.timestamps.local", password_hash="h", rolle="mitarbeiter"),
    ]
    auftraege = [
        Auftrag(id=uuid4(), tenant_id=tenant.id, name="Kita"),
        Auftrag(id=uuid4(), tenant_id=tenant.id, name="Hauptstr"),
        Auftrag(id=uuid4(), tenant_id=tenant.id, name="Bruecke"),
    ]

    res = await gps_osm_mod.seed_gps_osm_daten(
        db,
        tenant=tenant,
        employees=employees,
        auftraege=auftraege,
        today=now_berlin.date(),
    )
    assert res["gps_standorte"] == 5

    on_idx = next(i for i, s in enumerate(db.executed_sql) if "erlaube_historischen_stempel = 'on'" in s.lower())
    off_idx = next(i for i, s in enumerate(db.executed_sql) if "erlaube_historischen_stempel = 'off'" in s.lower())
    assert on_idx < off_idx

    lukas_entries = [e for e in db.store.get(Zeiteintrag, []) if e.user_id == employees[2].id]
    assert len(lukas_entries) == 2
    assert {e.typ for e in lukas_entries} == {"kommen", "gehen"}
    assert all(e.timestamp.astimezone(BERLIN_TZ).date() < now_berlin.date() for e in lukas_entries)
    lukas_gehen = next(e for e in lukas_entries if e.typ == "gehen")
    assert (now_berlin - lukas_gehen.timestamp.astimezone(BERLIN_TZ)) >= timedelta(hours=15)

    # Keine heute-Sperren fuer Anna/Jan — abgeschlossene GPS-Schicht am vorherigen Werktag (>= 15h vor Jetzt)
    anna_jan_entries = [
        e for e in db.store.get(Zeiteintrag, []) if e.user_id in (employees[3].id, employees[4].id)
    ]
    assert len(anna_jan_entries) == 4
    assert all(e.timestamp.astimezone(BERLIN_TZ).date() < now_berlin.date() for e in anna_jan_entries)
    assert all((now_berlin - e.timestamp.astimezone(BERLIN_TZ)) >= timedelta(hours=15) for e in anna_jan_entries)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "now_berlin",
    [
        datetime(2026, 12, 15, 0, 30, tzinfo=BERLIN_TZ),
        datetime(2026, 12, 15, 12, 15, tzinfo=BERLIN_TZ),
    ],
)
async def test_seed_demo_to_sandbox_clone_to_clock_in_no_arbzg_422(
    monkeypatch, now_berlin: datetime
):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "staging")

    class _FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now_berlin.astimezone(tz) if tz else now_berlin.replace(tzinfo=None)

    monkeypatch.setattr(seed_demo_mod, "datetime", _FrozenDateTime)
    monkeypatch.setattr(gps_osm_mod, "datetime", _FrozenDateTime)
    monkeypatch.setattr(ze_router_mod, "datetime", _FrozenDateTime)

    db = _TriggerSimSession(now_utc=now_berlin.astimezone(timezone.utc))
    await seed_demo_mod._seed_demo_session(lambda: db, pw_hash="prehashed", reset=False)

    sandbox, _ = await clone_sandbox_from_template(db)
    assert sandbox.is_demo_sandbox is True

    sandbox_emps = [m for m in db.store.get(Mitarbeiter, []) if m.tenant_id == sandbox.id]
    lukas = next(m for m in sandbox_emps if m.email.startswith("mitarbeiter+"))
    markus = next(m for m in sandbox_emps if m.email.startswith("kolonnenfuehrer+"))
    sandbox_auftraege = [a for a in db.store.get(Auftrag, []) if a.tenant_id == sandbox.id]
    sandbox_standorte = [s for s in db.store.get(AuftragStandort, []) if s.tenant_id == sandbox.id]
    sandbox_buchungen = [b for b in db.store.get(Zeitbuchung, []) if b.tenant_id == sandbox.id]
    sandbox_consents = [c for c in db.store.get(GPSConsent, []) if c.tenant_id == sandbox.id]
    assert len(sandbox_standorte) >= 5
    assert len(sandbox_consents) >= 2
    assert all(b.zeiteintrag_id is not None for b in sandbox_buchungen if "Hinterhof" in (b.notiz or ""))

    for emp, expected_role in ((lukas, "mitarbeiter"), (markus, "kolonnenfuehrer")):
        emp_entries = [
            e
            for e in db.store.get(Zeiteintrag, [])
            if e.tenant_id == sandbox.id and e.user_id == emp.id and not e.is_storniert
        ]
        # Keine Eintraege am heutigen Datum vor dem ersten Kommen-Klick,
        # und keine doppelten Same-Timestamp-Eintraege je (typ, timestamp).
        today_entries = [
            e for e in emp_entries if e.timestamp.astimezone(BERLIN_TZ).date() == now_berlin.date()
        ]
        assert today_entries == []
        seen_keys = [(e.typ, e.timestamp.isoformat()) for e in emp_entries]
        assert len(seen_keys) == len(set(seen_keys))

        # Echte ArbZGService.validate_clock_in Pruefung ohne HTTP 422!
        latest_gehen = max((e for e in emp_entries if e.typ == "gehen"), key=lambda e: e.timestamp)

        async def _fake_list_for_user(*, tenant_id, user_id, von_datum=None, bis_datum=None,
                                      typ=None, typen=None, limit=100):
            items = [
                e for e in emp_entries if e.tenant_id == tenant_id and e.user_id == user_id
            ]
            if von_datum is not None:
                items = [e for e in items if e.timestamp >= von_datum]
            if bis_datum is not None:
                items = [e for e in items if e.timestamp <= bis_datum]
            if typ is not None:
                items = [e for e in items if e.typ == typ]
            if typen is not None:
                items = [e for e in items if e.typ in typen]
            items.sort(key=lambda e: e.timestamp, reverse=True)
            return items[:limit]

        arbzg = ArbZGService(db)
        arbzg.repo = SimpleNamespace(list_for_user=_fake_list_for_user)
        warnings = await arbzg.validate_clock_in(
            tenant_id=sandbox.id,
            user_id=emp.id,
            clock_time=now_berlin.astimezone(timezone.utc),
            typ="kommen",
        )
        assert isinstance(warnings, list)
        assert (now_berlin.astimezone(timezone.utc) - latest_gehen.timestamp) >= timedelta(hours=15)

        # Echter zeiterfassung_secure.clock_in Endpunkt-Aufruf
        created_ze = Zeiteintrag(
            id=uuid4(),
            tenant_id=sandbox.id,
            user_id=emp.id,
            auftrag_id=sandbox_auftraege[0].id,
            typ="kommen",
            timestamp=now_berlin.astimezone(timezone.utc),
            timestamp_gerundet=now_berlin.astimezone(timezone.utc),
            occurred_at_utc=now_berlin.astimezone(timezone.utc),
            server_received_at_utc=now_berlin.astimezone(timezone.utc),
            event_timezone="Europe/Berlin",
            client_clock_drift_sec=0,
        )
        monkeypatch.setattr(clockin_service, "lade_mandanten_rundung", AsyncMock(return_value="keine"))
        monkeypatch.setattr(clockin_service, "_assert_tenant_reference", AsyncMock())
        monkeypatch.setattr(clockin_service, "lade_arbzg_zeitzone", AsyncMock(return_value="Europe/Berlin"))
        monkeypatch.setattr(
            clockin_service, "lade_clock_drift_policy", AsyncMock(return_value=SimpleNamespace(warn_sec=120, block_sec=600))
        )
        monkeypatch.setattr(
            clockin_service,
            "ZeiteintragRepo",
            MagicMock(return_value=SimpleNamespace(create=AsyncMock(return_value=created_ze))),
        )
        monkeypatch.setattr(clockin_service, "ArbZGService", lambda _db: arbzg)
        monkeypatch.setattr(
            clockin_service, "AuditRepo", MagicMock(return_value=SimpleNamespace(log=AsyncMock()))
        )
        monkeypatch.setattr(
            clockin_service,
            "rundung_service",
            SimpleNamespace(runde_zeit=lambda timestamp, rundung, richtung="mathematisch": timestamp),
        )

        token = SimpleNamespace(
            user_id=emp.id,
            tenant_id=sandbox.id,
            mitarbeiter=SimpleNamespace(
                id=emp.id,
                rolle=expected_role,
                email=emp.email,
                vorname=emp.name.split()[0],
                nachname=emp.name.split()[-1],
                name=emp.name,
                kolonne_id=emp.kolonne_id,
                abteilung=emp.abteilung,
            ),
        )
        resp = await ze_router_mod.clock_in(
            _fake_request(),
            ClockInRequest(typ="kommen", auftrag_id=sandbox_auftraege[0].id),
            current_user=token,
            tenant_id=sandbox.id,
            db=db,
        )
        assert resp.typ == "kommen"
        assert resp.id == created_ze.id
