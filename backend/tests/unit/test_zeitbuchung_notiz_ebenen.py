"""
Unit-Tests Zwei-Ebenen-Notiz an Zeitbuchungen (§ 5.4): eine Korrektur über
PATCH /zeitbuchungen/{id} erreicht nur das gesendete Feld (#95).
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.repositories.zeitbuchung_repo import ZeitbuchungRepo


@pytest.mark.asyncio
async def test_set_notiz_nur_gesendetes_feld():
    repo = ZeitbuchungRepo(AsyncMock())
    buchung = SimpleNamespace(notiz="Intern", intern_notiz="Intern", kunden_leistungsbeschreibung="Alt")

    await repo.set_notiz(buchung, None, kunden_leistungsbeschreibung="Neu")
    assert (buchung.kunden_leistungsbeschreibung, buchung.intern_notiz, buchung.notiz) == (
        "Neu",
        "Intern",
        "Intern",
    )

    await repo.set_notiz(buchung, None, intern_notiz="Korrektur")
    assert (buchung.kunden_leistungsbeschreibung, buchung.intern_notiz, buchung.notiz) == (
        "Neu",
        "Korrektur",
        "Korrektur",
    )
