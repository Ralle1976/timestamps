"""Issue #117: the employment window of the Urlaubskonten follows the master.

The window rules run here without a database. What the employee route makes
of exit, return and a correction lives in
tests/unit/test_mitarbeiter_fenster_117.py, the same flows over the real
routes against a real database in
tests/integration/test_urlaubskonto_fenster_117.py.
"""
from datetime import date
from unittest.mock import AsyncMock, patch

import pytest

from app.repositories.audit_repo import AuditRepo
from app.services import urlaubskonto_fenster_service as fenster
from tests.unit.urlaubskonto_fenster_fixtures import (
    ACTOR_ID,
    OFFEN,
    TENANT,
    USER_ID,
    KontoDb,
    konto,
)

ALT = (date(2024, 1, 1), date(2025, 11, 30))  # master after an exit last year
RUECKKEHR = date(2026, 3, 1)


async def uebernehmen(db, *, alt=OFFEN, neu=OFFEN, neues_verhaeltnis=False):
    with patch.object(AuditRepo, "log", new=AsyncMock()) as log:
        aenderungen = await fenster.fenster_aus_stammsatz_uebernehmen(
            db,
            TENANT,
            USER_ID,
            alt=alt,
            neu=neu,
            neues_verhaeltnis=neues_verhaeltnis,
            actor_id=ACTOR_ID,
            ip_adresse="127.0.0.1",
        )
    return aenderungen, log


async def test_austritt_ab_seinem_jahr():
    # A year that ended before the exit keeps its window, open or not.
    konten = [konto(2025), konto(2026), konto(2027)]

    aenderungen, log = await uebernehmen(
        KontoDb(konten), alt=(None, None), neu=(None, date(2026, 10, 31))
    )

    assert [(k.jahr, k.eintrittsdatum, k.austrittsdatum) for k in konten] == [
        (2025, None, None),
        (2026, None, date(2026, 10, 31)),
        (2027, None, date(2026, 10, 31)),
    ]
    assert [(alt, neu) for _, alt, neu in aenderungen] == [
        ({"austrittsdatum": None}, {"austrittsdatum": date(2026, 10, 31)})
    ] * 2
    assert [c.kwargs["entitaet_id"] for c in log.await_args_list] == [
        konten[1].id,
        konten[2].id,
    ]


async def test_austrittskorrektur_erreicht_das_alte_jahr():
    # Exit moved from October into the next May: the year in between follows.
    konten = [konto(2025), konto(2026, austritt=date(2026, 10, 31)), konto(2027)]

    await uebernehmen(
        KontoDb(konten), alt=(None, date(2026, 10, 31)), neu=(None, date(2027, 5, 31))
    )

    assert [(k.jahr, k.austrittsdatum) for k in konten] == [
        (2025, None),
        (2026, date(2027, 5, 31)),
        (2027, date(2027, 5, 31)),
    ]


async def test_eintrittskorrektur_ab_dem_frueheren_jahr():
    # Entry moved from 2026 into 2024: the years in between follow.
    konten = [konto(2023), konto(2024), konto(2026)]

    await uebernehmen(
        KontoDb(konten), alt=(date(2026, 3, 1), None), neu=(date(2024, 6, 1), None)
    )

    assert [(k.jahr, k.eintrittsdatum) for k in konten] == [
        (2023, None),
        (2024, date(2024, 6, 1)),
        (2026, date(2024, 6, 1)),
    ]


async def test_abfrage_gilt_eine_person_im_mandant():
    db = KontoDb()

    await uebernehmen(db)

    sql = str(db.stmts[0].compile())
    assert "urlaubskonten.tenant_id =" in sql
    assert "urlaubskonten.user_id =" in sql


async def test_gleicher_wert_bleibt_unberuehrt():
    db = KontoDb([konto(2026, austritt=date(2026, 10, 31))])

    aenderungen, log = await uebernehmen(db, neu=(None, date(2026, 10, 31)))

    assert aenderungen == []
    log.assert_not_awaited()
    assert db.flushes == 0


