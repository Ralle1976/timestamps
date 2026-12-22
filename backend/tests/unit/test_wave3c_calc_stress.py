"""Wave 3C Stress & Regression Suite: Zeitzonen, Mitternachtssplit, DST, 16 Bundeslaender,
MitarbeiterZeitmodell-Urlaub, Historische Stundensaetze & Demo-Seed Vollstaendigkeit.
"""
from __future__ import annotations

import ast
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

_TIMESTAMPS_ROOT = Path(__file__).resolve().parents[3]
_SCRIPTS = _TIMESTAMPS_ROOT / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import seed_demo  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.domain.calc_engine import (  # noqa: E402
    BlockingCode,
    ClockEventType,
    ComplianceStatus,
    HolidayCalendarSpec,
    PayrollPeriodStatus,
    RawClockEvent,
    RuleSnapshot,
    TarifRateSlice,
    partition_slices,
    resolve_active_slice,
    run_calculation_pipeline,
)
from app.models.antrag import Antrag  # noqa: E402
from app.models.auftrag import Auftrag  # noqa: E402
from app.models.aussendienst import AussendienstBuchung  # noqa: E402
from app.models.kolonne import Kolonne  # noqa: E402
from app.models.korrektur_antrag import KorrekturAntrag  # noqa: E402
from app.models.mitarbeiter import Mitarbeiter  # noqa: E402
from app.models.planung_eintrag import PlanEintrag  # noqa: E402
from app.models.qualifikation import Qualifikation, QualifikationSatz  # noqa: E402
from app.models.regiebericht import Regiebericht  # noqa: E402
from app.models.saetze import MitarbeiterStundensatz  # noqa: E402
from app.models.urlaubskonto import Urlaubskonto  # noqa: E402
from app.models.zeitbuchung import Zeitbuchung  # noqa: E402
from app.models.zeiteintrag import Zeiteintrag  # noqa: E402
from app.services.feiertagskalender import (  # noqa: E402
    arbeitstage_fuer_zeitraum,
    feiertage_bundesland,
    feiertage_fuer_jahr,
    feiertage_fuer_zeitraum,
    ist_betriebsferien,
    regionen,
)
from app.services.ist_abgleich_bridge import berechne_tag_10_stufen  # noqa: E402
from app.services.ist_abgleich_tag import berechne_tages_anteile_nach_tz  # noqa: E402
from app.services.urlaubskonto_engine import (  # noqa: E402
    anteiliger_anspruch,
    anteiliger_anspruch_wochenmodell,
    arbeitstage_aus_zeitmodell,
    arbeitstage_im_zeitraum,
)
from app.services.urlaubskonto_service import konto_stand  # noqa: E402
from app.utils.schichtpaarung import (  # noqa: E402
    lokales_datum_in_tz,
    resolve_zeitzone,
    schichten_nach_tag,
    split_schicht_nach_tag,
)


def _utc(y: int, m: int, d: int, hh: int, mm: int = 0) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=timezone.utc)


def _ev(
    eid: str,
    etype: ClockEventType,
    ts_utc: datetime,
    *,
    tz: str = "Europe/Berlin",
    order_id: str | None = None,
) -> RawClockEvent:
    return RawClockEvent(
        event_id=eid,
        employee_id="EMP-STRESS",
        event_type=etype,
        occurred_at_utc=ts_utc,
        event_timezone=tz,
        order_id=order_id,
    )


# =============================================================================
# 1. Auslands-Zeitzone (event_timezone), Mitternachtssplit & 23h/25h DST
# =============================================================================


def test_lokales_datum_in_tz_fallbacks_und_ungueltig():
    ts = _utc(2026, 6, 15, 22, 30)  # Berlin 2026-06-16 00:30 CEST
    assert lokales_datum_in_tz(ts, None) == date(2026, 6, 16)
    assert lokales_datum_in_tz(ts, "") == date(2026, 6, 16)
    assert lokales_datum_in_tz(ts, "   ") == date(2026, 6, 16)
    assert lokales_datum_in_tz(ts, "Europe/London") == date(2026, 6, 15)

    with pytest.raises(ValueError, match="Ungueltige Zeitzone"):
        lokales_datum_in_tz(ts, "Invalid/Zone_XYZ")

    assert lokales_datum_in_tz(ts, "Invalid/Zone_XYZ", fallback_on_invalid=True) == date(2026, 6, 16)
    assert resolve_zeitzone(None).key == "Europe/Berlin"


