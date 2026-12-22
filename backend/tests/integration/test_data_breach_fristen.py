"""72-Stunden-Frist, Liste und Rechte des Datenpannen-Registers.

Die Liste antwortete frueher 500, sobald eine Panne existierte, und zaehlte nur
die Seite (#251). Die Zusaetze hier belegen Frist und Zaehler ueber API und
Datenbank; Melden und Einstufen stehen in test_data_breach.
"""
import pytest

from tests.integration.data_breach_support import (
    API,
    behoerde_melden,
    fremder_admin_headers,  # noqa: F401 — Fixture
    frist_naeher_ruecken,
    frist_verstreichen_lassen,
    klassifizieren,
    lesen,
    melden,
    pruefer_headers,  # noqa: F401 — Fixture
    rate_limiter_zurueck,  # noqa: F401 — Fixture (autouse)
    zeile,
)
from tests.integration.db_support import USER_ID

pytestmark = [pytest.mark.integration, pytest.mark.dsgvo, pytest.mark.critical]

SCHREIBROUTEN = {
    "classify": {},
    "notify-authority": {},
    "notify-users": {"user_ids": [str(USER_ID)]},
    "remediation": {"action": "Zugriff gesperrt"},
    "close": {"closure_reason": "Vorfall abgeschlossen"},
}


def _liste(client, headers, **params) -> dict:
    return client.get(f"{API}/list", headers=headers, params=params).json()


class Test72HourRule:
    def test_deadline_warning_before_expiry(self, client, auth_headers_admin):
        kennung = melden(client, auth_headers_admin)["id"]
        frist_naeher_ruecken(kennung, 10)

        panne = lesen(client, auth_headers_admin, kennung)

        assert 9.9 < panne["hours_until_deadline"] <= 10
        assert panne["is_overdue"] is False

    def test_overdue_flag_after_72h(self, client, auth_headers_admin):
        kennung = melden(client, auth_headers_admin, affected_data=["financial"])["id"]
        klassifizieren(client, auth_headers_admin, kennung)
        frist_verstreichen_lassen(kennung)

        panne = lesen(client, auth_headers_admin, kennung)

        assert panne["is_overdue"] is True
        assert panne["hours_until_deadline"] < 0
        assert _liste(client, auth_headers_admin)["overdue_breaches"] == 1

    def test_notification_stops_countdown(self, client, auth_headers_admin):
        kennung = melden(client, auth_headers_admin, affected_data=["financial"])["id"]
        klassifizieren(client, auth_headers_admin, kennung)
        frist_verstreichen_lassen(kennung)
        behoerde_melden(client, auth_headers_admin, kennung)

        assert lesen(client, auth_headers_admin, kennung)["is_overdue"] is False
        assert _liste(client, auth_headers_admin)["overdue_breaches"] == 0

    def test_unclassified_breach_is_overdue(self, client, auth_headers_admin):
        """Die 72-Stunden-Frist wartet nicht auf die Einstufung."""
        kennung = melden(client, auth_headers_admin)["id"]
        frist_verstreichen_lassen(kennung)

        assert lesen(client, auth_headers_admin, kennung)["is_overdue"] is True

    def test_low_risk_is_never_overdue(self, client, auth_headers_admin):
        kennung = melden(client, auth_headers_admin)["id"]
        klassifizieren(client, auth_headers_admin, kennung)
        frist_verstreichen_lassen(kennung)

        assert lesen(client, auth_headers_admin, kennung)["is_overdue"] is False
        assert _liste(client, auth_headers_admin)["overdue_breaches"] == 0


class TestBreachList:
    def test_list_breaches_for_tenant(self, client, auth_headers_admin):
        kennungen = [melden(client, auth_headers_admin)["id"] for _ in range(3)]

        koerper = _liste(client, auth_headers_admin)

        assert [p["id"] for p in koerper["items"]] == list(reversed(kennungen))
        assert (koerper["total"], koerper["open_breaches"], koerper["overdue_breaches"]) == (3, 3, 0)
        assert (koerper["page"], koerper["page_size"]) == (1, 20)

    def test_list_counts_cover_all_pages(self, client, auth_headers_admin):
        """Die Zaehler gehen ueber alle Zeilen, nicht ueber die Seite (#251)."""
        for _ in range(3):
            melden(client, auth_headers_admin)

        koerper = _liste(client, auth_headers_admin, page_size=1)

        assert len(koerper["items"]) == 1
        assert (koerper["total"], koerper["open_breaches"]) == (3, 3)

    def test_list_breaches_filter_by_status(self, client, auth_headers_admin):
        bewertet = melden(client, auth_headers_admin)["id"]
        klassifizieren(client, auth_headers_admin, bewertet)
        melden(client, auth_headers_admin)

        koerper = _liste(client, auth_headers_admin, status="RISK_ASSESSMENT")

        assert [p["id"] for p in koerper["items"]] == [bewertet]
        assert koerper["total"] == 1
        assert koerper["open_breaches"] == 2

    def test_list_rejects_unknown_status(self, client, auth_headers_admin):
        antwort = client.get(f"{API}/list", headers=auth_headers_admin, params={"status": "offen"})

        assert antwort.status_code == 422

    def test_list_breaches_tenant_isolation(self, client, auth_headers_admin, fremder_admin_headers):
        kennung = melden(client, auth_headers_admin)["id"]

        fremd = _liste(client, fremder_admin_headers)

        assert (fremd["total"], fremd["items"], fremd["open_breaches"], fremd["overdue_breaches"]) == (
            0,
            [],
            0,
            0,
        )
        assert client.get(f"{API}/{kennung}", headers=fremder_admin_headers).status_code == 404


# --- Rechte ---


@pytest.mark.parametrize("route", sorted(SCHREIBROUTEN))
@pytest.mark.parametrize("rolle", ["mitarbeiter", "pruefer"])
def test_schreibrouten_verlangen_admin(
    client, auth_headers, pruefer_headers, auth_headers_admin, route, rolle
):
    """Jede Schreibroute verlangt Admin - auch der neue Abschluss."""
    kennung = melden(client, auth_headers_admin)["id"]
    kopf = auth_headers if rolle == "mitarbeiter" else pruefer_headers

    antwort = client.post(f"{API}/{kennung}/{route}", headers=kopf, json=SCHREIBROUTEN[route])

    assert antwort.status_code == 403, antwort.text
    assert zeile(kennung)["status"] == "DETECTED"


def test_leserouten_admin_oder_pruefer(client, auth_headers, pruefer_headers, auth_headers_admin):
    kennung = melden(client, auth_headers_admin)["id"]

    for pfad in (f"{API}/list", f"{API}/{kennung}", f"{API}/{kennung}/timeline"):
        assert client.get(pfad, headers=auth_headers).status_code == 403
        assert client.get(pfad, headers=pruefer_headers).status_code == 200
