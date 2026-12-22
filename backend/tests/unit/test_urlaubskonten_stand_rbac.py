"""HTTP boundary of the balance (/urlaubskonten/stand): the answer for the
account tab of the employee drawer (#108) shares the read gate of the ledger.
Ledger and accounts are covered by test_urlaubskonten_ledger_rbac.py and
test_urlaubskonten_rbac.py."""
import uuid
from unittest.mock import AsyncMock

import pytest

from app.core.limiter import limiter
from app.routers import urlaubskonten_bewegungen as bewegungen_router
from tests.unit.urlaubskonten_fixtures import (
    STAND,
    baue_app,
    client_fuer,
    db_mit_mitarbeitern,
    konto,
    konto_zeile,
    mitarbeiter,
)

STAND_URL = "/api/v1/urlaubskonten/stand?user_id={}&jahr=2026"


@pytest.fixture(autouse=True)
def _limits_zuruecksetzen():
    limiter.reset()


def stand_mit_konto(monkeypatch):
    """Every account lookup finds an account with the balance of the harness."""
    monkeypatch.setattr(bewegungen_router, "konto_holen", AsyncMock(return_value=konto_zeile(uuid.uuid4())))
    monkeypatch.setattr(bewegungen_router, "konto_stand", AsyncMock(return_value=dict(STAND)))


def test_stand_ohne_login_ist_401():
    antwort = client_fuer(baue_app()).get(STAND_URL.format(uuid.uuid4()))
    assert antwort.status_code == 401


@pytest.mark.parametrize(
    ("rolle", "erwartet"),
    [("admin", 200), ("sachbearbeiter_lohn", 200), ("pruefer_readonly", 200), ("mitarbeiter", 403)],
)
def test_stand_fremdes_konto_wie_das_ledger(monkeypatch, rolle, erwartet):
    """Admin, payroll and auditor read, nobody else does – like the movements."""
    stand_mit_konto(monkeypatch)
    antwort = client_fuer(baue_app(), konto(rolle)).get(STAND_URL.format(uuid.uuid4()))
    assert antwort.status_code == erwartet


@pytest.mark.parametrize("rolle", ["disponent", "projektleiter", "kolonnenführer"])
def test_leitungsrollen_lesen_keinen_stand(rolle):
    """As with the ledger, the role check is the only gate for lead roles."""
    kollege = uuid.uuid4()
    client = client_fuer(
        baue_app(),
        konto(rolle, abteilung="Tiefbau"),
        db=db_mit_mitarbeitern([mitarbeiter(kollege, "Tiefbau")]),
    )
    assert client.get(STAND_URL.format(kollege)).status_code == 403


def test_stand_ohne_kontostammsatz(monkeypatch):
    """The account record (note, entry date) stays admin-only (#123); the
    balance belongs to the ledger, where payroll and auditor work."""
    stand_mit_konto(monkeypatch)
    antwort = client_fuer(baue_app(), konto("sachbearbeiter_lohn")).get(STAND_URL.format(uuid.uuid4()))
    assert antwort.status_code == 200
    assert antwort.json() == {
        "jahr": 2026,
        "jahresanspruch_tage": 30.0,
        "anspruch_anteilig_tage": 30.0,
        "uebertrag_tage": 2.0,
        "uebertrag_verfallen": False,
        "verfallen_am": "2027-03-31",
        "verbraucht_tage": 5.0,
        "bewegungen_tage": 0.0,
        "verbleibend_tage": 27.0,
        "gesamtkontingent_tage": 32.0,
    }


def test_eigenes_konto_liest_jeder(monkeypatch):
    stand_mit_konto(monkeypatch)
    eigener = konto("mitarbeiter")
    antwort = client_fuer(baue_app(), eigener).get(STAND_URL.format(eigener.user_id))
    assert antwort.status_code == 200


def test_stand_ohne_konto_ist_404(monkeypatch):
    """No account is the answer 'no account', not an error – as with /urlaubskonten/me."""
    monkeypatch.setattr(bewegungen_router, "konto_holen", AsyncMock(return_value=None))
    antwort = client_fuer(baue_app(), konto("admin")).get(STAND_URL.format(uuid.uuid4()))
    assert antwort.status_code == 404


def test_stand_lohn_nur_im_eigenen_bereich(monkeypatch):
    """The scope check of reading applies to the balance too."""
    stand_mit_konto(monkeypatch)
    kollege, fremd = uuid.uuid4(), uuid.uuid4()
    lohn = konto("sachbearbeiter_lohn", abteilung="Tiefbau")
    im_bereich = client_fuer(baue_app(), lohn, db=db_mit_mitarbeitern([mitarbeiter(kollege, "Tiefbau")]))
    assert im_bereich.get(STAND_URL.format(kollege)).status_code == 200
    ausserhalb = client_fuer(baue_app(), lohn, db=db_mit_mitarbeitern([mitarbeiter(fremd, "Verwaltung")]))
    assert ausserhalb.get(STAND_URL.format(fremd)).status_code == 403


@pytest.mark.parametrize("jahr", ["1999", "2101", "abc"])
def test_stand_lehnt_unplausible_jahre_ab(jahr):
    url = f"/api/v1/urlaubskonten/stand?user_id={uuid.uuid4()}&jahr={jahr}"
    assert client_fuer(baue_app(), konto("admin")).get(url).status_code == 422
