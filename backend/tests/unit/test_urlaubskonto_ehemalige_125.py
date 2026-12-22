"""Regression #125: former employees are recognisable in the account list.

Deactivating an employee writes is_active only to the Mitarbeiter row, never to
the Urlaubskonto row. The list reads that row for name and personal number, so
it carries is_active as mitarbeiter_aktiv without a second query. Since #124
the list is paged: konten_fuer_jahr_seite reads all three from one JOIN.
None means there is no Mitarbeiter row at all (e.g. after deletion).
"""
import uuid
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from starlette.requests import Request
from starlette.responses import Response

from app.routers import urlaubskonten as urlaub_router
from app.routers import urlaubskonten_common as urlaub_common
from app.services import urlaubskonto_service as uks

TENANT = uuid.uuid4()
AKTIV, EHEMALIG, OHNE_STAMMSATZ = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

STAND = {
    "jahr": 2026,
    "jahresanspruch_tage": 30.0,
    "anspruch_anteilig_tage": 30.0,
    "uebertrag_tage": 0.0,
    "uebertrag_verfallen": False,
    "verfallen_am": date(2027, 3, 31),
    "verbraucht_tage": 0.0,
    "bewegungen_tage": 0.0,
    "verbleibend_tage": 30.0,
    "gesamtkontingent_tage": 30.0,
}


def _konto(user_id):
    return SimpleNamespace(
        id=uuid.uuid4(),
        tenant_id=TENANT,
        user_id=user_id,
        vertreter_id=None,
        jahr=2026,
        jahresanspruch_tage=Decimal("30.0"),
        uebertrag_tage=Decimal("0"),
        eintrittsdatum=None,
        austrittsdatum=None,
        verfallen_am=date(2027, 3, 31),
        verreichte_tage_snapshot=None,
        notiz=None,
        created_at=None,
        updated_at=None,
    )


def _anfrage():
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/urlaubskonten",
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "query_string": b"",
            "server": ("testserver", 80),
            "scheme": "http",
        }
    )


@pytest.mark.asyncio
async def test_stammsatz_map():
    db = MagicMock()
    zeilen = MagicMock()
    zeilen.all.return_value = [
        (AKTIV, "Anna Aktiv", "1001", True),
        (EHEMALIG, "Erik Ehemalig", "1002", False),
    ]
    db.execute = AsyncMock(return_value=zeilen)

    namen = await urlaub_common._mitarbeiter_namen_map(db, TENANT, [AKTIV, EHEMALIG])

    assert namen == {
        AKTIV: ("Anna Aktiv", "1001", True),
        EHEMALIG: ("Erik Ehemalig", "1002", False),
    }
    # is_active comes from the query itself, not from a default.
    assert "mitarbeiter.is_active" in str(db.execute.await_args.args[0])


@pytest.mark.asyncio
async def test_seite_liest_is_active_im_join():
    """Der gepagte Loader (#124) liest is_active im selben JOIN wie Name
    und Personalnummer und reicht ihn als viertes Element durch."""
    ehemalig = _konto(EHEMALIG)
    db = MagicMock()
    zeilen = MagicMock()
    zeilen.scalar_one.return_value = 1
    zeilen.all.return_value = [(ehemalig, "Erik Ehemalig", "1002", False)]
    db.execute = AsyncMock(return_value=zeilen)

    rows, total = await uks.konten_fuer_jahr_seite(db, TENANT, 2026, limit=20, offset=0)

    assert (rows, total) == ([(ehemalig, "Erik Ehemalig", "1002", False)], 1)
    assert len(db.execute.await_args_list) == 2  # count + page, no lookup per account
    select_sql = str(db.execute.await_args_list[1].args[0]).lower()
    assert "left outer join mitarbeiter" in select_sql
    assert "mitarbeiter.is_active" in select_sql


@pytest.mark.asyncio
async def test_liste_mit_aktiv_flag():
    db = MagicMock()
    db.commit = AsyncMock()
    resp = Response()
    zeilen = [
        (_konto(AKTIV), "Anna Aktiv", "1001", True),
        (_konto(EHEMALIG), "Erik Ehemalig", "1002", False),
        (_konto(OHNE_STAMMSATZ), None, None, None),
    ]
    with (
        patch.object(
            urlaub_router,
            "konten_fuer_jahr_seite",
            new=AsyncMock(return_value=(zeilen, 3)),
        ),
        patch.object(
            urlaub_router,
            "konten_staende_batch",
            new=AsyncMock(return_value={uid: STAND for uid in (AKTIV, EHEMALIG, OHNE_STAMMSATZ)}),
        ),
    ):
        result = await urlaub_router.get_konten(
            request=_anfrage(),
            response=resp,
            jahr=2026,
            current_user=MagicMock(),
            tenant_id=TENANT,
            db=db,
        )

    assert {r.konto.user_id: r.konto.mitarbeiter_aktiv for r in result} == {
        AKTIV: True,
        EHEMALIG: False,
        OHNE_STAMMSATZ: None,
    }
    assert resp.headers["X-Total-Count"] == "3"
