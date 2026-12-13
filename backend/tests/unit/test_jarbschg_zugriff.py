"""Jugendschutzdaten: nur eigene Daten oder Mandanten-Admin.

Die JArbSchG-Endpunkte waren nur tenant-scoped: jeder angemeldete
Mitarbeiter konnte Geburtsdatum, Altersgruppe, Restriktionen und
Verstoesse jedes Kollegen im Mandanten lesen. Bei Minderjaehrigen sind das
personenbezogene Daten besonderer Kategorie (DSGVO Art. 9).
"""
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.routers.jarbschg import _ziel_employee_id

NUTZER = uuid4()
FREMDER = uuid4()


def _current_user(rolle: str, user_id=NUTZER):
    return SimpleNamespace(
        user_id=user_id,
        tenant_id=uuid4(),
        mitarbeiter=SimpleNamespace(rolle=rolle, is_active=True),
    )


def test_eigene_daten_sind_erlaubt():
    assert _ziel_employee_id(_current_user("gehilfe"), NUTZER) == NUTZER


def test_fremde_daten_sind_fuer_maitarbeiter_gesperrt():
    with pytest.raises(HTTPException) as fehler:
        _ziel_employee_id(_current_user("gehilfe"), FREMDER)
    assert fehler.value.status_code == 403


def test_kolonnenfuehrer_darf_fremde_daten_nicht_lesen():
    """kolonnenführer hat Betriebsrechte, aber nicht auf die Daten
    Minderjaehriger - der Tenant-Admin reicht hier nicht."""
    with pytest.raises(HTTPException) as fehler:
        _ziel_employee_id(_current_user("kolonnenführer"), FREMDER)
    assert fehler.value.status_code == 403


def test_admin_darf_fremde_daten_lesen():
    assert _ziel_employee_id(_current_user("admin"), FREMDER) == FREMDER


def test_inaktiver_admin_darf_nicht():
    current_user = _current_user("admin")
    current_user.mitarbeiter.is_active = False
    with pytest.raises(HTTPException) as fehler:
        _ziel_employee_id(current_user, FREMDER)
    assert fehler.value.status_code == 403
