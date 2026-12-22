"""Urlaubskonten admin workflow (#118) against the real database.

Guided flow including its dependants: an admin creates an account with a
deputy, the owner reads the stand, a ledger booking changes it, the
employment window is patched, and the collision check flags the deputy's
approved absence. Around it every rejected write leaves no row and no audit
entry: references outside the tenant (404), a reversed window (422/400),
other roles (403) and other tenants (404).
"""
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import settings
from app.core.limiter import limiter
from tests.integration.db_support import (
    ADMIN_ID,
    OTHER_TENANT_ID,
    OTHER_USER_ID,
    TENANT_ID,
    USER_ID,
    connect,
)

pytestmark = pytest.mark.integration

JAHR = 2031
API = "/api/v1/urlaubskonten"
FENSTER_UMGEKEHRT = "austrittsdatum liegt vor eintrittsdatum"
NIL = "00000000-0000-0000-0000-000000000000"
FREMDE_PERSON, FREMDER_ADMIN = uuid.uuid4(), uuid.uuid4()  # employees of the other tenant


@pytest.fixture(autouse=True)
def _limiter_leeren():
    limiter.reset()


def _kopf(sub, tenant_id=TENANT_ID):
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(sub),
            "tenant_id": str(tenant_id),
            "aud": "authenticated",
            "role": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "iat": int(now.timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    return {"Authorization": f"Bearer {token}"}


def _sql(anweisung, werte=(), *, zeilen=False):
    """Runs a statement as the table owner, outside the app's session."""
    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(anweisung, tuple(str(w) if isinstance(w, uuid.UUID) else w for w in werte))
            return cur.fetchall() if zeilen else None
    finally:
        conn.close()


def _konten():
    return _sql(
        "SELECT tenant_id::text, user_id::text, vertreter_id::text,"
        " eintrittsdatum::text, austrittsdatum::text, notiz"
        " FROM urlaubskonten ORDER BY created_at",
        zeilen=True,
    )


def _audit():
    zeilen = _sql(
        "SELECT aktion, count(*) FROM audit_log WHERE aktion = ANY(%s) GROUP BY aktion",
        (["urlaubskonto_create", "urlaubskonto_update", "create_urlaub_bewegung"],),
        zeilen=True,
    )
    return dict(zeilen)


def _anlage(client, kopf, **felder):
    return client.post(
        API,
        headers=kopf,
        json={"user_id": str(USER_ID), "jahr": JAHR, "jahresanspruch_tage": 30, **felder},
    )


def _fremde_identitaeten():
    """The fixtures seed own rows only; the other tenant gets an employee and an admin."""
    _sql(
        "INSERT INTO mitarbeiter (id, tenant_id, auth_user_id, email, name, rolle,"
        " erfasst_eigene_zeit, is_active) VALUES"
        " (%s, %s, %s, 'fremd.person@testbetrieb.de', 'Fremde Person', 'mitarbeiter', true, true),"
        " (%s, %s, %s, 'fremd.admin@testbetrieb.de', 'Fremder Admin', 'admin', false, true)",
        (
            FREMDE_PERSON, OTHER_TENANT_ID, FREMDE_PERSON,
            FREMDER_ADMIN, OTHER_TENANT_ID, FREMDER_ADMIN,
        ),
    )


class TestWorkflow:
    def test_anlegen_lesen_buchen_patchen(self, client, auth_headers):
        admin = _kopf(ADMIN_ID)

        # 1. Anlage mit Vertreter
        anlage = _anlage(client, admin, vertreter_id=str(OTHER_USER_ID))
        assert anlage.status_code == 201, anlage.text
        konto_id = anlage.json()["konto"]["id"]
        assert anlage.json()["konto"]["vertreter_id"] == str(OTHER_USER_ID)
        assert anlage.json()["stand"]["anspruch_anteilig_tage"] == 30.0

        # 2. Liste und eigener Stand zeigen es
        liste = client.get(API, headers=admin, params={"jahr": JAHR})
        assert [eintrag["konto"]["id"] for eintrag in liste.json()] == [konto_id]
        mein = client.get(f"{API}/me", headers=auth_headers, params={"jahr": JAHR})
        assert mein.status_code == 200, mein.text
        assert mein.json()["konto"]["vertreter_id"] == str(OTHER_USER_ID)

        # 3. Buchung aendert den Stand
        buchung = client.post(
            f"{API}/bewegungen",
            headers=admin,
            json={
                "user_id": str(USER_ID),
                "vorgangsart": "korrektur",
                "betrag": -2,
                "gueltig_am": f"{JAHR}-06-01",
                "grund": "Korrektur Urlaubskonto",
            },
        )
        assert buchung.status_code == 201, buchung.text
        stand = client.get(f"{API}/me", headers=auth_headers, params={"jahr": JAHR}).json()["stand"]
        assert (stand["bewegungen_tage"], stand["gesamtkontingent_tage"]) == (-2.0, 28.0)

        # 4. Fenster setzen: Eintritt am 01.07. halbiert den Anspruch
        eintritt = client.patch(f"{API}/{konto_id}", headers=admin, json={"eintrittsdatum": f"{JAHR}-07-01"})
        assert eintritt.status_code == 200, eintritt.text
        assert eintritt.json()["stand"]["anspruch_anteilig_tage"] == 15.0

        # 5. Abgelehnt: Austritt vor dem gespeicherten Eintritt (Body fuer sich gueltig)
        verfrueht = client.patch(f"{API}/{konto_id}", headers=admin, json={"austrittsdatum": f"{JAHR}-06-01"})
        assert (verfrueht.status_code, verfrueht.json()) == (400, {"detail": FENSTER_UMGEKEHRT})

        # 6. Abgelehnt: beide Daten im Body, umgekehrt
        beides = client.patch(
            f"{API}/{konto_id}", headers=admin,
            json={"eintrittsdatum": f"{JAHR}-08-01", "austrittsdatum": f"{JAHR}-07-01"},
        )
        assert beides.status_code == 422, beides.text
        assert FENSTER_UMGEKEHRT in beides.text
        konto = client.get(f"{API}/me", headers=auth_headers, params={"jahr": JAHR}).json()["konto"]
        assert (konto["eintrittsdatum"], konto["austrittsdatum"]) == (f"{JAHR}-07-01", None)

        # 7. Gueltiges Fenster 01.07.-31.12.
        ok = client.patch(f"{API}/{konto_id}", headers=admin, json={"austrittsdatum": f"{JAHR}-12-31"})
        assert ok.status_code == 200, ok.text
        assert ok.json()["stand"]["anspruch_anteilig_tage"] == 15.0

        # 8. Der Vertreter ist der, den die Kollisionspruefung kennt
        kolonne = uuid.uuid4()
        _sql("INSERT INTO kolonnen (id, tenant_id, name) VALUES (%s, %s, 'Kolonne Test')", (kolonne, TENANT_ID))
        _sql(
            "INSERT INTO kolonne_mitglied (tenant_id, kolonne_id, user_id) VALUES (%s, %s, %s), (%s, %s, %s)",
            (TENANT_ID, kolonne, USER_ID, TENANT_ID, kolonne, OTHER_USER_ID),
        )
        # Vertreter braucht ein Urlaubskonto
        vertreter_konto = client.post(
            "/api/v1/urlaubskonten",
            headers=admin,
            json={"user_id": str(OTHER_USER_ID), "jahr": JAHR, "jahresanspruch_tage": 30},
        )
        assert vertreter_konto.status_code == 201, vertreter_konto.text
        urlaub = client.post(
            "/api/v1/antraege",
            headers=_kopf(OTHER_USER_ID),
            json={
                "typ": "urlaub",
                "von_datum": f"{JAHR}-03-04",
                "bis_datum": f"{JAHR}-03-06",
                "grund": "Urlaub der Vertretung",
            },
        )
        assert urlaub.status_code == 201, urlaub.text
        genehmigt = client.patch(
            f"/api/v1/antraege/{urlaub.json()['id']}/approve",
            headers=admin,
            json={"status": "genehmigt"},
        )
        assert genehmigt.status_code == 200, genehmigt.text
        kollisionen = client.get(
            f"{API}/kollisionen",
            headers=auth_headers,
            params={"von": f"{JAHR}-03-02", "bis": f"{JAHR}-03-06"},
        )
        assert kollisionen.status_code == 200, kollisionen.text
        assert [(k["user_id"], k["ist_vertreter"]) for k in kollisionen.json()] == [
            (str(OTHER_USER_ID), True)
        ]

        # 9. Audit: jede Annahme genau ein Eintrag, jede Ablehnung keinen
        assert _audit() == {
            "urlaubskonto_create": 2,
            "urlaubskonto_update": 2,
            "create_urlaub_bewegung": 1,
        }


class TestAltbestand:
    def test_umgekehrtes_fenster_editierbar(self, client):
        """A window stored reversed before the fix: other fields stay editable, the dates do not."""
        admin = _kopf(ADMIN_ID)
        konto_id = _anlage(client, admin).json()["konto"]["id"]
        _sql(
            "UPDATE urlaubskonten SET eintrittsdatum = %s, austrittsdatum = %s WHERE id = %s",
            (f"{JAHR}-05-01", f"{JAHR}-02-01", konto_id),
        )

        notiz = client.patch(f"{API}/{konto_id}", headers=admin, json={"notiz": "Altbestand"})
        assert (notiz.status_code, notiz.json()["konto"]["notiz"]) == (200, "Altbestand"), notiz.text

        datum = client.patch(
            f"{API}/{konto_id}", headers=admin, json={"eintrittsdatum": f"{JAHR}-06-01"}
        )
        assert (datum.status_code, datum.json()) == (400, {"detail": FENSTER_UMGEKEHRT})
        assert _audit() == {"urlaubskonto_create": 1, "urlaubskonto_update": 1}


class TestReferenzenAusserhalb:
    def test_lehnen_ab_ohne_spur(self, client, admin_token):
        _fremde_identitaeten()
        admin = _kopf(ADMIN_ID)

        for feld, meldung in (
            ("user_id", "Mitarbeiter nicht gefunden"),
            ("vertreter_id", "Vertreter nicht gefunden"),
        ):
            for kennung in (FREMDE_PERSON, uuid.uuid4(), NIL):
                antwort = _anlage(client, admin, **{feld: str(kennung)})
                assert (antwort.status_code, antwort.json()) == (404, {"detail": meldung}), (
                    feld,
                    kennung,
                )
        assert _konten() == []
        assert _audit() == {}

        # Kontrolle: eigenes Personal wird angenommen, der Vertreter erst nachtraeglich
        assert _anlage(client, admin).status_code == 201
        konto_id = client.get(API, headers=admin, params={"jahr": JAHR}).json()[0]["konto"]["id"]
        for kennung in (FREMDE_PERSON, uuid.uuid4(), NIL):
            antwort = client.patch(f"{API}/{konto_id}", headers=admin, json={"vertreter_id": str(kennung)})
            assert (antwort.status_code, antwort.json()) == (404, {"detail": "Vertreter nicht gefunden"})
        konto = client.get(API, headers=admin, params={"jahr": JAHR}).json()[0]["konto"]
        assert konto["vertreter_id"] is None
        assert _audit() == {"urlaubskonto_create": 1}

        gesetzt = client.patch(
            f"{API}/{konto_id}", headers=admin, json={"vertreter_id": str(OTHER_USER_ID)}
        )
        assert (gesetzt.status_code, gesetzt.json()["konto"]["vertreter_id"]) == (200, str(OTHER_USER_ID))

    def test_admin_eines_anderen_mandants(self, client):
        _fremde_identitaeten()
        admin = _kopf(ADMIN_ID)
        assert _anlage(client, admin).status_code == 201
        konto_id = client.get(API, headers=admin, params={"jahr": JAHR}).json()[0]["konto"]["id"]
        fremd = _kopf(FREMDER_ADMIN, OTHER_TENANT_ID)

        # Sein Mandant kennt unseren Mitarbeiter nicht: gleiche Antwort wie fuer eine unbekannte Kennung
        fremdanlage = _anlage(client, fremd)
        assert (fremdanlage.status_code, fremdanlage.json()) == (
            404,
            {"detail": "Mitarbeiter nicht gefunden"},
        )
        patch = client.patch(f"{API}/{konto_id}", headers=fremd, json={"notiz": "fremder Zugriff"})
        assert (patch.status_code, patch.json()) == (404, {"detail": "Urlaubskonto nicht gefunden"})

        # Kontrolle: im eigenen Mandant legt er ein Konto fuer seinen Mitarbeiter an
        eigenes = client.post(
            API,
            headers=fremd,
            json={"user_id": str(FREMDE_PERSON), "jahr": JAHR, "jahresanspruch_tage": 24},
        )
        assert eigenes.status_code == 201, eigenes.text
        assert [(z[0], z[1]) for z in _konten()] == [
            (str(TENANT_ID), str(USER_ID)),
            (str(OTHER_TENANT_ID), str(FREMDE_PERSON)),
        ]
        assert _konten()[0][5] is None


class TestRollen:
    def test_ohne_admin_recht_403(self, client, auth_headers):
        antwort = _anlage(client, auth_headers)
        assert antwort.status_code == 403
        patch = client.patch(f"{API}/{uuid.uuid4()}", headers=auth_headers, json={"notiz": "x"})
        assert patch.status_code == 403


class TestParalleleAnlage306:
    def test_gleichzeitige_anlage_liefert_201_und_409_ohne_500(self, client):
        import threading
        from concurrent.futures import ThreadPoolExecutor

        admin = _kopf(ADMIN_ID)
        barriere = threading.Barrier(2)

        def _absenden():
            barriere.wait(timeout=5)
            return _anlage(client, admin)

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_absenden)
            f2 = pool.submit(_absenden)
            antworten = [f1.result(timeout=15), f2.result(timeout=15)]

        status_codes = sorted(r.status_code for r in antworten)
        assert status_codes == [201, 409], [(r.status_code, r.text) for r in antworten]
        konflikt = next(r for r in antworten if r.status_code == 409)
        assert konflikt.json() == {"detail": f"Es existiert bereits ein Urlaubskonto für {JAHR}"}
        assert len(_konten()) == 1
        assert _audit() == {"urlaubskonto_create": 1}
