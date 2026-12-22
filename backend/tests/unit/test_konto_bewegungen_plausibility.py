"""Unit-Tests fuer Vorzeichen- und Saldo-Plausibilitaet auf Kontobewegungen (#104)."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request

from app.routers import arbeitszeitkonto as azk_router
from app.routers import urlaubskonten_bewegungen as ub_router
from app.schemas.arbeitszeitkonto import ArbeitszeitkontoBewegungCreateRequest
from app.schemas.urlaubskonto import UrlaubskontoBewegungCreateRequest

TENANT = uuid4()


def _emp(rolle: str = "admin"):
    return SimpleNamespace(
        id=uuid4(),
        tenant_id=TENANT,
        rolle=rolle,
        is_active=True,
        abteilung="Bau",
    )


def _tok(emp):
    return SimpleNamespace(
        user_id=emp.id,
        tenant_id=TENANT,
        mitarbeiter=emp,
        role=emp.rolle,
    )


def _req() -> Request:
    return Request({"type": "http", "method": "POST", "path": "/test", "headers": []})


def _res(scalar=None):
    r = MagicMock()
    r.scalar_one_or_none.return_value = scalar
    return r


def _rows(paare):
    r = MagicMock()
    r.all.return_value = list(paare)
    return r


class _FakeDb:
    def __init__(self, results):
        self._results = list(results)
        self.added = []

    async def execute(self, _stmt):
        return self._results.pop(0)

    def add(self, obj):
        self.added.append(obj)

    async def flush(self):
        for obj in self.added:
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()

    async def commit(self):
        return None


@pytest.mark.parametrize(
    ("vorgangsart", "betrag", "ok"),
    [
        ("auszahlung", "-5.00", True),
        ("auszahlung", "5.00", False),
        ("auszahlung", "0", False),
        ("korrektur", "4.50", True),
        ("korrektur", "-4.50", True),
        ("korrektur", "0", False),
        # auf 0,00 gerundet: bestaende die Pruefung, waere im Ledger aber eine Nullbuchung
        ("auszahlung", "-0.001", False),
        ("korrektur", "0.004", False),
        ("auszahlung", "-0.01", True),
    ],
)
def test_arbeitszeitkonto_vorzeichen_regeln(vorgangsart, betrag, ok):
    kwargs = dict(
        user_id=uuid4(),
        vorgangsart=vorgangsart,
        betrag=Decimal(betrag),
        gueltig_am=date(2026, 6, 1),
        grund="Test Buchung",
    )
    if ok:
        req = ArbeitszeitkontoBewegungCreateRequest(**kwargs)
        assert req.betrag == Decimal(betrag)
    else:
        with pytest.raises(ValidationError):
            ArbeitszeitkontoBewegungCreateRequest(**kwargs)


@pytest.mark.parametrize(
    ("vorgangsart", "betrag", "ok"),
    [
        ("auszahlung", "-2.00", True),
        ("auszahlung", "2.00", False),
        ("verfall", "-2.00", True),
        ("verfall", "2.00", False),
        ("uebertrag", "2.00", True),
        ("uebertrag", "-2.00", False),
        ("korrektur", "1.50", True),
        ("korrektur", "-1.50", True),
        ("korrektur", "0", False),
        ("uebertrag", "0.004", False),
        ("verfall", "-0.001", False),
        ("uebertrag", "0.01", True),
    ],
)
def test_urlaubskonto_vorzeichen_regeln(vorgangsart, betrag, ok):
    kwargs = dict(
        user_id=uuid4(),
        vorgangsart=vorgangsart,
        betrag=Decimal(betrag),
        gueltig_am=date(2026, 6, 1),
        grund="Test Urlaubsbuchung",
    )
    if ok:
        req = UrlaubskontoBewegungCreateRequest(**kwargs)
        assert req.betrag == Decimal(betrag)
    else:
        with pytest.raises(ValidationError):
            UrlaubskontoBewegungCreateRequest(**kwargs)


@pytest.mark.asyncio
async def test_azk_auszahlung_ueber_saldo_abgelehnt_422():
    admin = _emp("admin")
    target = _emp("mitarbeiter")
    # 0 h Saldo, Auszahlung -1000 h -> 422
    db = _FakeDb([_res(scalar=target), _res(scalar=None), _rows([]), _rows([])])
    with pytest.raises(HTTPException) as exc:
        await azk_router.create_arbeitszeitkonto_bewegung(
            request=_req(),
            data=ArbeitszeitkontoBewegungCreateRequest(
                user_id=target.id,
                vorgangsart="auszahlung",
                betrag=Decimal("-1000.00"),
                gueltig_am=date(2026, 6, 1),
                grund="Zu hohe Auszahlung",
            ),
            current_user=_tok(admin),
            tenant_id=TENANT,
            db=db,
        )
    assert exc.value.status_code == 422
    assert "überschreitet den verfügbaren Überstunden-Saldo" in exc.value.detail
    assert db.added == []


@pytest.mark.asyncio
async def test_azk_auszahlung_innerhalb_saldo_erlaubt_201():
    admin = _emp("admin")
    target = _emp("mitarbeiter")
    # +12 h erarbeitet, 0 Bewegungen, Auszahlung -12 h -> OK
    db = _FakeDb([_res(scalar=target), _res(scalar=None), _rows([(2026, Decimal("12.00"))]), _rows([])])
    with (
        patch.object(azk_router.AuditRepo, "log", new=AsyncMock()),
        patch.object(azk_router, "record_change_history", new=AsyncMock()),
    ):
        res = await azk_router.create_arbeitszeitkonto_bewegung(
            request=_req(),
            data=ArbeitszeitkontoBewegungCreateRequest(
                user_id=target.id,
                vorgangsart="auszahlung",
                betrag=Decimal("-12.00"),
                gueltig_am=date(2026, 6, 1),
                grund="Auszahlung Juni",
            ),
            current_user=_tok(admin),
            tenant_id=TENANT,
            db=db,
        )
    assert res.betrag == Decimal("-12.00")


@pytest.mark.asyncio
async def test_urlaub_auszahlung_ueber_saldo_abgelehnt_422_und_erlaubt_innerhalb():
    admin = _emp("admin")
    target = _emp("mitarbeiter")
    # Mit Konto aber 0 Resttagen -> -5 Tage Auszahlung abgelehnt
    db_fail = _FakeDb([_res(scalar=target), _res(scalar=None)])
    with (
        patch.object(ub_router, "konto_holen", new=AsyncMock(return_value=SimpleNamespace(id=uuid4()))),
        patch.object(ub_router, "konto_stand", new=AsyncMock(return_value={"verbleibend_tage": 0.0})),
    ):
        with pytest.raises(HTTPException) as exc:
            await ub_router.create_urlaub_bewegung(
                request=_req(),
                data=UrlaubskontoBewegungCreateRequest(
                    user_id=target.id,
                    vorgangsart="auszahlung",
                    betrag=Decimal("-5.00"),
                    gueltig_am=date(2026, 6, 1),
                    grund="Auszahlung ohne Guthaben",
                ),
                current_user=_tok(admin),
                tenant_id=TENANT,
                db=db_fail,
            )
    assert exc.value.status_code == 422
    assert "überschreitet den verfügbaren Urlaubs-Saldo" in exc.value.detail
    assert db_fail.added == []

    # Mit Konto und 10 Resttagen -> -5 Tage erlaubt
    db_ok = _FakeDb([_res(scalar=target), _res(scalar=None)])
    with (
        patch.object(ub_router, "konto_holen", new=AsyncMock(return_value=SimpleNamespace(id=uuid4()))),
        patch.object(ub_router, "konto_stand", new=AsyncMock(return_value={"verbleibend_tage": 10.0})),
        patch.object(ub_router.AuditRepo, "log", new=AsyncMock()),
        patch.object(ub_router, "record_change_history", new=AsyncMock()),
    ):
        res = await ub_router.create_urlaub_bewegung(
            request=_req(),
            data=UrlaubskontoBewegungCreateRequest(
                user_id=target.id,
                vorgangsart="auszahlung",
                betrag=Decimal("-5.00"),
                gueltig_am=date(2026, 6, 1),
                grund="Abgeltung Urlaub",
            ),
            current_user=_tok(admin),
            tenant_id=TENANT,
            db=db_ok,
        )
    assert res.betrag == Decimal("-5.00")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("vorgangsart", "betrag"),
    [
        ("korrektur", "4.00"),
        ("verfall", "-2.00"),
        ("uebertrag", "2.00"),
        ("auszahlung", "-1.00"),
    ],
)
async def test_urlaub_buchung_ohne_konto_abgelehnt_422(vorgangsart, betrag):
    """#274: Ohne Urlaubskonto fuer das Jahr darf keine Ledger-Buchung gespeichert werden."""
    admin = _emp("admin")
    target = _emp("mitarbeiter")
    db = _FakeDb([_res(scalar=target), _res(scalar=None)])
    with patch.object(ub_router, "konto_holen", new=AsyncMock(return_value=None)):
        with pytest.raises(HTTPException) as exc:
            await ub_router.create_urlaub_bewegung(
                request=_req(),
                data=UrlaubskontoBewegungCreateRequest(
                    user_id=target.id,
                    vorgangsart=vorgangsart,
                    betrag=Decimal(betrag),
                    gueltig_am=date(2026, 6, 1),
                    periode_jahr=2026,
                    grund="Buchung ohne Konto",
                ),
                current_user=_tok(admin),
                tenant_id=TENANT,
                db=db,
            )
    assert exc.value.status_code == 422
    assert "Kein Urlaubskonto für dieses Jahr (2026) vorhanden" in exc.value.detail
    assert db.added == []


