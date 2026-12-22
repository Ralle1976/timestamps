"""Issue #117 on the employee route: what exit, return and a date correction
make of the master and the Urlaubskonten. The session is a fake; the window
rules are in tests/unit/test_urlaubskonto_fenster_117.py, the flows against a
real database in tests/integration/test_urlaubskonto_fenster_117.py.

The master describes the current employment: it begins on the day of return
and has no end until the next exit.
"""
from datetime import date, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException

from app.models.wave5 import MitarbeiterHistorie
from app.repositories.audit_repo import AuditRepo
from app.routers import mitarbeiter as mitarbeiter_router
from tests.unit.urlaubskonto_fenster_fixtures import (
    ACTOR_ID,
    TENANT,
    KontoDb,
    emp,
    konto,
    request,
    token,
)

HEUTE = date.today()
ERSTEINSTIEG = date(2024, 1, 1)
ALTER_AUSTRITT = HEUTE - timedelta(days=60)  # state before #117: still on the master
RUECKKEHR = HEUTE - timedelta(days=30)


async def speichern(target, db, **felder):
    """PATCH on the employee as admin; answers the account audit rows."""
    with (
        patch.object(AuditRepo, "log", new=AsyncMock()) as log,
        patch.object(mitarbeiter_router, "record_change_history", new=AsyncMock()),
    ):
        await mitarbeiter_router.update_mitarbeiter(
            request(),
            target.id,
            mitarbeiter_router.MitarbeiterUpdateRequest(**felder),
            token(emp(ACTOR_ID)),
            TENANT,
            db,
        )
    return [c.kwargs for c in log.await_args_list if c.kwargs["aktion"] == "urlaubskonto_update"]


async def test_ohne_fenster_keine_kontoabfrage():
    # An unrelated change neither reads nor writes an account.
    db = KontoDb(stamm=[emp()])

    with patch.object(
        mitarbeiter_router, "fenster_aus_stammsatz_uebernehmen", new=AsyncMock()
    ) as hook:
        await speichern(db.stamm[0], db, abteilung="Tiefbau")

    hook.assert_not_awaited()
    assert db.stmts  # the master row was read
    assert "urlaubskonten" not in " ".join(str(s) for s in db.stmts)


async def test_austritt_schliesst_das_konto():
    target = emp()
    zeile = konto(HEUTE.year)
    db = KontoDb([zeile], stamm=[target])

    eintraege = await speichern(target, db, is_active=False)

    assert target.austrittsdatum == HEUTE
    assert (zeile.eintrittsdatum, zeile.austrittsdatum) == (None, HEUTE)
    assert len(eintraege) == 1
    assert eintraege[0]["entitaet_id"] == zeile.id
    assert eintraege[0]["alt_wert"] == {"austrittsdatum": None}
    assert eintraege[0]["neuer_wert"] == {
        "austrittsdatum": HEUTE.isoformat(),
        "anlass": "mitarbeiterstamm",
    }
    assert eintraege[0]["user_agent"] == "pytest"


async def test_rueckkehr_setzt_den_stamm_neu():
    target = emp(is_active=False, eintrittsdatum=ERSTEINSTIEG, austrittsdatum=ALTER_AUSTRITT)
    zeile = konto(HEUTE.year, ERSTEINSTIEG, ALTER_AUSTRITT)
    db = KontoDb([zeile], stamm=[target])

    await speichern(target, db, is_active=True)

    assert (target.eintrittsdatum, target.austrittsdatum) == (HEUTE, None)
    assert zeile.austrittsdatum is None
    assert [z for z in db.added if isinstance(z, MitarbeiterHistorie)]


@pytest.mark.parametrize("altes_datum_dabei", [False, True], ids=["ohne_datum", "mit_altem_datum"])
async def test_zweiter_austritt_nach_rueckkehr(altes_datum_dabei):
    """The critical case: an active employee who still carries the exit of the
    former employment (state before #117) leaves again – the accounts close.
    With the date: the drawer offers the stored exit and sends it along."""
    target = emp(eintrittsdatum=ERSTEINSTIEG, austrittsdatum=ALTER_AUSTRITT)
    zeile = konto(HEUTE.year, ERSTEINSTIEG, ALTER_AUSTRITT)
    db = KontoDb([zeile], stamm=[target], historie=[RUECKKEHR])
    felder = {"is_active": False, **({"austrittsdatum": ALTER_AUSTRITT} if altes_datum_dabei else {})}

    eintraege = await speichern(target, db, **felder)

    # The master now tells the current employment, ended today.
    assert (target.eintrittsdatum, target.austrittsdatum) == (RUECKKEHR, HEUTE)
    assert zeile.austrittsdatum == HEUTE
    assert [z["neuer_wert"]["austrittsdatum"] for z in eintraege] == [HEUTE.isoformat()]


@pytest.mark.parametrize(
    ("eintritt", "felder"),
    [
        (date(HEUTE.year, 4, 1), {"austrittsdatum": date(HEUTE.year, 3, 31)}),
        # Deactivating a hire who has not started yet: the exit would be today.
        (HEUTE + timedelta(days=14), {"is_active": False}),
    ],
    ids=["datum_vor_eintritt", "deaktivieren_vor_eintritt"],
)
async def test_umgekehrtes_fenster_wird_abgelehnt(eintritt, felder):
    target = emp(eintrittsdatum=eintritt)
    zeile = konto(HEUTE.year, eintritt)
    db = KontoDb([zeile], stamm=[target])

    with (
        patch.object(
            mitarbeiter_router, "fenster_aus_stammsatz_uebernehmen", new=AsyncMock()
        ) as hook,
        pytest.raises(HTTPException) as fehler,
    ):
        await speichern(target, db, **felder)

    assert fehler.value.status_code == 422
    assert fehler.value.detail == "austrittsdatum liegt vor eintrittsdatum"
    hook.assert_not_awaited()
    assert zeile.austrittsdatum is None
