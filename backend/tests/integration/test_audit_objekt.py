"""GoBD-Objekt-Historie (MS3): „Wer hat das geändert?" mit Alt-/Neuwert."""
from datetime import date
import uuid

import pytest

from scripts.testdb.roles import APP_ROLE
from tests.integration.ms3_support import insert_entry, lokal

pytestmark = pytest.mark.integration

TAG = date(2026, 1, 5)


def test_objekt_historie_zeigt_alt_und_neu(client, auth_headers, auth_headers_admin):
    entry_id = insert_entry(timestamp=lokal(TAG, 8))

    patch = client.patch(
        f"/api/v1/zeiterfassung/entries/{entry_id}",
        headers=auth_headers,
        params={"notiz": "Nachgetragen: Material geholt"},
    )
    assert patch.status_code == 200, patch.text

    response = client.get(
        f"/api/v1/audit/objekt/zeiteintrag/{entry_id}", headers=auth_headers_admin
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["entitaet_typ"] == "zeiteintrag"
    assert data["gesamt"] >= 1
    # The DB trigger writes a second row for the same change; which of the two
    # sorts first depends on the clock, so the entry is picked by its action.
    eintrag = next(i for i in data["items"] if i["aktion"] == "edit_zeiteintrag")
    assert eintrag["alt_wert"]["notiz"] is None
    assert eintrag["neuer_wert"]["notiz"] == "Nachgetragen: Material geholt"
    assert eintrag["current_hash"]  # Hash-Chain-Verweis vorhanden


def test_objekt_historie_ist_admin_only(client, auth_headers):
    response = client.get(
        f"/api/v1/audit/objekt/zeiteintrag/{uuid.uuid4()}", headers=auth_headers
    )
    assert response.status_code == 403


def test_ungueltiger_entitaetstyp_ist_422(client, auth_headers_admin):
    response = client.get(
        f"/api/v1/audit/objekt/BAD%20TYPE/{uuid.uuid4()}", headers=auth_headers_admin
    )
    assert response.status_code == 422


def test_unbekanntes_objekt_liefert_leere_liste(client, auth_headers_admin):
    response = client.get(
        f"/api/v1/audit/objekt/zeiteintrag/{uuid.uuid4()}", headers=auth_headers_admin
    )
    assert response.status_code == 200
    assert response.json()["gesamt"] == 0


def test_korrektur_historie_nach_freigabe(
    client, auth_headers, auth_headers_admin
):
    """Kette: Antrag -> Freigabe -> Original storniert (Nachweis am Objekt)."""
    entry_id = insert_entry(typ="kommen", timestamp=lokal(TAG, 8))
    antrag = client.post(
        "/api/v1/korrekturen",
        headers=auth_headers,
        json={
            "zeiteintrag_id": str(entry_id),
            "feld": "timestamp",
            "neuer_wert": lokal(TAG, 8, 4).isoformat(),
            "grund": "Stempel zu spaet gedrueckt",
        },
    ).json()
    freigabe = client.post(
        f"/api/v1/korrekturen/{antrag['id']}/freigeben",
        headers=auth_headers_admin,
        json={},
    )
    assert freigabe.status_code == 200, freigabe.text

    historie = client.get(
        f"/api/v1/audit/objekt/zeiteintrag/{entry_id}", headers=auth_headers_admin
    ).json()
    aktionen = [eintrag["aktion"] for eintrag in historie["items"]]
    assert "storno" in aktionen

    storno = next(eintrag for eintrag in historie["items"] if eintrag["aktion"] == "storno")
    assert storno["neuer_wert"]["korrektur_antrag_id"] == antrag["id"]
    assert storno["alt_wert"]["timestamp"]

    # Der neue Eintrag ist ebenfalls auffindbar.
    neuer_id = freigabe.json()["korrigierter_eintrag_id"]
    neue_historie = client.get(
        f"/api/v1/audit/objekt/zeiteintrag/{neuer_id}", headers=auth_headers_admin
    ).json()
    assert any(eintrag["aktion"] == "korrektur_neueintrag" for eintrag in neue_historie["items"])


def test_app_rolle_darf_audit_nicht_aendern(client, auth_headers_admin):
    """Der Schutz des Audit-Logs haengt an den Rechten der App-Rolle."""
    from tests.integration.db_support import connect

    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT has_table_privilege(%s, 'audit_log', 'UPDATE'), "
                "       has_table_privilege(%s, 'audit_log', 'DELETE'), "
                "       has_table_privilege(%s, 'audit_log', 'INSERT')",
                (APP_ROLE, APP_ROLE, APP_ROLE),
            )
            update_erlaubt, delete_erlaubt, insert_erlaubt = cur.fetchone()
    finally:
        conn.close()

    assert update_erlaubt is False
    assert delete_erlaubt is False
    assert insert_erlaubt is True