@pytest.mark.parametrize(
    ("ts_utc", "tz_name", "expected_local_date"),
    [
        # New York EDT (UTC-4): 02:30 UTC == 22:30 Vortag
        (_utc(2026, 6, 16, 2, 30), "America/New_York", date(2026, 6, 15)),
        # Tokyo JST (UTC+9): 15:30 UTC == 00:30 Folgetag
        (_utc(2026, 6, 14, 15, 30), "Asia/Tokyo", date(2026, 6, 15)),
        # Athens EEST (UTC+3): 21:15 UTC == 00:15 Folgetag (Berlin ist noch 23:15 Vortag)
        (_utc(2026, 6, 14, 21, 15), "Europe/Athens", date(2026, 6, 15)),
        # London BST (UTC+1): 22:15 UTC == 23:15 selber Tag (Berlin ist schon 00:15 Folgetag)
        (_utc(2026, 6, 15, 22, 15), "Europe/London", date(2026, 6, 15)),
    ],
)
def test_auslands_tagesgrenze_nahe_utc_mitternacht(ts_utc: datetime, tz_name: str, expected_local_date: date):
    assert lokales_datum_in_tz(ts_utc, tz_name) == expected_local_date

    entries = [
        SimpleNamespace(typ="kommen", timestamp=ts_utc, event_timezone=tz_name),
        SimpleNamespace(typ="gehen", timestamp=ts_utc + timedelta(hours=8), event_timezone=tz_name),
    ]
    nach_tag, anomalien = schichten_nach_tag(entries)
    assert not anomalien
    assert list(nach_tag.keys()) == [expected_local_date]


