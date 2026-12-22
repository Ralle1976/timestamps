"""HTTP-Grenze des Urlaubskonto-Ledgers (/urlaubskonten/bewegungen, eigener Router):
Lesen, Buchen und Storno nach Rolle und Bereich. Die Konten-Routen prueft
test_urlaubskonten_rbac.py."""
import uuid
from types import SimpleNamespace

import pytest

from app.core.limiter import limiter
from tests.unit.urlaubskonten_fixtures import baue_app, client_fuer, db_mit_mitarbeitern, konto, mitarbeiter


@pytest.fixture(autouse=True)
def _limits_zuruecksetzen():
    limiter.reset()


@pytest.mark.parametrize(
    ("rolle", "darf"),
    [("admin", True), ("sachbearbeiter_lohn", True), ("mitarbeiter", False), ("pruefer_readonly", False)],
)
def test_ledger_buchen_nur_admin_und_lohn(rolle, darf):
    """Die Schreib-Guard sitzt vor der Body-Pruefung: kein Schreiber -> 403,
    Schreiber kommt bis zur Validierung (leerer Body -> 422)."""
    client = client_fuer(baue_app(), konto(rolle))
    antwort = client.post("/api/v1/urlaubskonten/bewegungen", json={})
    assert antwort.status_code == (422 if darf else 403)


@pytest.mark.parametrize(
    ("rolle", "fremdes_ledger", "storno"),
    [
        ("admin", 200, 422),
        ("sachbearbeiter_lohn", 200, 422),
        ("pruefer_readonly", 200, 403),
        ("mitarbeiter", 403, 403),
    ],
)
def test_ledger_lesen_und_storno_nach_rolle(rolle, fremdes_ledger, storno):
    """Fremde Bewegungen lesen duerfen Admin, Lohn und Pruefer; stornieren nur
    Schreiber. Schreiber kommen beim Storno bis zur Body-Pruefung (leer -> 422)."""
    client = client_fuer(baue_app(), konto(rolle))
    fremd = uuid.uuid4()
    antwort = client.get(f"/api/v1/urlaubskonten/bewegungen?user_id={fremd}&jahr=2026")
    assert antwort.status_code == fremdes_ledger
    antwort = client.post(f"/api/v1/urlaubskonten/bewegungen/{uuid.uuid4()}/storno", json={})
    assert antwort.status_code == storno


@pytest.mark.parametrize("rolle", ["disponent", "projektleiter", "kolonnenführer"])
def test_leitungsrollen_lesen_kein_ledger(rolle):
    """#123: Lesen duerfen nur Admin, Lohn und Pruefer. Die Leitungsrollen einer
    Abteilung kommen durch die Bereichspruefung fuer ihre Kollegen; der
    Rollencheck davor ist ihre einzige Schranke."""
    kollege = uuid.uuid4()
    client = client_fuer(
        baue_app(),
        konto(rolle, abteilung="Tiefbau"),
        db=db_mit_mitarbeitern([mitarbeiter(kollege, "Tiefbau")]),
    )
    antwort = client.get(f"/api/v1/urlaubskonten/bewegungen?user_id={kollege}&jahr=2026")
    assert antwort.status_code == 403


def test_lohn_bucht_nur_im_eigenen_bereich():
    """Buchen und Storno laufen ueber dieselbe Bereichspruefung wie das Lesen."""
    fremd = uuid.uuid4()
    buchung = SimpleNamespace(id=uuid.uuid4(), user_id=fremd, vorgangsart="korrektur", periode_monat=None)
    client = client_fuer(
        baue_app(),
        konto("sachbearbeiter_lohn", abteilung="Tiefbau"),
        db=db_mit_mitarbeitern([mitarbeiter(fremd, "Verwaltung")], buchung),
    )
    daten = {
        "user_id": str(fremd),
        "vorgangsart": "korrektur",
        "betrag": "-2",
        "gueltig_am": "2026-12-18",
        "grund": "Korrektur",
    }
    antwort = client.post("/api/v1/urlaubskonten/bewegungen", json=daten)
    assert antwort.status_code == 403
    antwort = client.post(f"/api/v1/urlaubskonten/bewegungen/{buchung.id}/storno", json={"grund": "Korrektur"})
    assert antwort.status_code == 403


def test_lohn_liest_nur_im_eigenen_bereich():
    """Das Lesen läuft über dieselbe echte Bereichsprüfung: Der Kollege der
    eigenen Abteilung ist sichtbar (#123: Ledger für die Lohnsachbearbeitung),
    die fremde Abteilung nicht."""
    kollege, fremd = uuid.uuid4(), uuid.uuid4()
    lohn = konto("sachbearbeiter_lohn", abteilung="Tiefbau")
    im_bereich = client_fuer(baue_app(), lohn, db=db_mit_mitarbeitern([mitarbeiter(kollege, "Tiefbau")]))
    antwort = im_bereich.get(f"/api/v1/urlaubskonten/bewegungen?user_id={kollege}&jahr=2026")
    assert antwort.status_code == 200
    ausserhalb = client_fuer(baue_app(), lohn, db=db_mit_mitarbeitern([mitarbeiter(fremd, "Verwaltung")]))
    antwort = ausserhalb.get(f"/api/v1/urlaubskonten/bewegungen?user_id={fremd}&jahr=2026")
    assert antwort.status_code == 403
