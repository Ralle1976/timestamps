"""Tests fuer durchgaengige Auslands-Zeitzonen-Felder in Sachbearbeiter-DTOs."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.models.mitarbeiter import Mitarbeiter
from app.models.zeiteintrag import Zeiteintrag
from app.schemas.analytics import ZeitkarteTagOut
from app.schemas.gps import GpsWegpunktItem
from app.schemas.korrektur import KorrekturZeiteintragKurz
from app.services.korrektur_service import _entry_kurz
from app.services.zeitkarte_layers import lade_zeitkarte_layers


def test_korrektur_and_gps_dto_expose_event_timezone():
    entry = Zeiteintrag(
        id=uuid4(),
        tenant_id=uuid4(),
        user_id=uuid4(),
        typ="kommen",
        timestamp=datetime(2026, 12, 12, 1, 0, tzinfo=timezone.utc),
        timestamp_gerundet=datetime(2026, 12, 12, 1, 0, tzinfo=timezone.utc),
        notiz="Bali Baustelle",
        is_storniert=False,
        herkunft="stempel",
        event_timezone="Asia/Makassar",
    )
    kurz = _entry_kurz(entry)
    assert isinstance(kurz, KorrekturZeiteintragKurz)
    assert kurz.event_timezone == "Asia/Makassar"

    wp = GpsWegpunktItem(
        id="ze-1",
        quelle="zeiteintrag",
        ereignis_typ="kommen",
        timestamp=entry.timestamp,
        event_timezone="Asia/Makassar",
    )
    assert wp.event_timezone == "Asia/Makassar"


@pytest.mark.asyncio
async def test_zeitkarte_layers_computes_abroad_local_and_berlin_times():
    tenant_id = uuid4()
    user = Mitarbeiter(
        id=uuid4(),
        tenant_id=tenant_id,
        name="Petra Schulz",
        email="petra@example.com",
        password_hash="h",
        rolle="mitarbeiter",
    )
    # 07:00 UTC+8 Bali = 23:00 UTC (Vortag) bzw. 00:00 Berlin CET
    bali_in = datetime(2026, 12, 12, 8, 0, tzinfo=ZoneInfo("Asia/Makassar"))
    bali_out = datetime(2026, 12, 12, 16, 30, tzinfo=ZoneInfo("Asia/Makassar"))
    raw_entries = [
        Zeiteintrag(
            id=uuid4(),
            tenant_id=tenant_id,
            user_id=user.id,
            typ="kommen",
            timestamp=bali_in,
            timestamp_gerundet=bali_in,
            event_timezone="Asia/Makassar",
        ),
        Zeiteintrag(
            id=uuid4(),
            tenant_id=tenant_id,
            user_id=user.id,
            typ="gehen",
            timestamp=bali_out,
            timestamp_gerundet=bali_out,
            event_timezone="Asia/Makassar",
        ),
    ]

    class _FakeScalar:
        def __init__(self, rows):
            self._rows = rows

        def scalars(self):
            return self

        def all(self):
            return list(self._rows)

        def scalar_one_or_none(self):
            return self._rows[0] if self._rows else None

    calls = [
        _FakeScalar(raw_entries),  # Zeiteintrag
        _FakeScalar([]),           # Zeitbuchung
        _FakeScalar([]),           # AutoPauseKonflikt
        _FakeScalar([]),           # Urlaubskonto
        _FakeScalar([]),           # MonatsRetroDelta
    ]

    class _FakeDb:
        async def execute(self, _stmt):
            return calls.pop(0) if calls else _FakeScalar([])

    layers = await lade_zeitkarte_layers(
        _FakeDb(),
        tenant_id=tenant_id,
        ziel=user,
        von=date(2026, 12, 12),
        bis=date(2026, 12, 12),
        sum_soll=Decimal("8.00"),
        sum_ist=Decimal("8.50"),
        sum_saldo=Decimal("0.50"),
        vortrag_stunden=Decimal("0.00"),
        urlaub_tage=0,
    )
    metrics = layers["raw_metrics_by_day"][date(2026, 12, 12)]
    assert metrics["event_timezones"] == ["Asia/Makassar"]
    assert metrics["ortszeit_kommen"] == "08:00"
    assert metrics["ortszeit_gehen"] == "16:30"
    assert metrics["roh_kommen"] == "01:00"
    assert metrics["roh_gehen"] == "09:30"

    dto = ZeitkarteTagOut(
        datum=date(2026, 12, 12),
        wochentag="Sa",
        ist_wochenende=True,
        ist_feiertag=False,
        pause_minuten=0,
        soll_stunden=0.0,
        ist_stunden=8.5,
        saldo_stunden=8.5,
        nacht_stunden=0.0,
        sonntag_stunden=0.0,
        feiertag_stunden=0.0,
        status_typ="arbeit",
        status_kuerzel="A",
        status_label="Arbeit",
        lohn_wertung="Regulär",
        event_timezones=metrics["event_timezones"],
        ortszeit_kommen=metrics["ortszeit_kommen"],
        ortszeit_gehen=metrics["ortszeit_gehen"],
    )
    assert dto.event_timezones == ["Asia/Makassar"]
    assert dto.ortszeit_kommen == "08:00"
