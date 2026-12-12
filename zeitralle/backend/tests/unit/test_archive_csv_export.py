"""The archive CSV export must apply the same formula-injection guard as
the other exports: notes and names are user-controlled and end up in a
file an auditor opens in Excel.
"""
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.routers.archive import export_year_csv


class _Result:
    def __init__(self, rows):
        self._rows = rows

    def mappings(self):
        return self

    def all(self):
        return self._rows


class _Session:
    def __init__(self, rows):
        self._rows = rows

    async def execute(self, stmt, params=None):
        return _Result(self._rows)


def _row(name, typ, notiz):
    return {
        "id": uuid4(),
        "user_id": uuid4(),
        "user_name": name,
        "typ": typ,
        "timestamp": datetime(2026, 3, 1, 8, 0, tzinfo=timezone.utc),
        "auftrag_id": None,
        "notiz": notiz,
        "created_at": datetime(2026, 3, 1, 8, 0, tzinfo=timezone.utc),
        "archived_at": datetime(2027, 1, 1, 0, 0, tzinfo=timezone.utc),
    }


@pytest.mark.asyncio
async def test_formula_payloads_are_neutralised_in_the_archive_export():
    rows = [
        _row("=cmd|' /C calc'!A0", "kommen", "@SUM(1+1)"),
        _row("Max Mustermann", "gehen", "-2+3"),
    ]
    session = _Session(rows)

    response = await export_year_csv.__wrapped__(
        request=Mock(),
        year=2026,
        current_user=SimpleNamespace(user_id=uuid4()),
        tenant_id=uuid4(),
        db=session,
    )

    text = response.body.decode("utf-8-sig")

    assert "'=cmd|' /C calc'!A0" in text
    assert "'@SUM(1+1)" in text
    assert "'-2+3" in text
    assert "Max Mustermann" in text


@pytest.mark.asyncio
async def test_archive_export_is_utf8_with_bom_for_excel():
    session = _Session([_row("Jörg Müller", "kommen", "Überstunde")])

    response = await export_year_csv.__wrapped__(
        request=Mock(),
        year=2026,
        current_user=SimpleNamespace(user_id=uuid4()),
        tenant_id=uuid4(),
        db=session,
    )

    assert response.body.startswith(b"\xef\xbb\xbf")
    assert "Jörg Müller".encode("utf-8") in response.body