def test_mitternachtssplit_ausland_und_deutsche_dst_23h_25h():
    # America/New_York: 2026-06-15 22:00 EDT (02:00Z 16.06) -> 2026-06-16 02:00 EDT (06:00Z 16.06)
    ny_segs = split_schicht_nach_tag(_utc(2026, 6, 16, 2, 0), _utc(2026, 6, 16, 6, 0), "America/New_York")
    assert [(d, int((e - s).total_seconds() // 60)) for d, s, e in ny_segs] == [
        (date(2026, 6, 15), 120),
        (date(2026, 6, 16), 120),
    ]

    # Deutscher 23h-Tag (Sommerzeitumstellung 2026-03-29): 00:00 CET -> 24:00 CEST = 1380 min
    berlin = ZoneInfo("Europe/Berlin")
    s_23 = datetime(2026, 3, 29, 0, 0, tzinfo=berlin)
    e_23 = datetime(2026, 3, 30, 0, 0, tzinfo=berlin)
    anteile_23 = berechne_tages_anteile_nach_tz(
        schichten=[(s_23, e_23)], pausen=[], event_timezone="Europe/Berlin"
    )
    assert anteile_23 == {date(2026, 3, 29): {"brutto_sek": 23 * 3600, "pausen_sek": 0, "netto_sek": 23 * 3600}}

    # Deutscher 25h-Tag (Winterzeitumstellung 2026-10-25): 00:00 CEST -> 24:00 CET = 1500 min
    s_25 = datetime(2026, 10, 25, 0, 0, tzinfo=berlin)
    e_25 = datetime(2026, 10, 26, 0, 0, tzinfo=berlin)
    anteile_25 = berechne_tages_anteile_nach_tz(
        schichten=[(s_25, e_25)], pausen=[], event_timezone="Europe/Berlin"
    )
    assert anteile_25 == {date(2026, 10, 25): {"brutto_sek": 25 * 3600, "pausen_sek": 0, "netto_sek": 25 * 3600}}


def test_calc_engine_10_stufen_auslands_nachtschicht_new_york_mitternacht_sfn_und_bridge():
    # New York 2026-06-15 22:00 EDT (= 2026-06-16 02:00 UTC) bis 2026-06-16 06:00 EDT (= 10:00 UTC)
    # Mit 30 Min Pause 02:00-02:30 EDT (= 06:00-06:30 UTC) => 450 Min netto (7,5h)
    snap = RuleSnapshot(
        rule_model_id="STRESS-NY",
        rule_snapshot_version=1,
        effective_from=date(2026, 6, 1),
        hourly_wage_eur=Decimal("24.00"),
    )
    events = (
        _ev("e1", ClockEventType.CLOCK_IN, _utc(2026, 6, 16, 2, 0), tz="America/New_York", order_id="ORD-NY"),
        _ev("e2", ClockEventType.BREAK_START, _utc(2026, 6, 16, 6, 0), tz="America/New_York"),
        _ev("e3", ClockEventType.BREAK_END, _utc(2026, 6, 16, 6, 30), tz="America/New_York"),
        _ev("e4", ClockEventType.CLOCK_OUT, _utc(2026, 6, 16, 10, 0), tz="America/New_York"),
    )
    res = run_calculation_pipeline(
        payroll_period_id="2026-06",
        employee_id="EMP-NY",
        raw_events=events,
        rule_snapshot=snap,
        holiday_calendar=HolidayCalendarSpec(default_region_code="DE-NW"),
    )
    assert len(res.day_results) == 1
    dr = res.day_results[0]
    assert dr.work_date == date(2026, 6, 15)
    assert dr.event_timezone == "America/New_York"
    assert dr.paid_net_min == 450
    assert dr.compliance_status == ComplianceStatus.GREEN
    # Slices muessen an NY-Mitternacht (04:00 UTC) gesplittet sein: 2026-06-15 (25%) & 2026-06-16 (40% + 25%)
    slice_dates = {sl.local_date for sl in dr.calendar_slices}
    assert slice_dates == {date(2026, 6, 15), date(2026, 6, 16)}
    assert dr.sfn.night_25_min == 240  # 22-24 (120m) + 04-06 (120m)
    assert dr.sfn.core_night_40_min == 210  # 00-04 (240m) minus 30m Pause (02:00-02:30)

    # Bridge-Gegentest mit denselben Events auf Tag 2026-06-15
    legacy_events = [
        SimpleNamespace(typ="kommen", timestamp=_utc(2026, 6, 16, 2, 0), event_timezone="America/New_York"),
        SimpleNamespace(typ="pause_start", timestamp=_utc(2026, 6, 16, 6, 0), event_timezone="America/New_York"),
        SimpleNamespace(typ="pause_ende", timestamp=_utc(2026, 6, 16, 6, 30), event_timezone="America/New_York"),
        SimpleNamespace(typ="gehen", timestamp=_utc(2026, 6, 16, 10, 0), event_timezone="America/New_York"),
    ]
    bridge = berechne_tag_10_stufen(legacy_events, date(2026, 6, 15))
    assert bridge.tag_ergebnis["schicht_start"] == _utc(2026, 6, 16, 2, 0)
    assert bridge.tag_ergebnis["schicht_ende"] == _utc(2026, 6, 16, 10, 0)
    assert bridge.tag_ergebnis["ist_netto_minuten"] == 450
    assert bridge.tag_ergebnis["event_timezone"] == "America/New_York"


def test_calc_engine_arbzg_10h_und_11h_ruhezeit_in_auslands_tz_und_dst_23h_25h():
    snap = RuleSnapshot(
        rule_model_id="STRESS-ARBZG",
        rule_snapshot_version=1,
        effective_from=date(2026, 3, 1),
    )
    # 1) >10h netto in Asia/Tokyo -> ARBZG_MAX_10H_EXCEEDED + RED
    # 2) Folgeschicht mit nur 10h Ruhezeit -> ARBZG_REST_UNDER_11H + RED
    tokyo_events = (
        _ev("t1", ClockEventType.CLOCK_IN, _utc(2026, 6, 14, 23, 0), tz="Asia/Tokyo"),  # 15.06 08:00 JST
        _ev("t2", ClockEventType.BREAK_START, _utc(2026, 6, 15, 3, 0), tz="Asia/Tokyo"),
        _ev("t3", ClockEventType.BREAK_END, _utc(2026, 6, 15, 3, 45), tz="Asia/Tokyo"),
        _ev("t4", ClockEventType.CLOCK_OUT, _utc(2026, 6, 15, 10, 15), tz="Asia/Tokyo"),  # 10h30m netto
        _ev("t5", ClockEventType.CLOCK_IN, _utc(2026, 6, 15, 20, 15), tz="Asia/Tokyo"),  # 10h Ruhezeit (<11h), 16.06 05:15 JST
        _ev("t6", ClockEventType.CLOCK_OUT, _utc(2026, 6, 16, 1, 15), tz="Asia/Tokyo"),
    )
    res = run_calculation_pipeline(
        payroll_period_id="2026-06",
        employee_id="EMP-TYO",
        raw_events=tokyo_events,
        rule_snapshot=snap,
    )
    assert [d.work_date for d in res.day_results] == [date(2026, 6, 15), date(2026, 6, 16)]
    codes_day1 = {b.code for b in res.day_results[0].blocking_items}
    codes_day2 = {b.code for b in res.day_results[1].blocking_items}
    assert BlockingCode.ARBZG_MAX_10H_EXCEEDED in codes_day1
    assert BlockingCode.ARBZG_REST_UNDER_11H in codes_day2

    # 23h-DST-Nachtschicht 2026-03-28 22:00 CET -> 2026-03-29 06:00 CEST = exakt 7h (420 Min)
    berlin = ZoneInfo("Europe/Berlin")
    dst23 = (
        _ev("d1", ClockEventType.CLOCK_IN, datetime(2026, 3, 28, 22, 0, tzinfo=berlin).astimezone(timezone.utc)),
        _ev("d2", ClockEventType.BREAK_START, datetime(2026, 3, 29, 1, 0, tzinfo=berlin).astimezone(timezone.utc)),
        _ev("d3", ClockEventType.BREAK_END, datetime(2026, 3, 29, 1, 30, tzinfo=berlin).astimezone(timezone.utc)),
        _ev("d4", ClockEventType.CLOCK_OUT, datetime(2026, 3, 29, 6, 0, tzinfo=berlin).astimezone(timezone.utc)),
    )
    res_23 = run_calculation_pipeline(
        payroll_period_id="2026-03",
        employee_id="EMP-DST23",
        raw_events=dst23,
        rule_snapshot=snap,
    )
    assert res_23.day_results[0].raw_presence_min == 420
    assert res_23.day_results[0].paid_net_min == 390

    # 25h-DST-Nachtschicht 2026-10-24 22:00 CEST -> 2026-10-25 06:00 CET = exakt 9h (540 Min)
    dst25 = (
        _ev("e25_1", ClockEventType.CLOCK_IN, datetime(2026, 10, 24, 22, 0, tzinfo=berlin, fold=0).astimezone(timezone.utc)),
        _ev("e25_2", ClockEventType.BREAK_START, datetime(2026, 10, 25, 1, 0, tzinfo=berlin, fold=0).astimezone(timezone.utc)),
        _ev("e25_3", ClockEventType.BREAK_END, datetime(2026, 10, 25, 1, 45, tzinfo=berlin, fold=0).astimezone(timezone.utc)),
        _ev("e25_4", ClockEventType.CLOCK_OUT, datetime(2026, 10, 25, 6, 0, tzinfo=berlin, fold=1).astimezone(timezone.utc)),
    )
    res_25 = run_calculation_pipeline(
        payroll_period_id="2026-10",
        employee_id="EMP-DST25",
        raw_events=dst25,
        rule_snapshot=snap,
    )
    assert res_25.day_results[0].raw_presence_min == 540
    assert res_25.day_results[0].paid_net_min == 495

    # Europe/Athens & Europe/London in Pipeline nahe UTC-Mitternacht
    athens_res = run_calculation_pipeline(
        payroll_period_id="2026-06",
        employee_id="EMP-ATH",
        raw_events=(
            _ev("a1", ClockEventType.CLOCK_IN, _utc(2026, 6, 14, 21, 15), tz="Europe/Athens"),
            _ev("a2", ClockEventType.CLOCK_OUT, _utc(2026, 6, 15, 2, 15), tz="Europe/Athens"),
        ),
        rule_snapshot=snap,
    )
    assert athens_res.day_results[0].work_date == date(2026, 6, 15)
    assert athens_res.day_results[0].event_timezone == "Europe/Athens"

    london_res = run_calculation_pipeline(
        payroll_period_id="2026-06",
        employee_id="EMP-LON",
        raw_events=(
            _ev("l1", ClockEventType.CLOCK_IN, _utc(2026, 6, 15, 22, 15), tz="Europe/London"),
            _ev("l2", ClockEventType.CLOCK_OUT, _utc(2026, 6, 16, 3, 15), tz="Europe/London"),
        ),
        rule_snapshot=snap,
    )
    assert london_res.day_results[0].work_date == date(2026, 6, 15)
    assert london_res.day_results[0].event_timezone == "Europe/London"


# =============================================================================
# 2. Alle 16 Bundeslaender Feiertage, Schaltjahr & MitarbeiterZeitmodell-Urlaub
# =============================================================================


def test_alle_16_bundeslaender_feiertage_und_urlaubsabzug_stress():
    de_codes = [c for c in regionen() if c.startswith("de-")]
    assert len(de_codes) == 16
    werk_mo_fr = frozenset({0, 1, 2, 3, 4})

    for code in de_codes:
        feiertage = feiertage_fuer_jahr(code, 2026)
        namen = {f.bezeichnung for f in feiertage}
        assert {"Neujahr", "Karfreitag", "Ostermontag", "Tag der Arbeit", "Christi Himmelfahrt", "Pfingstmontag", "Tag der Deutschen Einheit", "1. Weihnachtstag", "2. Weihnachtstag"} <= namen

        # Fronleichnam-Woche (2026-06-01..2026-06-05, Do 04.06. Fronleichnam)
        abzug_fronleichnam = arbeitstage_fuer_zeitraum(
            date(2026, 6, 1), date(2026, 6, 5), werk_mo_fr, feiertage
        )
        if code in ("de-bw", "de-by", "de-he", "de-nw", "de-rp", "de-sl"):
            assert abzug_fronleichnam == Decimal("4"), code
        else:
            assert abzug_fronleichnam == Decimal("5"), code

    # Spezifische Laenderfeiertage: HB Reformationstag, MV Frauentag, SN Buss-&Bettag, BY Augsburger Friedensfest
    assert date(2026, 10, 31) in feiertage_bundesland(2026, "HB")
    assert date(2026, 3, 8) in feiertage_bundesland(2026, "MV")
    assert date(2022, 3, 8) not in feiertage_bundesland(2022, "MV")
    for yr in (2024, 2025, 2026, 2027, 2028):
        sn = feiertage_bundesland(yr, "SN")
        buss = [d for d, n in sn.items() if n == "Buß- und Bettag"]
        assert len(buss) == 1 and buss[0].weekday() == 2 and date(yr, 11, 16) <= buss[0] <= date(yr, 11, 22)

    by_augsburg = {f.datum: f for f in feiertage_fuer_jahr("de-by", 2026, augsburg_friedensfest=True)}
    assert date(2026, 8, 8) in by_augsburg
    assert by_augsburg[date(2026, 8, 8)].bezeichnung == "Augsburger Friedensfest"


def test_schaltjahr_29_februar_und_jahreswechsel_feiertage():
    # Schaltjahr 2024: 26.02. (Mo) bis 01.03. (Fr) = 5 Arbeitstage inkl. 29.02.
    assert arbeitstage_fuer_zeitraum(
        date(2024, 2, 26), date(2024, 3, 1), frozenset({0, 1, 2, 3, 4}), []
    ) == Decimal("5")
    assert anteiliger_anspruch(Decimal("24"), 2024, date(2024, 2, 1), date(2024, 2, 29)) == Decimal("2.0")

    # Jahresuebergreifende Feiertage (Weihnachten 2025 -> Neujahr 2026)
    span_feiertage = feiertage_fuer_zeitraum("de-nw", date(2025, 12, 24), date(2026, 1, 2))
    assert any(f.datum == date(2025, 12, 25) for f in span_feiertage)
    assert any(f.datum == date(2026, 1, 1) for f in span_feiertage)

    # ist_betriebsferien sicher gegen datetime-Instanzen
    assert ist_betriebsferien([{"von": datetime(2026, 7, 20, 8, 0), "bis": "2026-07-24"}], date(2026, 7, 22)) is True


def test_mitarbeiter_zeitmodell_4_tage_6_tage_teilzeit_und_wechsel_urlaub():
    assert arbeitstage_aus_zeitmodell({"arbeitstage": ["mo", "di", "mi", "do"]}) == frozenset({0, 1, 2, 3})
    assert arbeitstage_aus_zeitmodell(None, {"weekly_target_min_by_weekday": [480, 480, 480, 0, 0, 0, 0]}) == frozenset({0, 1, 2})

    # Umrechnung Urlaubsanspruch 5-Tage -> 4-Tage (24.0) und 6-Tage (36.0)
    assert anteiliger_anspruch_wochenmodell(Decimal("30"), 4) == Decimal("24.0")
    assert anteiliger_anspruch_wochenmodell(Decimal("30"), 6) == Decimal("36.0")
    assert anteiliger_anspruch(Decimal("30"), 2026, date(2026, 7, 1), wochenarbeitstage=4) == Decimal("12.0")

    # 4-Tage-Woche (Mo-Do): Urlaub Mo 08.06. - Fr 12.06.2026 verbraucht exakt 4 Tage
    feiertage_ni = feiertage_fuer_jahr("de-ni", 2026)
    kontext_4t = {
        "arbeitstage_set": frozenset({0, 1, 2, 3, 4}),
        "feiertage": feiertage_ni,
        "betriebsferien": [],
        "zeitmodell_slices": [(date(2026, 1, 1), None, frozenset({0, 1, 2, 3}))],
    }
    assert arbeitstage_im_zeitraum(date(2026, 6, 8), date(2026, 6, 12), kontext_4t) == Decimal("4")

    # 6-Tage-Woche (Mo-Sa): Urlaub Mo 08.06. - Sa 13.06.2026 verbraucht exakt 6 Tage
    kontext_6t = {
        "arbeitstage_set": frozenset({0, 1, 2, 3, 4}),
        "feiertage": feiertage_ni,
        "betriebsferien": [],
        "zeitmodell_slices": [(date(2026, 1, 1), None, frozenset({0, 1, 2, 3, 4, 5}))],
    }
    assert arbeitstage_im_zeitraum(date(2026, 6, 8), date(2026, 6, 13), kontext_6t) == Decimal("6")

    # Unterjaehriger Modellwechsel am 01.07.2026: bis 30.06. 5-Tage, ab 01.07. 4-Tage (Mo-Do)
    # Woche 29.06.(Mo) - 03.07.(Fr): Juni = Mo,Di (2) + Juli = Mi,Do (2, Fr frei!) => 4 Tage
    kontext_wechsel = {
        "arbeitstage_set": frozenset({0, 1, 2, 3, 4}),
        "feiertage": feiertage_ni,
        "betriebsferien": [],
        "zeitmodell_slices": [
            (date(2026, 1, 1), date(2026, 6, 30), frozenset({0, 1, 2, 3, 4})),
            (date(2026, 7, 1), None, frozenset({0, 1, 2, 3})),
        ],
    }
    assert arbeitstage_im_zeitraum(date(2026, 6, 29), date(2026, 7, 3), kontext_wechsel) == Decimal("4")


@pytest.mark.asyncio
async def test_konto_stand_nutzt_mitarbeiter_zeitmodell_db_slices():
    tenant_id = uuid4()
    user_id = uuid4()
    konto = Urlaubskonto(
        tenant_id=tenant_id,
        user_id=user_id,
        jahr=2026,
        jahresanspruch_tage=Decimal("24.0"),
        uebertrag_tage=Decimal("2.0"),
        verfallen_am=date(2027, 3, 31),
    )

    antrag = Antrag(
        tenant_id=tenant_id,
        user_id=user_id,
        typ="urlaub",
        von_datum=date(2026, 6, 8),
        bis_datum=date(2026, 6, 12),
        status="genehmigt",
    )

    kalender = SimpleNamespace(arbeitstage_liste=["mo", "di", "mi", "do", "fr"])

    # Mock DB liefert fuer 1. execute MitarbeiterZeitmodell (4-Tage-Woche Mo-Do), fuer 2. execute Antrag
    res_zm = SimpleNamespace(all=lambda: [(date(2026, 1, 1), None, {"arbeitstage": ["mo", "di", "mi", "do"]}, None)])
    res_antraege = SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: [antrag]))

    db = SimpleNamespace(execute=AsyncMock(side_effect=[res_zm, res_antraege]))
    from app.services import urlaubskonto_service as uks

    orig_repo = uks.ArbeitszeitkalenderRepo
    orig_ferien = uks.betriebsferien_lesen
    try:
        uks.ArbeitszeitkalenderRepo = lambda _db: SimpleNamespace(
            get_kalender=AsyncMock(return_value=kalender),
            list_feiertage=AsyncMock(return_value=[]),
        )
        uks.betriebsferien_lesen = AsyncMock(return_value=[])
        stand = await konto_stand(db, tenant_id, konto, stichtag=date(2026, 6, 15))
    finally:
        uks.ArbeitszeitkalenderRepo = orig_repo
        uks.betriebsferien_lesen = orig_ferien

    assert stand["verbraucht_tage"] == 4.0
    assert stand["verbleibend_tage"] == 22.0


