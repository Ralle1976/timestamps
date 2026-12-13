"""Regression tests for bugs caught by the live rehearsal on a DB copy:

1. GET /api/v1/abwesenheiten -> 500 (missing created_at/updated_at in _art_response)
2. GET /api/v1/planung/eintraege -> 500 (self.eintraege shadowed method eintraege)
3. GET /api/v1/stundenzettel/{bogen_id} -> 500 (uncaught StundenzettelFehler in _eigener_bogen)
4. Migration p1a2b3c4d5e6 keeps active non-readonly accounts self-stamping after m1->p1
"""
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
import uuid

import pytest
from fastapi import HTTPException

from app.routers.abwesenheiten import _art_response
from app.routers.stundenzettel import _eigener_bogen
from app.services.planung_abfrage_service import PlanungAbfrageService
from app.services.stundenzettel_regeln import StundenzettelFehler


def test_abwesenheitsart_response_includes_timestamps():
    """_art_response must pass created_at and updated_at required by AbwesenheitsartResponse."""
    now = datetime.now(timezone.utc)
    art = SimpleNamespace(
        id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        code="urlaub",
        bezeichnung="Erholungsurlaub",
        kategorie="urlaub",
        genehmigung_noetig=True,
        aktiv=True,
        max_tage_jahr=30,
        bezahlt=True,
        farbe="#ea580c",
        hinweis="BUrlG",
        created_at=now,
        updated_at=now,
    )
    resp = _art_response(art)
    assert resp.created_at == now
    assert resp.updated_at == now
    assert resp.code == "urlaub"


@pytest.mark.asyncio
async def test_planung_abfrage_service_eintraege_method_not_shadowed():
    """PlanungAbfrageService.eintraege must be callable and delegate to eintrag_repo."""
    session = MagicMock()
    svc = PlanungAbfrageService(session)
    assert callable(svc.eintraege)
    svc.eintrag_repo.list_in_fenster = AsyncMock(return_value=["ok"])

    tenant_id = uuid.uuid4()
    result = await svc.eintraege(
        tenant_id=tenant_id,
        von=date(2026, 12, 11),
        bis=date(2026, 12, 11),
    )
    assert result == ["ok"]
    svc.eintrag_repo.list_in_fenster.assert_awaited_once()


@pytest.mark.asyncio
async def test_stundenzettel_eigener_bogen_maps_not_found_to_404():
    """_eigener_bogen must translate StundenzettelFehler(404) into HTTPException(404)."""
    db = MagicMock()
    with patch(
        "app.routers.stundenzettel.StundenzettelService.bogen_oder_404",
        new=AsyncMock(side_effect=StundenzettelFehler(404, "Der Stundenzettel wurde nicht gefunden.")),
    ):
        with pytest.raises(HTTPException) as exc_info:
            await _eigener_bogen(
                db,
                uuid.uuid4(),
                uuid.uuid4(),
                uuid.uuid4(),
                admin=True,
            )
    assert exc_info.value.status_code == 404
    assert "nicht gefunden" in exc_info.value.detail["message"]


def test_migration_p1_enforces_admin_readonly_separation():
    """p1a2b3c4d5e6 blocks admin & pruefer_readonly while preserving active field accounts."""
    mig = (
        Path(__file__).resolve().parents[2]
        / "migrations"
        / "versions"
        / "p1a2b3c4d5e6_unified_self_stamping.py"
    ).read_text(encoding="utf-8")
    add_check = mig.index("ADD CONSTRAINT check_admin_readonly_kein_stempel")
    restore_active = mig.index("SET erfasst_eigene_zeit = true")
    assert add_check < restore_active
    assert "rolle NOT IN ('admin', 'pruefer_readonly')" in mig[restore_active:]
    assert "is_active IS TRUE" in mig[restore_active:]
