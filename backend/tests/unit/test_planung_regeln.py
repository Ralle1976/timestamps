"""Status chain and visibility horizon of planned entries (MS 9)."""
from datetime import datetime, timedelta, timezone

import pytest

from app.models.planung_eintrag import PLAN_STATUS
from app.schemas.planung_eintrag import PlanStatus
from app.services import planung_regeln as regeln

JETZT = datetime(2026, 3, 2, 12, 0, tzinfo=timezone.utc)


def test_status_listen_sind_synchron():
    assert set(regeln.UEBERGAENGE) == set(PLAN_STATUS)
    assert {status.value for status in PlanStatus} == set(PLAN_STATUS)
    assert regeln.SICHTBAR_STATUS <= set(PLAN_STATUS)
    assert regeln.VEROEFFENTLICHEND <= set(PLAN_STATUS)


@pytest.mark.parametrize("von,nach", [
    ("entwurf", "vorgemerkt"), ("entwurf", "freigegeben"), ("entwurf", "entfallen"),
    ("vorgemerkt", "entwurf"), ("vorgemerkt", "freigegeben"),
    ("freigegeben", "vorgemerkt"), ("freigegeben", "entwurf"),
    ("freigegeben", "bestaetigt"), ("freigegeben", "entfallen"),
    ("bestaetigt", "abgeschlossen"), ("bestaetigt", "entfallen"),
])
def test_erlaubte_uebergaenge(von, nach):
    assert regeln.uebergang_erlaubt(von, nach)


@pytest.mark.parametrize("von,nach", [
    ("entwurf", "bestaetigt"), ("entwurf", "abgeschlossen"),
    ("vorgemerkt", "bestaetigt"), ("vorgemerkt", "abgeschlossen"),
    ("bestaetigt", "freigegeben"), ("bestaetigt", "entwurf"),
    ("abgeschlossen", "entfallen"), ("abgeschlossen", "entwurf"),
    ("entfallen", "entwurf"), ("entfallen", "freigegeben"),
    ("entwurf", "unbekannt"),
])
def test_verbotene_uebergaenge(von, nach):
    assert not regeln.uebergang_erlaubt(von, nach)


def test_nur_entfallen_belastet_die_planung_nicht():
    assert all(regeln.zaehlt_als_geplant(status) for status in PLAN_STATUS if status != "entfallen")
    assert not regeln.zaehlt_als_geplant("entfallen")


def test_horizont_ist_die_obergrenze():
    assert regeln.sichtbar_bis(28, JETZT) == JETZT + timedelta(days=28)


@pytest.mark.parametrize("status,sichtbar", [
    ("entwurf", False), ("vorgemerkt", False), ("entfallen", False),
    ("freigegeben", True), ("bestaetigt", True), ("abgeschlossen", True),
])
def test_nur_frei_gegebene_status_sind_sichtbar(status, sichtbar):
    morgen = JETZT + timedelta(days=1)
    assert regeln.ist_sichtbar(status, morgen, regeln.sichtbar_bis(28, JETZT)) is sichtbar


def test_horizontgrenze_gilt():
    grenze = regeln.sichtbar_bis(28, JETZT)
    assert not regeln.ist_sichtbar("freigegeben", grenze + timedelta(minutes=1), grenze)
    assert regeln.ist_sichtbar("freigegeben", JETZT - timedelta(days=10), grenze)
