"""Unit-Tests Batch-Bestaetigen (Planer 2.0): geplant -> bestaetigt, alles-oder-nichts."""
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models.planungstafel_schemas import EinsaetzeBestaetigenRequest
from app.services.planungstafel_service import PlanungstafelFehler
from app.services.planungstafel_zuweisung import einsaetze_bestaetigen

TENANT = uuid4()


def einsatz(status="geplant"):
    return SimpleNamespace(id=uuid4(), status=status, is_storniert=False)


def make_repo(einsaetze):
    async def _nach_ids(*, tenant_id, ids):
        assert tenant_id == TENANT
        return [e for e in einsaetze if e.id in ids]

    return SimpleNamespace(list_einsaetze_nach_ids=AsyncMock(side_effect=_nach_ids))


@pytest.mark.asyncio
async def test_geplant_wird_bestaetigt_sonstiges_bleibt():
    geplant, schon, abgesagt = einsatz(), einsatz("bestaetigt"), einsatz("abgesagt")
    session = SimpleNamespace(flush=AsyncMock())
    n = await einsaetze_bestaetigen(
        session, make_repo([geplant, schon, abgesagt]), tenant_id=TENANT,
        ids=[geplant.id, schon.id, abgesagt.id],
    )
    assert n == 1
    assert [e.status for e in (geplant, schon, abgesagt)] == ["bestaetigt", "bestaetigt", "abgesagt"]
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_fehlende_id_422_nichts_geaendert():
    geplant = einsatz()
    session = SimpleNamespace(flush=AsyncMock())
    with pytest.raises(PlanungstafelFehler) as exc:
        await einsaetze_bestaetigen(
            session, make_repo([geplant]), tenant_id=TENANT, ids=[geplant.id, uuid4()],
        )
    assert exc.value.status_code == 422
    assert geplant.status == "geplant"
    session.flush.assert_not_awaited()


def test_ids_begrenzt_und_nicht_leer():
    with pytest.raises(ValidationError):
        EinsaetzeBestaetigenRequest(ids=[])
    with pytest.raises(ValidationError):
        EinsaetzeBestaetigenRequest(ids=[uuid4() for _ in range(501)])
    assert len(EinsaetzeBestaetigenRequest(ids=[uuid4()]).ids) == 1
