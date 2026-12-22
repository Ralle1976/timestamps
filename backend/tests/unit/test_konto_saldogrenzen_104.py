"""Unit-Tests fuer die Saldogrenzen der Kontobewegungen (#104):
Rueckdatierte Auszahlung, Verfall ueber Rest, verfallener Uebertrag."""
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.routers import arbeitszeitkonto as azk_router
from app.routers import urlaubskonten_bewegungen as ub_router
from app.schemas.arbeitszeitkonto import ArbeitszeitkontoBewegungCreateRequest
from app.schemas.urlaubskonto import UrlaubskontoBewegungCreateRequest
from app.services.arbeitszeitkonto_service import engster_jahresende
from tests.unit.test_konto_bewegungen_plausibility import (
    TENANT,
    _emp,
    _req,
    _res,
    _rows,
    _tok,
    _FakeDb,
)

# Jahreserfolge 2031 +95, 2032 -85, 2034 +50 -> Jahresenden 2031: 95, 2032: 10, 2034: 60 (2033 ohne Daten)
_JAHRESERFOLGE = [
    _res(scalar=None),
    _rows([(2031, Decimal("95")), (2032, Decimal("0")), (2034, Decimal("50"))]),
    _rows([(2032, Decimal("-85"))]),
]


async def _azk_auszahlung(db, betrag, gueltig_am, periode_jahr):
    target = _emp("mitarbeiter")
    with (
        patch.object(azk_router.AuditRepo, "log", new=AsyncMock()),
        patch.object(azk_router, "record_change_history", new=AsyncMock()),
    ):
        return await azk_router.create_arbeitszeitkonto_bewegung(
            request=_req(),
            data=ArbeitszeitkontoBewegungCreateRequest(
                user_id=target.id,
                vorgangsart="auszahlung",
                betrag=Decimal(betrag),
                gueltig_am=gueltig_am,
                periode_jahr=periode_jahr,
                grund="Rueckdatierte Auszahlung",
            ),
            current_user=_tok(_emp("admin")),
            tenant_id=TENANT,
            db=db,
        )


@pytest.mark.asyncio
async def test_azk_rueckdatierte_auszahlung_innerhalb_aller_jahresenden_erlaubt():
    # -5 h passt in jedes spaetere Jahresende (Engpass: 10 h) -> gebucht
    db = _FakeDb([_res(scalar=_emp("mitarbeiter")), *_JAHRESERFOLGE])
    res = await _azk_auszahlung(db, "-5.00", date(2031, 7, 1), 2031)
    assert res.betrag == Decimal("-5.00")
    assert len(db.added) == 1


@pytest.mark.asyncio
async def test_azk_auszahlung_grenzt_am_niedrigsten_spaeteren_jahresende():
    # 2031 zeigt +95 h, Ende 2032 ginge aber auf -10 h -> 422
    db = _FakeDb([_res(scalar=_emp("mitarbeiter")), *_JAHRESERFOLGE])
    with pytest.raises(HTTPException) as exc:
        await _azk_auszahlung(db, "-20.00", date(2031, 7, 2), 2031)
    assert exc.value.status_code == 422
    assert "Ende 2032" in exc.value.detail
    assert db.added == []


@pytest.mark.asyncio
async def test_azk_auszahlung_ohne_jahresdaten_nach_buchungsjahr_nimmt_letzten_stand():
    # Buchungsjahr 2033 liegt zwischen den Jahresenden: massgeblich ist der Stand davor (10 h)
    db = _FakeDb([_res(scalar=_emp("mitarbeiter")), *_JAHRESERFOLGE])
    with pytest.raises(HTTPException) as exc:
        await _azk_auszahlung(db, "-15.00", date(2033, 7, 2), 2033)
    assert exc.value.status_code == 422
    assert db.added == []


@pytest.mark.asyncio
async def test_urlaub_verfall_ueber_saldo_abgelehnt_422():
    admin = _emp("admin")
    target = _emp("mitarbeiter")
    # 6 Resttage, Verfall -7 -> 422
    db = _FakeDb([_res(scalar=target), _res(scalar=None)])
    with (
        patch.object(ub_router, "konto_holen", new=AsyncMock(return_value=SimpleNamespace(id=uuid4()))),
        patch.object(ub_router, "konto_stand", new=AsyncMock(return_value={"verbleibend_tage": 6.0})),
    ):
        with pytest.raises(HTTPException) as exc:
            await ub_router.create_urlaub_bewegung(
                request=_req(),
                data=UrlaubskontoBewegungCreateRequest(
                    user_id=target.id,
                    vorgangsart="verfall",
                    betrag=Decimal("-7.00"),
                    gueltig_am=date(2026, 3, 31),
                    grund="Verfall ueber Rest",
                ),
                current_user=_tok(admin),
                tenant_id=TENANT,
                db=db,
            )
    assert exc.value.status_code == 422
    assert "Verfall von 7,00 Tagen" in exc.value.detail
    assert db.added == []


@pytest.mark.asyncio
async def test_urlaub_auszahlung_rueckdatiert_zaehlt_verfallenen_uebertrag_nicht():
    admin = _emp("admin")
    target = _emp("mitarbeiter")
    heute = date.today()
    verfallen_am = heute - timedelta(days=10)

    async def stand_nach_stichtag(db, tenant_id, konto, stichtag=None):
        # vor dem Verfallstag zaehlt der Uebertrag (+5), heute nicht mehr
        wirksam = stichtag is not None and stichtag <= verfallen_am
        return {"verbleibend_tage": 15.0 if wirksam else 10.0}

    db = _FakeDb([_res(scalar=target), _res(scalar=None)])
    with (
        patch.object(ub_router, "konto_holen", new=AsyncMock(return_value=SimpleNamespace(id=uuid4()))),
        patch.object(ub_router, "konto_stand", new=stand_nach_stichtag),
    ):
        with pytest.raises(HTTPException) as exc:
            await ub_router.create_urlaub_bewegung(
                request=_req(),
                data=UrlaubskontoBewegungCreateRequest(
                    user_id=target.id,
                    vorgangsart="auszahlung",
                    betrag=Decimal("-15.00"),
                    gueltig_am=verfallen_am - timedelta(days=1),
                    grund="Auszahlung vor Verfall",
                ),
                current_user=_tok(admin),
                tenant_id=TENANT,
                db=db,
            )
    assert exc.value.status_code == 422
    assert db.added == []


@pytest.mark.parametrize(
    ("salden", "ab_jahr", "erwartet"),
    [
        ({}, 2031, (2031, Decimal("0.00"))),
        # Buchungsjahr vor allen Jahren mit Daten: es gilt der Stand 0
        ({2032: Decimal("5.00")}, 2031, (2031, Decimal("0.00"))),
        # Buchungsjahr hinter allen Jahren mit Daten: der letzte Stand gilt weiter
        ({2031: Decimal("5.00")}, 2033, (2033, Decimal("5.00"))),
        ({2031: Decimal("10.00"), 2032: Decimal("3.00"), 2033: Decimal("7.00")}, 2031, (2032, Decimal("3.00"))),
        # Gleichstand: das fruehere Jahr ist der Engpass
        ({2031: Decimal("4.00"), 2033: Decimal("4.00")}, 2031, (2031, Decimal("4.00"))),
        ({2031: Decimal("-2.00")}, 2031, (2031, Decimal("-2.00"))),
    ],
)
def test_engster_jahresende(salden, ab_jahr, erwartet):
    assert engster_jahresende(salden, ab_jahr) == erwartet
