"""History date range: inclusive calendar days in local time.

GET /zeiterfassung/history?von_datum=<day>&bis_datum=<day> compared the two
dates with the timestamp (<= 00:00 of that day) and was therefore always
empty in production - "Heutige Einträge" on the dashboard never showed an
entry."""
import uuid
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest

from app.models.schemas import ZeitHistoryRequest
from app.routers import zeiterfassung_secure
from app.services.ist_abgleich_tag import tageszeitraum
from tests.http import make_request

UTC = timezone.utc


@pytest.mark.parametrize("tag, von, bis", [
    # Winter (CET, UTC+1)
    (date(2026, 11, 24),
     datetime(2026, 11, 23, 23, 0, tzinfo=UTC),
     datetime(2026, 11, 24, 22, 59, 59, 999999, tzinfo=UTC)),
    # Summer (CEST, UTC+2)
    (date(2026, 7, 24),
     datetime(2026, 7, 23, 22, 0, tzinfo=UTC),
     datetime(2026, 7, 24, 21, 59, 59, 999999, tzinfo=UTC)),
])
def test_one_day(tag, von, bis):
    assert tageszeitraum(tag, tag) == (von, bis)


def test_open_ends():
    assert tageszeitraum(None, None) == (None, None)
    assert tageszeitraum(date(2026, 11, 1), None)[0] == datetime(2026, 10, 31, 23, 0, tzinfo=UTC)
    assert tageszeitraum(None, date(2026, 11, 1))[1] == datetime(2026, 11, 1, 22, 59, 59, 999999, tzinfo=UTC)


async def test_history_passes_a_time_window(monkeypatch):
    windows = []

    class Repo:
        def __init__(self, session):
            pass

        async def list_for_user(self, **kwargs):
            windows.append(kwargs)
            return []

    monkeypatch.setattr(zeiterfassung_secure, "ZeiteintragRepo", Repo)
    query = ZeitHistoryRequest(von_datum=date(2026, 11, 24), bis_datum=date(2026, 11, 24))

    await zeiterfassung_secure.get_history(
        request=make_request(),
        query=query,
        current_user=SimpleNamespace(user_id=uuid.uuid4()),
        tenant_id=uuid.uuid4(),
        db=None,
    )

    (window,) = windows
    stamped_at_noon = datetime(2026, 11, 24, 11, 33, tzinfo=UTC)
    assert window["von_datum"] <= stamped_at_noon <= window["bis_datum"]
