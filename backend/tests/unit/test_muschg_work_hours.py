"""MuSchG §5: the working-time check must actually inspect the recorded
hours (8.5h/day, 90h in two weeks) instead of returning "compliant"
unconditionally.
"""
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.services.muschg_service import MuSchGService

EMPLOYEE = uuid4()


class _SessionStub:
    async def execute(self, stmt):
        return SimpleNamespace(scalar_one_or_none=lambda: None)

    def add(self, obj):
        return obj

    async def flush(self):
        return None


def _service(monkeypatch, stunden):
    service = MuSchGService(_SessionStub())
    monkeypatch.setattr(service, "_stunden_je_tag", AsyncMock(return_value=stunden))
    return service


def _patch_profile(monkeypatch, service, beginn=date(2020, 1, 1)):
    monkeypatch.setattr(
        service,
        "db",
        SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=lambda: SimpleNamespace(schutzfrist_beginn=beginn)
                )
            )
        ),
    )


@pytest.mark.asyncio
async def test_no_profile_is_compliant(monkeypatch):
    service = _service(monkeypatch, {})
    service.db = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=lambda: None))
    )

    assert await service.check_work_hours(EMPLOYEE) is True


@pytest.mark.asyncio
async def test_eight_and_a_half_hours_are_compliant(monkeypatch):
    service = _service(monkeypatch, {date.today(): 8.5})
    _patch_profile(monkeypatch, service)

    assert await service.check_work_hours(EMPLOYEE) is True


@pytest.mark.asyncio
async def test_more_than_eight_and_a_half_hours_are_a_violation(monkeypatch):
    service = _service(monkeypatch, {date.today(): 8.6})
    _patch_profile(monkeypatch, service)

    assert await service.check_work_hours(EMPLOYEE) is False


@pytest.mark.asyncio
async def test_more_than_ninety_hours_in_two_weeks_are_a_violation(monkeypatch):
    heute = date.today()
    stunden = {heute - timedelta(days=offset): 7.0 for offset in range(14)}

    service = _service(monkeypatch, stunden)
    _patch_profile(monkeypatch, service)

    assert await service.check_work_hours(EMPLOYEE) is False
