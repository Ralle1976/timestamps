"""Regressionstests fuer #89 (sichtbarkeit) & #90 (Clockin-Stempelfolge)."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.models.buchung_schemas import ZeitbuchungStartRequest
from app.services import clockin_service


@pytest.mark.parametrize(
    ("last_typ", "requested_typ"),
    [
        (None, "kommen"),
        (None, "dienstgang"),
        ("gehen", "kommen"),
        ("gehen", "dienstgang"),
        ("kommen", "pause_start"),
        ("kommen", "dienstgang"),
        ("kommen", "gehen"),
        ("pause_ende", "pause_start"),
        ("pause_ende", "dienstgang"),
        ("pause_ende", "gehen"),
        ("dienstgang", "pause_start"),
        ("dienstgang", "gehen"),
        ("pause_start", "pause_ende"),
        ("pause_start", "gehen"),
    ],
)
async def test_gate_stempelfolge_allows_valid_transitions(monkeypatch, last_typ, requested_typ):
    recent = [SimpleNamespace(typ=last_typ)] if last_typ is not None else []
    repo = SimpleNamespace(list_for_user=AsyncMock(return_value=recent))
    monkeypatch.setattr(clockin_service, "ZeiteintragRepo", MagicMock(return_value=repo))

    await clockin_service.gate_stempelfolge(
        MagicMock(),
        tenant_id=uuid4(),
        user_id=uuid4(),
        typ=requested_typ,
    )


@pytest.mark.parametrize(
    ("last_typ", "requested_typ"),
    [
        (None, "gehen"),
        (None, "pause_start"),
        (None, "pause_ende"),
        ("gehen", "gehen"),
        ("gehen", "pause_start"),
        ("gehen", "pause_ende"),
        ("kommen", "kommen"),
        ("kommen", "pause_ende"),
        ("pause_ende", "kommen"),
        ("pause_ende", "pause_ende"),
        ("dienstgang", "kommen"),
        ("dienstgang", "pause_ende"),
        ("pause_start", "kommen"),
        ("pause_start", "pause_start"),
        ("pause_start", "dienstgang"),
    ],
)
async def test_gate_stempelfolge_rejects_invalid_transitions(monkeypatch, last_typ, requested_typ):
    recent = [SimpleNamespace(typ=last_typ)] if last_typ is not None else []
    repo = SimpleNamespace(list_for_user=AsyncMock(return_value=recent))
    monkeypatch.setattr(clockin_service, "ZeiteintragRepo", MagicMock(return_value=repo))

    with pytest.raises(HTTPException) as exc:
        await clockin_service.gate_stempelfolge(
            MagicMock(),
            tenant_id=uuid4(),
            user_id=uuid4(),
            typ=requested_typ,
        )
    assert exc.value.status_code == 422
    assert isinstance(exc.value.detail, dict)
    assert exc.value.detail.get("regel", "").startswith("Stempelfolge_")


def test_zeitbuchung_sichtbarkeit_accepts_kundenrelevant_and_legacy_kunde():
    req = ZeitbuchungStartRequest(sichtbarkeit="kundenrelevant")
    assert req.sichtbarkeit == "kundenrelevant"
    legacy = ZeitbuchungStartRequest(sichtbarkeit="kunde")
    assert legacy.sichtbarkeit == "kundenrelevant"
