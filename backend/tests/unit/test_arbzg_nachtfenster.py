"""ArbZG §6 night-work detection: window boundaries, shift start after
midnight and daylight-saving transitions.

Night time is 23:00-06:00 local time. The window therefore begins on the
day BEFORE a shift that starts after midnight: a shift 02:00-08:00 has a
four-hour night share, not zero.
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.services.arbzg_erweitert import _nacht_anteil_sek

BERLIN = ZoneInfo("Europe/Berlin")


def _dt(year, month, day, hour, minute=0):
    return datetime(year, month, day, hour, minute, tzinfo=BERLIN)


def test_shift_starting_after_midnight_counts_the_night_window_of_the_previous_day():
    # 02:00-08:00: night share is 02:00-06:00 = 4h
    start = _dt(2026, 11, 24, 2)
    ende = _dt(2026, 11, 24, 8)

    assert _nacht_anteil_sek(start, ende) == 4 * 3600


def test_full_night_shift_counts_seven_hours():
    start = _dt(2026, 11, 24, 23)
    ende = _dt(2026, 11, 25, 6)

    assert _nacht_anteil_sek(start, ende) == 7 * 3600


def test_shift_until_exactly_midnight_has_one_hour_night_share():
    start = _dt(2026, 11, 24, 20)
    ende = _dt(2026, 11, 25, 0)

    assert _nacht_anteil_sek(start, ende) == 3600


def test_day_shift_has_no_night_share():
    start = _dt(2026, 11, 24, 8)
    ende = _dt(2026, 11, 24, 17)

    assert _nacht_anteil_sek(start, ende) == 0


def test_spring_forward_night_is_six_absolute_hours():
    """2026-03-29: 02:00 jumps to 03:00, so 23:00-06:00 is 6 hours of
    real time. Wall-clock subtraction would report 7."""
    start = _dt(2026, 3, 28, 23)
    ende = _dt(2026, 3, 29, 6)

    assert ende.astimezone(timezone.utc) - start.astimezone(timezone.utc) == timedelta(hours=6)
    assert _nacht_anteil_sek(start, ende) == 6 * 3600


def test_fall_back_night_is_eight_absolute_hours():
    """2026-10-25: 03:00 falls back to 02:00, so 23:00-06:00 is 8 hours."""
    start = _dt(2026, 10, 24, 23)
    ende = _dt(2026, 10, 25, 6)

    assert _nacht_anteil_sek(start, ende) == 8 * 3600
