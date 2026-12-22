"""Gate S of #235 in a double: two routes reject a crew or an order from
outside the tenant before they write. The double answers the cycle and the
crew of the route; a foreign id is one it does not know. The 500s of the
original against PostgreSQL are in tests/integration/test_kolonne_referenzen.py.
"""
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.schichtplan as schichtplan_mod
import app.routers.zeiterfassung_kolonne as kolonne_mod

MANDANT = uuid.uuid4()
NIL = uuid.UUID(int=0)
KENNUNGEN = pytest.mark.parametrize("kennung", [uuid.uuid4(), NIL], ids=["unbekannt", "nil"])


def _request(path):
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": path,
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "query_string": b"",
        }
    )


def _einzig(wert):
    return SimpleNamespace(scalar_one_or_none=lambda: wert)


def _session(*funde):
    """A session whose lookups answer `funde` in order."""
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[_einzig(wert) for wert in funde])
    return db


@KENNUNGEN
async def test_gruppe_422_vor_der_zeile(kennung):
    db = _session(SimpleNamespace(id=uuid.uuid4()), None)  # the cycle exists, the crew does not

    with (
        pytest.raises(HTTPException) as fehler,
        patch.object(schichtplan_mod.AuditRepo, "log", new=AsyncMock()) as audit,
    ):
        await schichtplan_mod.create_gruppe(
            _request("/api/v1/schichtplan/gruppen"),
            schichtplan_mod.SchichtGruppeRequest(
                name="Gruppe A", zyklus_id=uuid.uuid4(), kolonne_id=kennung
            ),
            SimpleNamespace(user_id=uuid.uuid4()),
            MANDANT,
            db,
        )

    assert fehler.value.status_code == 422
    assert fehler.value.detail == "Kolonne gehoert nicht zum eigenen Mandanten"
    db.add.assert_not_called()
    audit.assert_not_called()


@KENNUNGEN
async def test_stempel_422_vor_dem_ersten_stempel(kennung):
    db = _session(SimpleNamespace(id=uuid.uuid4(), kolonnenfuehrer_id=None), None)
    admin = SimpleNamespace(user_id=uuid.uuid4(), mitarbeiter=SimpleNamespace(rolle="admin", is_active=True))

    with pytest.raises(HTTPException) as fehler:
        await kolonne_mod.kolonne_stempeln(
            _request("/api/v1/zeiterfassung/kolonne-stempeln"),
            kolonne_mod.KolonneStempelRequest(kolonne_id=uuid.uuid4(), typ="kommen", auftrag_id=kennung),
            admin,
            MANDANT,
            db,
        )

    assert fehler.value.status_code == 422
    assert fehler.value.detail == "Auftrag gehoert nicht zum eigenen Mandanten"
    db.add.assert_not_called()
    db.commit.assert_not_called()