@pytest.mark.parametrize(
    ("betrag",),
    [
        ("12.345",),
        ("-7.123",),
        ("0.001",),
        ("-0.009",),
    ],
)
def test_urlaubskonto_betrag_mehr_als_zwei_nachkommastellen_abgelehnt(betrag):
    """#269: Mehr als zwei Nachkommastellen werden mit 422 abgelehnt, kein stilles Runden."""
    kwargs = dict(
        user_id=uuid4(),
        vorgangsart="korrektur",
        betrag=Decimal(betrag),
        gueltig_am=date(2026, 6, 1),
        grund="Zu viele Nachkommastellen",
    )
    with pytest.raises(ValidationError):
        UrlaubskontoBewegungCreateRequest(**kwargs)


@pytest.mark.parametrize(
    ("gueltig_am",),
    [
        (date(1999, 12, 31),),
        (date(2101, 1, 1),),
    ],
)
def test_urlaubskonto_gueltig_am_auhalb_grenze_abgelehnt(gueltig_am):
    """#269: gueltig_am muss zwischen 2000-01-01 und 2100-12-31 liegen."""
    with pytest.raises(ValidationError):
        UrlaubskontoBewegungCreateRequest(
            user_id=uuid4(),
            vorgangsart="korrektur",
            betrag=Decimal("2.00"),
            gueltig_am=gueltig_am,
            grund="Datum ausserhalb der Grenzen",
        )


