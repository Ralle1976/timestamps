"""Integration: Zeitmodell-CRUD, Zuweisungen ohne Ueberschneidung, Prognose.

Laueft gegen die echte Test-DB: Admin-CRUD, Konfig-Validierung (400),
DB-Trigger blockt Zeitraum-Ueberschneidungen (23P01 -> 400), Prognose-Endpunkt
loest das gueltige Modell am Stichtag auf (Mo-Fr-Woche = 40 h).
"""
from tests.integration.db_support import USER_ID

API = "/api/v1"

WOCHENMODELL = {
    "name": "40h Mo-Fr",
    "typ": "woche",
    "konfiguration": {
        "soll_wochenstunden": "40",
        "arbeitstage": ["mo", "di", "mi", "do", "fr"],
    },
}

BAD_KONFIG = {
    "name": "Ungueltig",
    "typ": "woche",
    "konfiguration": {"soll_wochenstunden": "80"},
}


def _head(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


def _anlegen(client, head, body=None):
    return client.post(f"{API}/zeitmodelle", headers=head, json=body or WOCHENMODELL)


def _zuweisungen_leeren():
    """Persistente Test-DB: Zuweisungen zuruecksetzen (Laeufe idempotent)."""
    from tests.integration.db_support import connect

    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("DELETE FROM mitarbeiter_zeitmodelle")
    finally:
        conn.close()


def test_crud_und_validierung(client, admin_token):
    """Anlegen -> Liste -> PUT -> ungueltige Konfig 400 -> DELETE -> weg."""
    head = _head(admin_token)

    angelegt = _anlegen(client, head)
    assert angelegt.status_code == 201, angelegt.text
    modell = angelegt.json()
    assert modell["typ"] == "woche"

    liste = client.get(f"{API}/zeitmodelle", headers=head)
    assert liste.status_code == 200, liste.text
    assert modell["id"] in {m["id"] for m in liste.json()}

    put = client.put(
        f"{API}/zeitmodelle/{modell['id']}",
        headers=head,
        json={"name": "40h Mo-Fr v2"},
    )
    assert put.status_code == 200, put.text
    assert put.json()["name"] == "40h Mo-Fr v2"

    bad = _anlegen(client, head, BAD_KONFIG)
    assert bad.status_code == 400, bad.text
    assert "soll_wochenstunden" in str(bad.json()["detail"])

    geloescht = client.delete(f"{API}/zeitmodelle/{modell['id']}", headers=head)
    assert geloescht.status_code == 204


def test_zuweisung_overlap_400(client, admin_token):
    """DB-Trigger blockt Ueberschneidung (23P01 -> 400); getrennt danach ok."""
    _zuweisungen_leeren()
    head = _head(admin_token)
    modell_id = _anlegen(client, head).json()["id"]

    basis = client.post(
        f"{API}/zeitmodelle/{modell_id}/zuweisungen",
        headers=head,
        json={"mitarbeiter_id": str(USER_ID),
              "gueltig_von": "2026-01-01", "gueltig_bis": "2026-06-30"},
    )
    assert basis.status_code == 201, basis.text

    overlap = client.post(
        f"{API}/zeitmodelle/{modell_id}/zuweisungen",
        headers=head,
        json={"mitarbeiter_id": str(USER_ID),
              "gueltig_von": "2026-06-01", "gueltig_bis": "2026-06-30"},
    )
    assert overlap.status_code == 400, overlap.text

    danach = client.post(
        f"{API}/zeitmodelle/{modell_id}/zuweisungen",
        headers=head,
        json={"mitarbeiter_id": str(USER_ID), "gueltig_von": "2026-07-01"},
    )
    assert danach.status_code == 201, danach.text


def test_soll_prognose(client, admin_token):
    """Prognose loest das gueltige Modell auf: Mo-Fr-Woche ohne Feiertage = 40 h."""
    _zuweisungen_leeren()
    head = _head(admin_token)
    modell_id = _anlegen(client, head).json()["id"]
    zuw = client.post(
        f"{API}/zeitmodelle/{modell_id}/zuweisungen",
        headers=head,
        json={"mitarbeiter_id": str(USER_ID), "gueltig_von": "2030-01-01"},
    )
    assert zuw.status_code == 201, zuw.text

    prog = client.get(
        f"{API}/zeitmodelle/prognose",
        headers=head,
        params={"mitarbeiter_id": str(USER_ID), "von": "2030-06-15",
                "bis": "2030-06-21"},
    )
    assert prog.status_code == 200, prog.text
    assert float(prog.json()["soll_stunden"]) == 40.0
