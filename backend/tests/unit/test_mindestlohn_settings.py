"""The minimum wage threshold of a tenant (settings page): schema, response
and the round trip through the tenant row with its audit entry. The
functions live in milog_service - a missing constant there once answered
500 on every save, unseen by the router test that fakes them."""
import uuid
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.core.config import settings
from app.models.tenant import TenantSettings
from app.schemas.settings import MindestlohnPutRequest, mindestlohn_response
from app.services import milog_service

TENANT = uuid.uuid4()
USER = uuid.uuid4()


@pytest.mark.parametrize("wert", ["0.50", "100.01", "13.906", "abc"])
def test_invalid_wage(wert):
    with pytest.raises(ValidationError):
        MindestlohnPutRequest(mindestlohn_eur=wert)


@pytest.mark.parametrize("wert", [None, "1.00", "14.60", "100.00"])
def test_valid_wage(wert):
    erwartet = None if wert is None else Decimal(wert)
    assert MindestlohnPutRequest(mindestlohn_eur=wert).mindestlohn_eur == erwartet


def test_wage_response(monkeypatch):
    monkeypatch.setattr(settings, "DEFAULT_MINDESTLOHN_EUR", Decimal("14.60"))
    assert mindestlohn_response(None).wirksam_eur == "14.60" and mindestlohn_response(None).quelle == "server"
    assert mindestlohn_response(Decimal("15.00")).mindestlohn_eur == "15.00"


def _umgebung(row=None):
    session = AsyncMock()
    audit = SimpleNamespace(log=AsyncMock())
    repo = SimpleNamespace(get=AsyncMock(return_value=row),
                           get_or_create=AsyncMock(return_value=row or TenantSettings(id=uuid.uuid4(), tenant_id=TENANT)))
    return session, audit, repo


async def test_round_trip(monkeypatch):
    row = TenantSettings(id=uuid.uuid4(), tenant_id=TENANT, mindestlohn_eur=Decimal("13.00"))
    session, audit, repo = _umgebung(row)
    monkeypatch.setattr(milog_service, "TenantSettingsRepo", lambda db: repo)
    monkeypatch.setattr(milog_service, "AuditRepo", lambda db: audit)

    gelesen = await milog_service.lese_mindestlohn(session, TENANT)
    assert gelesen.mindestlohn_eur == "13.00" and gelesen.quelle == "mandant"

    antwort = await milog_service.setze_mindestlohn(session, tenant_id=TENANT, user_id=USER, wert=Decimal("14.60"))

    assert antwort.wirksam_eur == "14.60" and row.mindestlohn_eur == Decimal("14.60")
    audit.log.assert_awaited_once()
    eintrag = audit.log.await_args.kwargs
    assert eintrag["alt_wert"] == {"mindestlohn_eur": "13.00"}
    assert eintrag["neuer_wert"] == {"mindestlohn_eur": "14.60"}
    assert eintrag["entitaet_typ"] == "tenant_settings" and eintrag["entitaet_id"] == row.id

    zurueck = await milog_service.setze_mindestlohn(session, tenant_id=TENANT, user_id=USER, wert=None)
    assert zurueck.quelle == "server" and row.mindestlohn_eur is None


async def test_without_a_row_the_default_applies(monkeypatch):
    monkeypatch.setattr(settings, "DEFAULT_MINDESTLOHN_EUR", Decimal("13.90"))
    session, _, repo = _umgebung(None)
    repo.get_or_create = AsyncMock(return_value=TenantSettings(id=uuid.uuid4(), tenant_id=TENANT))
    monkeypatch.setattr(milog_service, "TenantSettingsRepo", lambda db: repo)
    monkeypatch.setattr(milog_service, "AuditRepo", lambda db: SimpleNamespace(log=AsyncMock()))

    gelesen = await milog_service.lese_mindestlohn(session, TENANT)
    gesetzt = await milog_service.setze_mindestlohn(session, tenant_id=TENANT, user_id=USER, wert=Decimal("15.00"))

    assert gelesen.wirksam_eur == "13.90" and gesetzt.wirksam_eur == "15.00"
    repo.get_or_create.assert_awaited_once()