def test_urlaubskonto_periode_jahr_muss_zu_gueltig_am_passen():
    """#271: periode_jahr muss zum Jahr von gueltig_am passen."""
    with pytest.raises(ValidationError):
        UrlaubskontoBewegungCreateRequest(
            user_id=uuid4(),
            vorgangsart="korrektur",
            betrag=Decimal("2.00"),
            gueltig_am=date(2026, 6, 1),
            periode_jahr=2025,
            grund="Jahr passt nicht",
        )


def test_urlaubskonto_periode_monat_muss_zu_gueltig_am_passen():
    """#271: periode_monat muss zum Monat von gueltig_am passen."""
    with pytest.raises(ValidationError):
        UrlaubskontoBewegungCreateRequest(
            user_id=uuid4(),
            vorgangsart="korrektur",
            betrag=Decimal("2.00"),
            gueltig_am=date(2026, 6, 1),
            periode_monat=7,
            grund="Monat passt nicht",
        )


def test_urlaubskonto_fehlende_periode_wird_aus_datum_abgeleitet():
    """#271: Fehlende periode_jahr/periode_monat werden aus gueltig_am bestimmt."""
    req = UrlaubskontoBewegungCreateRequest(
        user_id=uuid4(),
        vorgangsart="korrektur",
        betrag=Decimal("2.00"),
        gueltig_am=date(2026, 6, 1),
        grund="Periode aus Datum",
    )
    assert req.periode_jahr == 2026
    assert req.periode_monat == 6