async def test_rueckkehr_oeffnet_ab_rueckkehr():
    konten = [konto(2025, *ALT), konto(2026, *ALT), konto(2027, *ALT)]

    _, log = await uebernehmen(
        KontoDb(konten), alt=ALT, neu=(RUECKKEHR, None), neues_verhaeltnis=True
    )

    # Last year keeps the exit of the former employment; the year of return
    # starts on its day.
    assert [(k.jahr, k.eintrittsdatum, k.austrittsdatum) for k in konten] == [
        (2025, date(2024, 1, 1), date(2025, 11, 30)),
        (2026, date(2026, 3, 1), None),
        (2027, date(2026, 3, 1), None),
    ]
    eintraege = log.await_args_list
    assert [c.kwargs["entitaet_id"] for c in eintraege] == [konten[1].id, konten[2].id]
    assert eintraege[0].kwargs["aktion"] == "urlaubskonto_update"
    assert eintraege[0].kwargs["user_id"] == ACTOR_ID
    assert eintraege[0].kwargs["alt_wert"] == {
        "eintrittsdatum": "2024-01-01",
        "austrittsdatum": "2025-11-30",
    }
    assert eintraege[0].kwargs["neuer_wert"] == {
        "eintrittsdatum": "2026-03-01",
        "austrittsdatum": None,
        "anlass": "mitarbeiterstamm",
    }


async def test_rueckkehr_im_selben_jahr_laesst_den_eintritt():
    # Exit and return in one year: the account is opened again, the entry
    # stays, so the months before the exit keep counting.
    zeile = konto(2026, date(2026, 1, 1), date(2026, 6, 30))
    ausgetreten = (date(2026, 1, 1), date(2026, 6, 30))

    await uebernehmen(
        KontoDb([zeile]),
        alt=ausgetreten,
        neu=(date(2026, 9, 1), None),
        neues_verhaeltnis=True,
    )

    assert (zeile.eintrittsdatum, zeile.austrittsdatum) == (date(2026, 1, 1), None)


async def test_genannte_daten_gewinnen():
    # An exit typed along with the return is kept instead of opening the account.
    zeile = konto(2026, *ALT)
    await uebernehmen(
        KontoDb([zeile]),
        alt=ALT,
        neu=(RUECKKEHR, date(2026, 12, 31)),
        neues_verhaeltnis=True,
    )
    assert (zeile.eintrittsdatum, zeile.austrittsdatum) == (
        date(2026, 3, 1),
        date(2026, 12, 31),
    )

    # An entry typed along with the return wins over the day of return.
    zeile = konto(2026, *ALT)
    await uebernehmen(
        KontoDb([zeile]), alt=ALT, neu=(date(2026, 9, 15), None), neues_verhaeltnis=True
    )
    assert (zeile.eintrittsdatum, zeile.austrittsdatum) == (date(2026, 9, 15), None)


@pytest.mark.parametrize(
    ("form", "stamm", "erwartet"),
    [
        ((None, None), (date(2026, 7, 1), None), (date(2026, 7, 1), None)),
        ((None, None), OFFEN, OFFEN),
        ((None, None), (None, date(2026, 6, 30)), (None, date(2026, 6, 30))),
        ((date(2026, 4, 1), None), (date(2026, 7, 1), None), (date(2026, 4, 1), None)),
        # A master side that would turn the typed window upside down is not taken.
        ((date(2026, 4, 1), None), (None, date(2026, 3, 31)), (date(2026, 4, 1), None)),
        ((None, date(2026, 3, 31)), (date(2026, 7, 1), None), (None, date(2026, 3, 31))),
        # Neither is a master window that is upside down itself (old data).
        ((date(2026, 4, 1), None), (date(2026, 7, 1), date(2026, 3, 31)), (date(2026, 4, 1), None)),
        ((None, None), (date(2026, 7, 1), date(2026, 3, 31)), OFFEN),
    ],
)
def test_fenster_der_anlage(form, stamm, erwartet):
    assert fenster.fenster_fuer_anlage(form, stamm) == erwartet


async def test_stamm_fenster_liest_im_mandant():
    db = KontoDb(stamm=[(date(2026, 7, 1), None)])

    assert await fenster.stamm_fenster(db, TENANT, USER_ID) == (date(2026, 7, 1), None)
    sql = str(db.stmts[0].compile())
    assert "mitarbeiter.tenant_id =" in sql
    assert "mitarbeiter.id =" in sql
    assert await fenster.stamm_fenster(KontoDb(), TENANT, USER_ID) == OFFEN


async def test_letzte_rueckkehr_liest_im_mandant():
    db = KontoDb(historie=[date(2026, 8, 1)])

    assert await fenster.letzte_rueckkehr(db, TENANT, USER_ID) == date(2026, 8, 1)
    sql = str(db.stmts[0].compile())
    assert "max(mitarbeiter_historie.gueltig_ab)" in sql
    assert "mitarbeiter_historie.tenant_id =" in sql
    assert "mitarbeiter_historie.mitarbeiter_id =" in sql
    assert "mitarbeiter_historie.aktion =" in sql
    assert await fenster.letzte_rueckkehr(KontoDb(), TENANT, USER_ID) is None
