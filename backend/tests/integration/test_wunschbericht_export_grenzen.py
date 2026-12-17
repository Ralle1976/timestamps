"""Integrationstests der Wunschbericht-Grenzen: Export-Limits, Audit, Formelschutz."""
import csv
import io

import openpyxl
import pytest

from app.core.limiter import limiter
from tests.integration.db_support import ADMIN_ID
from tests.integration.ms3_support import count_audit
from tests.integration.wave11_buchungen_support import WUNSCHBERICHT, bericht, buchungen_anlegen
from tests.integration.wave11_support import MAERZ


@pytest.fixture(autouse=True)
def _rate_limits_zuruecksetzen():
    limiter.reset()
    yield
    limiter.reset()


@pytest.mark.integration
def test_grenzen_gelten_auch_fuer_den_export(client, auth_headers_admin):
    spec = {"spalten": ["mitarbeiter", "tag"]}

    def export(format, **abweichung):
        return client.post(
            f"{WUNSCHBERICHT}/export", json={**MAERZ, **spec, "format": format, **abweichung}, headers=auth_headers_admin
        )

    zu_lang = export("csv", von="2025-03-01")
    assert zu_lang.status_code == 422
    assert "höchstens 366 Tage" in zu_lang.json()["detail"]

    # Extremdaten liefern sonst einen Serverfehler statt einer Abweisung
    for zeitraum in ({"von": "9999-12-01", "bis": "9999-12-31"}, {"von": "0001-01-01", "bis": "0001-01-31"}):
        assert export("csv", **zeitraum).status_code == 422

    # Wertelisten und Einzelwerte sind begrenzt: Parametermenge und Kopfzeile haben ein Mass
    riesige_liste = [{"spalte": "wochentag", "operator": "in", "wert": ["Montag"] * 101}]
    langer_wert = [{"spalte": "auftrag", "operator": "contains", "wert": "Br" + "ü" * 200}]
    for format in ("csv", "pdf"):
        assert export(format, filter=riesige_liste).status_code == 422
        assert export(format, filter=langer_wert).status_code == 422


@pytest.mark.integration
def test_audit_nur_beim_export(client, auth_headers_admin):
    buchungen_anlegen()
    spec = {"spalten": ["mitarbeiter", "tag"]}
    vorher = count_audit("analytics_export", ADMIN_ID)

    assert bericht(client, auth_headers_admin, **spec)["zeilen_anzahl"] == 4
    assert count_audit("analytics_export", ADMIN_ID) == vorher

    res = client.post(f"{WUNSCHBERICHT}/export", json={**MAERZ, **spec, "format": "csv"}, headers=auth_headers_admin)
    assert res.status_code == 200
    assert count_audit("analytics_export", ADMIN_ID) == vorher + 1


@pytest.mark.integration
def test_formeln_aus_freitext_werden_im_export_entschaerft(client, auth_headers_admin):
    grund = '=HYPERLINK("http://boes.example";"Klick")'
    buchungen_anlegen(unproduktiv_grund=grund)
    spec = {
        "spalten": ["tag", "unproduktiv_grund"],
        "filter": [{"spalte": "unproduktiv_grund", "operator": "contains", "wert": "HYPERLINK"}],
    }

    # der Bericht zeigt den gespeicherten Text unveraendert
    assert bericht(client, auth_headers_admin, **spec)["zeilen"] == [["10.03.2026", grund]]

    csv_res = client.post(f"{WUNSCHBERICHT}/export", json={**MAERZ, **spec, "format": "csv"}, headers=auth_headers_admin)
    assert csv_res.status_code == 200
    zeilen = list(csv.reader(io.StringIO(csv_res.content.decode("utf-8-sig")), delimiter=";"))
    assert zeilen[9] == ["10.03.2026", f"'{grund}"]

    xlsx = client.post(f"{WUNSCHBERICHT}/export", json={**MAERZ, **spec, "format": "xlsx"}, headers=auth_headers_admin)
    blatt = openpyxl.load_workbook(io.BytesIO(xlsx.content)).active
    assert blatt.cell(10, 2).value == f"'{grund}"
