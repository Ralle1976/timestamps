"""Urlaubskonto deputy who left the company (#222) against the real database.

Guided flow including its dependants: the admin creates an account with a
deputy, the deputy is deactivated through the employee master, the option list
of the edit form no longer carries him – and the account still names him with
his status. Saving the form without a change keeps him, choosing another person
replaces him, choosing "kein Vertreter" clears him. A legacy reference to a
person outside the tenant stays unnamed.
"""
import pytest

from app.core.limiter import limiter
from tests.integration.db_support import (
    ADMIN_ID,
    OTHER_USER_ID,
    TENANT_ID,
    USER_ID,
    connect,
)
from tests.integration.test_urlaubskonten import (
    API,
    FREMDE_PERSON,
    JAHR,
    _anlage,
    _audit,
    _fremde_identitaeten,
    _konten,
    _kopf,
)

pytestmark = pytest.mark.integration

MITARBEITER = "/api/v1/mitarbeiter"


@pytest.fixture(autouse=True)
def _limiter_leeren():
    limiter.reset()


def _sql(anweisung, werte=()):
    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(anweisung, tuple(str(w) for w in werte))
    finally:
        conn.close()


def _vertreter(antwort):
    """(Kennung, Name, Stand) des Vertreters in einer Konto-Antwort."""
    konto = antwort["konto"]
    return konto["vertreter_id"], konto["vertreter_name"], konto["vertreter_aktiv"]


def _wahl(client, kopf):
    """Die Auswahl der aktiven Mitarbeiter, aus der das Vertreter-Select speist."""
    antwort = client.get("/api/v1/kalender/mitarbeiter", headers=kopf)
    assert antwort.status_code == 200, antwort.text
    return sorted(m["id"] for m in antwort.json())


def _namen_setzen():
    for name, user_id in (("Anna Aktiv", USER_ID), ("Ben Bande", OTHER_USER_ID), ("Ada Admin", ADMIN_ID)):
        _sql("UPDATE mitarbeiter SET name = %s WHERE id = %s", (name, user_id))


class TestAusgeschiedenerVertreter:
    def test_bleibt_eingetragen_und_wird_benannt(self, client, auth_headers):
        admin = _kopf(ADMIN_ID)
        _namen_setzen()
        ben = str(OTHER_USER_ID)

        # 1. Anlage mit aktivem Vertreter: die Antwort benennt ihn mit Stand
        anlage = _anlage(client, admin, vertreter_id=ben)
        assert anlage.status_code == 201, anlage.text
        konto_id = anlage.json()["konto"]["id"]
        assert _vertreter(anlage.json()) == (ben, "Ben Bande", True)
        assert _wahl(client, admin) == sorted([str(USER_ID), str(ADMIN_ID), ben])

        # 2. Der Vertreter scheidet ueber den Stammsatz aus
        austritt = client.patch(f"{MITARBEITER}/{ben}", headers=admin, json={"is_active": False})
        assert austritt.status_code == 200, austritt.text
        assert austritt.json()["is_active"] is False

        # 3. Die Auswahl fuehrt nur Aktive: Er fehlt dort, das Konto traegt ihn noch.
        #    Hier zeigte das Select "kein Vertreter" und sendete doch seine Kennung.
        assert _wahl(client, admin) == sorted([str(USER_ID), str(ADMIN_ID)])
        assert _konten() == [(str(TENANT_ID), str(USER_ID), ben, None, None, None)]

        # 4. Liste und eigener Stand benennen ihn mit seinem Stand
        liste = client.get(API, headers=admin, params={"jahr": JAHR})
        assert len(liste.json()) == 1, liste.text
        assert _vertreter(liste.json()[0]) == (ben, "Ben Bande", False)
        mein = client.get(f"{API}/me", headers=auth_headers, params={"jahr": JAHR})
        assert mein.status_code == 200, mein.text
        assert _vertreter(mein.json()) == (ben, "Ben Bande", False)

        # 5. Das Formular sendet alle Felder: unveraendert speichern laesst ihn im Konto
        formular = {
            "jahresanspruch_tage": 30,
            "uebertrag_tage": 0,
            "vertreter_id": ben,
            "eintrittsdatum": None,
            "austrittsdatum": None,
            "notiz": None,
        }
        gleich = client.patch(f"{API}/{konto_id}", headers=admin, json=formular)
        assert gleich.status_code == 200, gleich.text
        assert _vertreter(gleich.json()) == (ben, "Ben Bande", False)

        # 6. Bewusst anders entschieden: eine andere Person, dann gar keine
        anders = client.patch(f"{API}/{konto_id}", headers=admin, json={"vertreter_id": str(ADMIN_ID)})
        assert anders.status_code == 200, anders.text
        assert _vertreter(anders.json()) == (str(ADMIN_ID), "Ada Admin", True)
        keiner = client.patch(f"{API}/{konto_id}", headers=admin, json={"vertreter_id": None})
        assert keiner.status_code == 200, keiner.text
        assert _vertreter(keiner.json()) == (None, None, None)
        assert _konten()[0][2] is None

        # 7. Jede Annahme genau ein Eintrag
        assert _audit() == {"urlaubskonto_create": 1, "urlaubskonto_update": 3}


class TestVerweisAusserhalbDesMandants:
    def test_altverweis_bleibt_unbenannt(self, client, auth_headers):
        """Ein Verweis ohne Stammsatz im Mandanten (Altbestand vor #118): Die
        Kennung bleibt gespeichert, ihr Name kommt nie ueber die Mandanten-Grenze."""
        _fremde_identitaeten()
        admin = _kopf(ADMIN_ID)
        konto_id = _anlage(client, admin).json()["konto"]["id"]
        _sql("UPDATE urlaubskonten SET vertreter_id = %s WHERE id = %s", (FREMDE_PERSON, konto_id))

        liste = client.get(API, headers=admin, params={"jahr": JAHR})
        assert _vertreter(liste.json()[0]) == (str(FREMDE_PERSON), None, None)
        assert "Fremde Person" not in liste.text
        mein = client.get(f"{API}/me", headers=auth_headers, params={"jahr": JAHR})
        assert _vertreter(mein.json()) == (str(FREMDE_PERSON), None, None)

        # Der Admin raeumt den Altverweis auf, ohne die Kennung je zu kennen
        weg = client.patch(f"{API}/{konto_id}", headers=admin, json={"vertreter_id": None})
        assert weg.status_code == 200, weg.text
        assert _vertreter(weg.json()) == (None, None, None)
        assert _konten()[0][2] is None