# =============================================================================
# 3. Historische Stundensaetze ueber Stichtagsgrenzen (kein rueckwirkendes Ueberschreiben)
# =============================================================================


def test_historische_stundensaetze_stichtagsgrenzen_ohne_rueckwirkung():
    slices = (
        TarifRateSlice(
            slice_id="S-2025",
            entity_type="qualifikation_rate",
            entity_id="MAURER",
            code="MAURER",
            label="Maurer/in Tarifsatz",
            hourly_rate_eur=Decimal("22.00"),
            valid_from=date(2025, 1, 1),
            valid_to=date(2025, 12, 31),
            reason="Tarif 2025",
        ),
        TarifRateSlice(
            slice_id="S-2026",
            entity_type="qualifikation_rate",
            entity_id="MAURER",
            code="MAURER",
            label="Maurer/in Tarifsatz",
            hourly_rate_eur=Decimal("25.50"),
            valid_from=date(2026, 1, 1),
            valid_to=date(2026, 12, 31),
            reason="Tariferhoehung 2026",
        ),
        TarifRateSlice(
            slice_id="S-2027",
            entity_type="qualifikation_rate",
            entity_id="MAURER",
            code="MAURER",
            label="Maurer/in Tarifsatz",
            hourly_rate_eur=Decimal("28.00"),
            valid_from=date(2027, 1, 1),
            valid_to=None,
            reason="Geplant 2027",
        ),
    )

    assert resolve_active_slice(slices, date(2025, 12, 31)).hourly_rate_eur == Decimal("22.00")
    assert resolve_active_slice(slices, date(2026, 1, 1)).hourly_rate_eur == Decimal("25.50")
    assert resolve_active_slice(slices, date(2027, 1, 1)).hourly_rate_eur == Decimal("28.00")

    part = partition_slices(slices, date(2026, 6, 15))
    assert [s.slice_id for s in part["historical"]] == ["S-2025"]
    assert part["current"].slice_id == "S-2026"
    assert [s.slice_id for s in part["scheduled"]] == ["S-2027"]

    # Pipeline-Rechnung auf 2025-12-31 mit historischem Satz bleibt exakt bei 22.00 EUR/h
    rate_2025 = resolve_active_slice(slices, date(2025, 12, 31)).hourly_rate_eur
    rate_2026 = resolve_active_slice(slices, date(2026, 1, 2)).hourly_rate_eur

    res_2025 = run_calculation_pipeline(
        payroll_period_id="2025-12",
        employee_id="EMP-RATE",
        raw_events=(
            _ev("r1", ClockEventType.CLOCK_IN, _utc(2025, 12, 31, 7, 0)),
            _ev("r2", ClockEventType.CLOCK_OUT, _utc(2025, 12, 31, 11, 0)),
        ),
        rule_snapshot=RuleSnapshot(
            rule_model_id="HIST-2025",
            rule_snapshot_version=1,
            effective_from=date(2025, 1, 1),
            hourly_wage_eur=rate_2025,
        ),
        period_status=PayrollPeriodStatus.CLOSED_GOBD,
        reference_year=2025,
    )
    res_2026 = run_calculation_pipeline(
        payroll_period_id="2026-01",
        employee_id="EMP-RATE",
        raw_events=(
            _ev("r3", ClockEventType.CLOCK_IN, _utc(2026, 1, 2, 7, 0)),
            _ev("r4", ClockEventType.CLOCK_OUT, _utc(2026, 1, 2, 15, 30)),
            _ev("r5", ClockEventType.BREAK_START, _utc(2026, 1, 2, 11, 0)),
            _ev("r6", ClockEventType.BREAK_END, _utc(2026, 1, 2, 11, 30)),
        ),
        rule_snapshot=RuleSnapshot(
            rule_model_id="CURR-2026",
            rule_snapshot_version=2,
            effective_from=date(2026, 1, 1),
            hourly_wage_eur=rate_2026,
        ),
        reference_year=2026,
    )
    assert res_2025.month_result.effective_hourly_eur == Decimal("22.00")
    assert res_2026.month_result.effective_hourly_eur == Decimal("25.50")


