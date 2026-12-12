"""JArbSchG hours: they must come from the clock stamps, not from the
(never populated) arbeitsbeginn/arbeitsende columns, and §8 limits count
net working time without breaks.
"""
from datetime import date, datetime, time
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.services.jarbschg_compliance import JArbSchGCompliance
from app.services.jarbschg_service import JArbSchGService

BERLIN = ZoneInfo("Europe/Berlin")
TENANT = uuid4()
EMPLOYEE = uuid4()


def _entry(typ, day, hour, minute=0, arbeitsbeginn=None, arbeitsende=None):
    return SimpleNamespace(
        typ=typ,
        timestamp=datetime(2026, 11, day, hour, minute, tzinfo=BERLIN),
        arbeitsbeginn=arbeitsbeginn,
        arbeitsende=arbeitsende,
        pause_dauer=None,
        is_storniert=False,
    )


def test_net_hours_are_derived_from_paired_clock_events():
    entries = [
        _entry("kommen", 24, 8),
        _entry("gehen", 24, 17),
    ]

    stunden = JArbSchGCompliance._netto_sek_je_tag(entries)

    assert stunden == {date(2026, 11, 24): 9 * 3600}


def test_pauses_are_deducted_from_the_net_hours():
    entries = [
        _entry("kommen", 24, 8),
        _entry("pause_start", 24, 12),
        _entry("pause_ende", 24, 12, 30),
        _entry("gehen", 24, 16),
    ]

    stunden = JArbSchGCompliance._netto_sek_je_tag(entries)

    assert stunden == {date(2026, 11, 24): 27000}  # 8h gross - 30 min break


def test_shift_after_local_midnight_belongs_to_its_start_day():
    entries = [
        _entry("kommen", 24, 22),
        _entry("gehen", 25, 2),
    ]

    stunden = JArbSchGCompliance._netto_sek_je_tag(entries)

    assert stunden == {date(2026, 11, 24): 4 * 3600}


def test_manual_worktime_entries_are_counted_too():
    beginn = datetime(2026, 11, 24, 8, tzinfo=BERLIN)
    ende = datetime(2026, 11, 24, 12, tzinfo=BERLIN)
    entries = [_entry("kommen", 24, 8, arbeitsbeginn=beginn, arbeitsende=ende)]

    stunden = JArbSchGCompliance._manuelle_stunden_je_tag(entries)

    assert stunden == {date(2026, 11, 24): 4.0}


class _FakeSession:
    """Session stub: returns the entries for every event query."""

    def __init__(self, entries):
        self._entries = entries

    async def execute(self, stmt):
        return SimpleNamespace(
            scalars=lambda: SimpleNamespace(all=lambda: self._entries, first=lambda: None),
            scalar_one_or_none=lambda: None,
        )


@pytest.mark.asyncio
async def test_daily_hours_come_from_the_clock_events(monkeypatch):
    entries = [_entry("kommen", 24, 8), _entry("gehen", 24, 18)]
    compliance = JArbSchGCompliance(db=_FakeSession(entries))

    monkeypatch.setattr(
        compliance, "get_profil",
        AsyncMock(return_value=SimpleNamespace(ist_jarbchg_relevant=True, tenant_id=TENANT)),
    )
    monkeypatch.setattr(compliance, "get_restriktion", AsyncMock(return_value=None))

    # 10h net > statutory 8h, even without an explicit restriction row
    assert await compliance.validate_daily_hours(EMPLOYEE, date(2026, 11, 24), tenant_id=TENANT) is False


@pytest.mark.asyncio
async def test_daily_hours_within_the_limit_are_compliant(monkeypatch):
    entries = [_entry("kommen", 24, 8), _entry("gehen", 24, 16)]
    compliance = JArbSchGCompliance(db=_FakeSession(entries))

    monkeypatch.setattr(
        compliance, "get_profil",
        AsyncMock(return_value=SimpleNamespace(ist_jarbchg_relevant=True, tenant_id=TENANT)),
    )
    monkeypatch.setattr(compliance, "get_restriktion", AsyncMock(return_value=None))

    assert await compliance.validate_daily_hours(EMPLOYEE, date(2026, 11, 24), tenant_id=TENANT) is True


class _ComplianceStub:
    def __init__(self, tagesstunden=0.0, wochenstunden=0.0):
        self._tagesstunden = tagesstunden
        self._wochenstunden = wochenstunden

    async def get_profil(self, employee_id, *, tenant_id):
        return SimpleNamespace(ist_jarbchg_relevant=True, vollzeitschulpflicht=False)

    async def get_restriktion(self, employee_id, *, tenant_id):
        return None

    async def tagesstunden(self, employee_id, tag, *, tenant_id):
        return self._tagesstunden

    async def wochenstunden(self, employee_id, week_start, *, tenant_id):
        return self._wochenstunden


@pytest.mark.asyncio
async def test_eight_hours_with_one_hour_break_are_legal():
    """08:00-17:00 with 60 minutes planned break is 8h of work - the limit
    must not be compared against the gross presence time."""
    service = JArbSchGService(db=AsyncMock())
    service.compliance = _ComplianceStub()

    result = await service.validate_work_time(
        EMPLOYEE,
        date(2026, 11, 24),
        time(8, 0),
        time(17, 0),
        geplante_pause=60,
        tenant_id=TENANT,
    )

    assert result.is_valid is True
    assert result.violations == []
    assert result.remaining_daily_hours == pytest.approx(0.0)


@pytest.mark.asyncio
async def test_nine_hours_of_work_with_one_hour_break_violate_the_limit():
    service = JArbSchGService(db=AsyncMock())
    service.compliance = _ComplianceStub()

    result = await service.validate_work_time(
        EMPLOYEE,
        date(2026, 11, 24),
        time(8, 0),
        time(18, 0),
        geplante_pause=60,
        tenant_id=TENANT,
    )

    assert result.is_valid is False
    assert "MAX_TAGESARBEITSZEIT" in result.violations
