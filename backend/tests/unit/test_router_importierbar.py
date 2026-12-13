"""Jeder Router muss importierbar sein - auch der noch nicht registrierte.

Ein nicht registrierter Router bricht beim Import still: der KeyError in
RATE_LIMITS und das 'Query' fuer einen Pfadparameter haben den Archiv-Router
unregistrierbar gemacht, ohne dass ein Test es bemerkte. Der Router haengt
an keinem anderen Router, wird also von keinem Test beruehrt - dieser
Waechter schliesst die Luecke.
"""
import importlib
import pkgutil

import pytest
from fastapi import APIRouter


def _router_module():
    import app.routers

    return [
        modul.name
        for modul in pkgutil.iter_modules(app.routers.__path__, "app.routers.")
        if not modul.name.endswith("__init__")
    ]


@pytest.mark.parametrize("modulname", _router_module())
def test_router_ist_importierbar(modulname):
    """Import-Fehler (fehlender Rate-Limit-Key, Query statt Path) faellt hier auf.

    FastAPI baut die Routen beim Import - ein Query-als-Pfadparameter
    scheitert genau dort.
    """
    modul = importlib.import_module(modulname)

    # Helfer-Module (z.B. kolonnen_mapping) haben keinen Router - die
    # Router-Module exportieren ihn unter 'router'.
    if any(isinstance(wert, APIRouter) for wert in vars(modul).values()):
        assert hasattr(modul, "router"), f"{modulname} hat kein router-Attribut"


def test_ratelimits_haben_default_wert():
    """RATE_LIMITS["default"] wird von mehreren Routern benutzt - ohne den
    Key bricht deren Import ab."""
    from app.core.rate_limits import RATE_LIMITS

    assert "default" in RATE_LIMITS, sorted(RATE_LIMITS)
