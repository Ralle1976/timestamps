"""TimeStamps MS 4 - Integrationstests fuer das Vier-Augen-Prinzip.

Kern-Cases: Antrag, Fremd-Freigabe durch eine zweite Person, die harte
DB-Schranke check_vier_augen_fremd (Selbstfreigabe ist auch per SQL
unmoeglich), Ausfuehrung des Sammel-Stornos, Ablehnung mit Grund und
der automatische Ablauf nach 14 Tagen.
"""
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from jose import jwt

from app.core.config import settings
from tests.integration.db_support import ADMIN_ID, TENANT_ID, USER_ID

# Zweiter Admin: die Tests brauchen eine Person, die nicht angefordert hat.
SECOND_ADMIN_ID = UUID("12345678-1234-1234-1234-123456789014")


@pytest.fixture
def admin_headers(admin_token: str):
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture
async def second_admin_headers(owner_db_connection):
    """Echte Admin-Zeile + passender Token fuer die Freigabe-Person."""
    await owner_db_connection.execute(
        """
        INSERT INTO mitarbeiter (id, tenant_id, auth_user_id, email, name, rolle, is_active)
        VALUES ($1, $2, $1, 'test.zweitadmin@zeitralle.local', 'Zweite Person', 'admin', true)
        ON CONFLICT (id) DO UPDATE SET rolle = 'admin', is_active = true
        """,
        SECOND_ADMIN_ID, TENANT_ID,
    )
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(SECOND_ADMIN_ID),
            "tenant_id": str(TENANT_ID),
            "email": "test.zweitadmin@zeitralle.local",
            "role": "authenticated",
            "aud": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "iat": int(now.timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    return {"Authorization": f"Bearer {token}"}


def _anfordern(client, headers, aktion="sammel_storno", **extra):
    return client.post(
        "/api/v1/vier-augen/anfordern",
        json={
            "aktion": aktion,
            "ziel_referenz": {"hinweis": "Test"},
            "payload": {"zeiteintrag_ids": [], "storno_grund": "Test"},
            "grund": "Sammel-Storno wegen Fehlbuchung",
            **extra,
        },
        headers=headers,
    )

def test_anfordern_und_auflisten(client, admin_headers):
    neu = _anfordern(client, admin_headers)
    assert neu.status_code == 201, neu.text
    body = neu.json()
    assert body["status"] == "offen"
    assert body["antragsteller_name"] == "Testperson"
    ablauf = datetime.fromisoformat(body["ablauf_am"].replace("Z", "+00:00"))
    assert ablauf - datetime.now(timezone.utc) > timedelta(days=13)

    offen = client.get("/api/v1/vier-augen?nur_offen=true", headers=admin_headers)
    assert offen.status_code == 200
    assert any(f["id"] == body["id"] for f in offen.json()["anforderungen"])


def test_selbstfreigabe_ist_verboten(client, admin_headers):
    freigabe = _anfordern(client, admin_headers).json()
    selbst = client.post(
        f"/api/v1/vier-augen/{freigabe['id']}/entscheiden",
        json={"entscheidung": "freigegeben"},
        headers=admin_headers,
    )
    assert selbst.status_code == 403
    assert "Selbstfreigabe" in selbst.json()["detail"]


async def test_db_check_selbstfreigabe(owner_db_connection, client, admin_headers):
    """Die harte Schranke liegt in der DB: UPDATE mit identischer Person faehlt."""
    freigabe = _anfordern(client, admin_headers).json()
    with pytest.raises(Exception) as fehler:
        await owner_db_connection.execute(
            "UPDATE vier_augen_freigaben "
            "SET freigegeben_von = angefordert_von, status = 'freigegeben', "
            "entschieden_am = NOW() WHERE id = $1",
            UUID(freigabe["id"]),
        )
    assert "check_vier_augen_fremd" in str(fehler.value) or "check_vier_augen_status_freigabe" in str(
        fehler.value
    )


async def test_workflow_sammel_storno(
    owner_db_connection, client, admin_headers, second_admin_headers
):
    """Antrag -> Freigabe durch zweite Person -> Storno landet als GoBD-Flag."""
    eintrag_id = uuid4()
    alt = datetime.now(timezone.utc) - timedelta(days=3)
    await owner_db_connection.execute(
        "ALTER TABLE zeiteintrag DISABLE TRIGGER enforce_server_timestamp_and_round"
    )
    try:
        await owner_db_connection.execute(
            """
            INSERT INTO zeiteintrag (
                id, tenant_id, user_id, typ, timestamp,
                arbeitsbeginn, arbeitsende, created_at, updated_at
            ) VALUES ($1, $2, $3, 'kommen', $4, $4, $5, $4, $4)
            """,
            eintrag_id, TENANT_ID, USER_ID, alt, alt + timedelta(hours=8),
        )
    finally:
        await owner_db_connection.execute(
            "ALTER TABLE zeiteintrag ENABLE TRIGGER enforce_server_timestamp_and_round"
        )

    freigabe = _anfordern(
        client,
        admin_headers,
        payload={"zeiteintrag_ids": [str(eintrag_id)], "storno_grund": "Doppelt gebucht"},
    ).json()

    # Vor der Freigabe ist das Ausfuehren abgelehnt.
    zu_frueh = client.post(
        f"/api/v1/vier-augen/{freigabe['id']}/ausfuehren", headers=admin_headers
    )
    assert zu_frueh.status_code == 409

    entscheiden = client.post(
        f"/api/v1/vier-augen/{freigabe['id']}/entscheiden",
        json={"entscheidung": "freigegeben"},
        headers=second_admin_headers,
    )
    assert entscheiden.status_code == 200, entscheiden.text
    assert entscheiden.json()["freigeber_name"] == "Zweite Person"

    ausgefuehrt = client.post(
        f"/api/v1/vier-augen/{freigabe['id']}/ausfuehren", headers=admin_headers
    )
    assert ausgefuehrt.status_code == 200, ausgefuehrt.text
    assert ausgefuehrt.json()["ergebnis"]["gestornot"] == 1

    zeile = await owner_db_connection.fetchrow(
        "SELECT is_storniert, storno_grund, storniert_von FROM zeiteintrag WHERE id = $1",
        eintrag_id,
    )
    assert zeile["is_storniert"] is True
    assert zeile["storno_grund"] == "Doppelt gebucht"
    assert zeile["storniert_von"] == ADMIN_ID  # Ausfuehrer, nicht Eintrag-Eigentuemer

def test_ablehnung_braucht_grund(client, admin_headers, second_admin_headers):
    freigabe = _anfordern(client, admin_headers).json()

    ohne = client.post(
        f"/api/v1/vier-augen/{freigabe['id']}/entscheiden",
        json={"entscheidung": "abgelehnt"},
        headers=second_admin_headers,
    )
    assert ohne.status_code == 422

    mit = client.post(
        f"/api/v1/vier-augen/{freigabe['id']}/entscheiden",
        json={"entscheidung": "abgelehnt", "ablehnungsgrund": "Grund fehlt im Antrag"},
        headers=second_admin_headers,
    )
    assert mit.status_code == 200, mit.text
    body = mit.json()
    assert body["status"] == "abgelehnt"
    assert body["ablehnungsgrund"] == "Grund fehlt im Antrag"

    # Abgelehnte Antraege sind endgueltig - auch das Ausfuehren lehnt ab.
    ausfuehren = client.post(
        f"/api/v1/vier-augen/{freigabe['id']}/ausfuehren", headers=admin_headers
    )
    assert ausfuehren.status_code == 409


async def test_abgelaufene_anforderung(owner_db_connection, client, admin_headers, second_admin_headers):
    """ablauf_am in der Vergangenheit: entscheiden -> 409, Liste zeigt 'abgelaufen'."""
    freigabe = _anfordern(client, admin_headers).json()
    await owner_db_connection.execute(
        "UPDATE vier_augen_freigaben SET ablauf_am = NOW() - INTERVAL '1 hour' WHERE id = $1",
        UUID(freigabe["id"]),
    )

    entscheiden = client.post(
        f"/api/v1/vier-augen/{freigabe['id']}/entscheiden",
        json={"entscheidung": "freigegeben"},
        headers=second_admin_headers,
    )
    assert entscheiden.status_code == 409
    assert "abgelaufen" in entscheiden.json()["detail"].lower()

    liste = client.get("/api/v1/vier-augen?nur_offen=true", headers=admin_headers)
    ids_offen = {f["id"] for f in liste.json()["anforderungen"]}
    assert freigabe["id"] not in ids_offen


def test_rueckwirkender_satz_durch_vier_augen(
    client, admin_headers, second_admin_headers
):
    """Die 409-Blockade loest sich auf: Freigabe -> satz_aenderung mit force."""
    qualifikation = client.post(
        "/api/v1/saetze/qualifikationen",
        json={"name": "Zimmerer", "beschreibung": None},
        headers=admin_headers,
    )
    assert qualifikation.status_code == 201, qualifikation.text
    gestern = (datetime.now(timezone.utc).date() - timedelta(days=2)).isoformat()

    antrag = client.post(
        "/api/v1/vier-augen/anfordern",
        json={
            "aktion": "satz_aenderung",
            "ziel_referenz": {
                "satz_typ": "qualifikation_satz",
                "qualifikation_id": qualifikation.json()["id"],
            },
            "payload": {
                "satz_typ": "qualifikation_satz",
                "felder": {
                    "qualifikation_id": qualifikation.json()["id"],
                    "lohnsatz_eur": "18.00",
                    "kostensatz_eur": "14.00",
                    "gueltig_von": gestern,
                    "gueltig_bis": None,
                    "grund": "Korrektur vergangene Tarifstufe",
                },
            },
            "grund": "Rueckwirkende Tarifkorrektur",
        },
        headers=admin_headers,
    )
    assert antrag.status_code == 201, antrag.text

    freigabe = client.post(
        f"/api/v1/vier-augen/{antrag.json()['id']}/entscheiden",
        json={"entscheidung": "freigegeben"},
        headers=second_admin_headers,
    )
    assert freigabe.status_code == 200, freigabe.text

    ausgefuehrt = client.post(
        f"/api/v1/vier-augen/{antrag.json()['id']}/ausfuehren", headers=admin_headers
    )
    assert ausgefuehrt.status_code == 200, ausgefuehrt.text
    ergebnis = ausgefuehrt.json()["ergebnis"]
    assert ergebnis["satz_typ"] == "qualifikation_satz"
    assert ergebnis["satz_id"]

    versionen = client.get(
        f"/api/v1/saetze/qualifikation-saetze/{qualifikation.json()['id']}",
        headers=admin_headers,
    )
    assert versionen.status_code == 200
    assert [v["gueltig_von"] for v in versionen.json()["versionen"]] == [gestern]


def test_export_wiedereroeffnung_als_gutschein(client, admin_headers, second_admin_headers):
    """Wiedereroeffnung wird nicht ausgefuehrt, sondern beim Export verbraucht."""
    von = datetime.now(timezone.utc) - timedelta(days=60)
    bis = datetime.now(timezone.utc) - timedelta(days=30)
    antrag = client.post(
        "/api/v1/vier-augen/anfordern",
        json={
            "aktion": "export_wiedereroeffnung",
            "ziel_referenz": {
                "export_typ": "SV_PRUEFUNG",
                "zeitraum_von": von.isoformat(),
                "zeitraum_bis": bis.isoformat(),
            },
            "grund": "Export nach seinerzeitiger Freigabe wiederholen",
        },
        headers=admin_headers,
    )
    assert antrag.status_code == 201, antrag.text

    freigabe = client.post(
        f"/api/v1/vier-augen/{antrag.json()['id']}/entscheiden",
        json={"entscheidung": "freigegeben"},
        headers=second_admin_headers,
    )
    assert freigabe.status_code == 200

    ausgefuehrt = client.post(
        f"/api/v1/vier-augen/{antrag.json()['id']}/ausfuehren", headers=admin_headers
    )
    assert ausgefuehrt.status_code == 200, ausgefuehrt.text
    assert "Export-Create" in ausgefuehrt.json()["ergebnis"]["hinweis"]
