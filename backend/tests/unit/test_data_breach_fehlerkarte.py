"""Fehlerkarte der DataBreach-Routen: wie Service-Fehler zur HTTP-Antwort werden.

Die Karte ist eng: nur die zwei Fachfehler bekommen ihren Status, eine
HTTPException bleibt unverändert, alles andere wird 400 mit festem Text - die
Innenansicht des Fehlers gehört ins Server-Log, nie in die Antwort.
"""
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException, status

from app.routers.data_breach_fehlerkarte import abgesichert
from app.services.data_breach_regeln import BreachNotFound, BreachStateError

FESTER_TEXT = "Schritt fehlgeschlagen"


def _karte(db):
    """Die abgesicherte Zone, wie sie jede Route öffnet."""
    return abgesichert(db, aktion="schritt", fehler=FESTER_TEXT)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fehler, status_code",
    [
        (BreachStateError("RISK_TOO_LOW", "Erst ab hohem Risiko"), status.HTTP_409_CONFLICT),
        (BreachNotFound("Datenpanne nicht gefunden"), status.HTTP_404_NOT_FOUND),
    ],
    ids=["zustand", "nicht_gefunden"],
)
async def test_fachfehler_bekommt_kartenstatus(fehler, status_code):
    db = AsyncMock()

    with pytest.raises(HTTPException) as antwort:
        async with _karte(db):
            raise fehler

    assert antwort.value.status_code == status_code
    assert antwort.value.detail == str(fehler)
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_http_ausnahme_bleibt_unveraendert():
    db = AsyncMock()
    vorlage = HTTPException(status_code=400, detail="user_ids required")

    with pytest.raises(HTTPException) as antwort:
        async with _karte(db):
            raise vorlage

    assert antwort.value is vorlage
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_unerwarteter_fehler_ohne_details():
    db = AsyncMock()

    with pytest.raises(HTTPException) as antwort:
        async with _karte(db):
            raise RuntimeError("SECRET_DB_TRACE")

    assert antwort.value.status_code == status.HTTP_400_BAD_REQUEST
    assert antwort.value.detail == FESTER_TEXT
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_erfolg_rollt_nicht_zurueck():
    db = AsyncMock()

    async with _karte(db):
        pass

    db.rollback.assert_not_awaited()