# =============================================================================
# 4. Demo-Seed Wave 3C Vollstaendigkeit (9 MA, Qualis, Saetze, Auftraege, Wave 3C)
# =============================================================================


class _InMemorySeedSession:
    def __init__(self) -> None:
        self.added: list = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    def add(self, obj) -> None:
        self.added.append(obj)

    def add_all(self, objects) -> None:
        self.added.extend(objects)

    async def execute(self, *args, **kwargs):
        return SimpleNamespace(scalar_one_or_none=lambda: None)

    async def flush(self) -> None:
        for obj in self.added:
            if hasattr(obj, "id") and getattr(obj, "id") is None:
                setattr(obj, "id", uuid4())

    async def commit(self) -> None:
        return None


@pytest.mark.asyncio
async def test_demo_seed_vollstaendig_inkl_wave3c_beispiele(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(seed_demo, "seed_schichtplan_demo", AsyncMock())
    monkeypatch.setattr(settings, "EXPORT_DIR", str(tmp_path / "exports"))
    monkeypatch.setattr("demo_seed.wave3a_daten.bauakte_root", lambda: tmp_path / "bauakte")

    session = _InMemorySeedSession()
    await seed_demo._seed_demo_session(lambda: session, pw_hash="hash-placeholder")

    mitarbeiter = [o for o in session.added if isinstance(o, Mitarbeiter)]
    qualifikationen = [o for o in session.added if isinstance(o, Qualifikation)]
    quali_saetze = [o for o in session.added if isinstance(o, QualifikationSatz)]
    ma_saetze = [o for o in session.added if isinstance(o, MitarbeiterStundensatz)]
    auftraege = [o for o in session.added if isinstance(o, Auftrag)]
    kolonnen = [o for o in session.added if isinstance(o, Kolonne)]
    plaene = [o for o in session.added if isinstance(o, PlanEintrag)]
    korrekturen = [o for o in session.added if isinstance(o, KorrekturAntrag)]
    aussendienst = [o for o in session.added if isinstance(o, AussendienstBuchung)]
    zeitbuchungen = [o for o in session.added if isinstance(o, Zeitbuchung)]
    regieberichte = [o for o in session.added if isinstance(o, Regiebericht)]
    zeiteintraege = [o for o in session.added if isinstance(o, Zeiteintrag)]

    assert len(mitarbeiter) >= 9
    assert len(qualifikationen) == 4
    assigned_qualis = {m.qualifikation_id for m in mitarbeiter if m.qualifikation_id is not None}
    assert assigned_qualis == {q.id for q in qualifikationen}
    # Vor- und Nach-Stichtag-Saetze
    assert any(s.gueltig_bis is not None for s in quali_saetze)
    assert any(s.gueltig_bis is None for s in quali_saetze)
    assert any(s.gueltig_bis is not None for s in ma_saetze)
    assert any(s.gueltig_bis is None for s in ma_saetze)
    assert len(auftraege) >= 3
    assert len(kolonnen) >= 2
    assert len(plaene) >= 10

    # Wave 3C Beispiele: Gegenvorschlag, Aussendienst + km, unproduktive Regie, Ausland-TZ
    assert any("Gegenvorschlag" in (k.rueckfrage or "") for k in korrekturen)
    assert any(ad.kilometer and ad.kilometer > Decimal("0") for ad in aussendienst)
    assert any("unproduktiv" in (zb.notiz or "").lower() for zb in zeitbuchungen)
    assert any("RG-2026-W3C" in rb.bericht_nummer for rb in regieberichte)
    ausland_tzs = {getattr(z, "event_timezone", None) for z in zeiteintraege}
    assert {"Europe/Zurich", "Europe/Athens"} <= ausland_tzs


def test_wave3c_daten_ast_felder_gueltig():
    wave3c_path = _SCRIPTS / "demo_seed" / "wave3c_daten.py"
    tree = ast.parse(wave3c_path.read_text(encoding="utf-8"), filename=str(wave3c_path))
    modelle = {
        "Antrag": Antrag,
        "KorrekturAntrag": KorrekturAntrag,
        "AussendienstBuchung": AussendienstBuchung,
        "Regiebericht": Regiebericht,
        "Zeitbuchung": Zeitbuchung,
        "Zeiteintrag": Zeiteintrag,
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in modelle:
            valid = set(modelle[node.func.id].__table__.columns.keys())
            fields = {kw.arg for kw in node.keywords if kw.arg}
            assert not (fields - valid)
