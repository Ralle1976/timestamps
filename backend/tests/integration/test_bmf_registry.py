"""Integration Wave 10B: die BMF-Registry gegen echtes PostgreSQL.

Import, Bestaetigung und Entwertung nach einem Neu-Import laufen ueber die
HTTP-Routen, geprueft wird in der Datenbank (Audit-Log, Mandanten-Isolation,
CHECK-Constraints) und am Rand: Ohne Registry-Tabellen bleibt die Auswertung
lesbar, und die Schreibwege melden 503 statt 500."""
import csv
import importlib.util
from pathlib import Path
from unittest.mock import AsyncMock

import psycopg2
import pytest

from app.core.config import settings
from app.services import bmf_sync
from tests.integration.db_support import ADMIN_ID, OTHER_TENANT_ID, TENANT_ID, connect

BASE = "/api/v1"
KENNUNG = "bmf-it-2027"
STANDARD = "bmf-standard-2026"
PAUSCHALE = {"code": "AT", "land": "Österreich", "vma_24h_eur": "52.00", "vma_8h_eur": "34.00", "uebernachtung_eur": "120.00"}
EINFUEGEN = """
    INSERT INTO bmf_pauschalen_version
        (tenant_id, kennung, gueltig_ab, stand_datum, quelle_typ, quelle_hinweis, pauschalen, pruefsumme)
    VALUES (%s, %s, '2027-01-01', '2026-12-04', 'upload', 'BMF-Schreiben vom 04.12.2026', %s::jsonb, %s)
"""


def _dokument(**aenderungen):
    dokument = {
        "kennung": KENNUNG,
        "gueltig_ab": "2027-01-01",
        "stand_datum": "2026-12-04",
        "quelle_hinweis": "BMF-Schreiben vom 04.12.2026",
        "pauschalen": [PAUSCHALE],
    }
    dokument.update(aenderungen)
    return dokument


def _sql(anweisung, params=(), *, schreiben=False):
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(anweisung, params)
            if schreiben:
                conn.commit()
            return cur.fetchall() if cur.description else None
    finally:
        conn.close()


def _aktualitaet(client, headers, von, bis):
    return client.get(
        f"{BASE}/vma/aktualitaet", params={"von_datum": von, "bis_datum": bis}, headers=headers
    )


def _stand(client, headers, bezugsdatum="2027-06-01"):
    return client.get(
        f"{BASE}/aussendienst/vma-pauschalen", params={"bezugsdatum": bezugsdatum}, headers=headers
    ).json()


def _sync(client, dokument, headers):
    return client.post(f"{BASE}/vma/sync", json={"quelle": "dokument", "dokument": dokument}, headers=headers)


def _fussnote(export):
    # die letzte Zeile, als CSV gelesen: Anfuehrungszeichen im Text werden verdoppelt
    zeilen = list(csv.reader(export.content.decode("utf-8-sig").splitlines(), delimiter=";"))
    assert len(zeilen[-1]) == 12
    return zeilen[-1][0]


def _audit():
    return _sql(
        "SELECT aktion, user_id, alt_wert FROM audit_log WHERE tenant_id = %s ORDER BY timestamp, id",
        (str(TENANT_ID),),
    )


def test_standard_ohne_import(client, auth_headers):
    antwort = _aktualitaet(client, auth_headers, "2026-01-01", "2026-12-31")

    assert antwort.status_code == 200
    daten = antwort.json()
    assert daten["status"] == "standard" and daten["fallback"] is False
    assert daten["kennung"] == STANDARD and daten["geladen"] is False
    assert daten["warnung"].startswith("Hinweis: Aktualität der BMF-Auslandspauschalen prüfen")
    assert [abschnitt["bezugsdatum"] for abschnitt in daten["abschnitte"]] == ["2026-01-01"]
    assert _audit() == []


def test_import_bestaetigen_und_entwerten(client, auth_headers, auth_headers_admin):
    verboten = _sync(client, _dokument(), auth_headers)
    assert verboten.status_code == 403

    importiert = _sync(client, _dokument(), auth_headers_admin)
    assert importiert.status_code == 200
    assert importiert.json()["kennung"] == KENNUNG
    assert importiert.json()["ersetzt"] is False
    assert importiert.json()["anzahl"] == 2  # die Inland-Zeile wird vorangestellt

    stand = _stand(client, auth_headers)
    assert stand["version"]["kennung"] == KENNUNG and stand["version"]["ist_standard"] is False
    assert [satz["code"] for satz in stand["pauschalen"]] == ["DE", "AT"]
    assert stand["pauschalen"][1]["vma_24h_eur"] == "52.00"
    assert [v["kennung"] for v in stand["versionen"]] == [STANDARD, KENNUNG]
    assert stand["bestaetigungen"] == []
    assert stand["bmf_aktualitaet"]["status"] == "standard"
    assert stand["bmf_aktualitaet"]["geladen"] is True

    bestaetigt = client.post(
        f"{BASE}/vma/aktualitaet/bestaetigen",
        json={"jahr": 2027, "kennung": KENNUNG},
        headers=auth_headers_admin,
    )
    assert bestaetigt.status_code == 200
    assert bestaetigt.json()["status"] == "bestaetigt" and bestaetigt.json()["warnung"] == ""
    assert _aktualitaet(client, auth_headers, "2027-01-01", "2027-12-31").json()["status"] == "bestaetigt"
    assert _stand(client, auth_headers)["bestaetigungen"][0]["gueltig"] is True

    # neuer Stand unter gleicher Kennung: andere Pruefsumme entwertet die Bestaetigung
    geaendert = {**PAUSCHALE, "vma_24h_eur": "53.00"}
    neu = _sync(client, _dokument(stand_datum="2027-02-01", pauschalen=[geaendert]), auth_headers_admin)
    assert neu.status_code == 200 and neu.json()["ersetzt"] is True

    stand = _stand(client, auth_headers)
    assert stand["bestaetigungen"][0]["gueltig"] is False
    assert stand["bmf_aktualitaet"]["status"] == "standard"
    assert stand["pauschalen"][1]["vma_24h_eur"] == "53.00"
    assert stand["version"]["stand_datum"] == "2027-02-01"

    audit = _audit()
    assert [eintrag[0] for eintrag in audit] == [
        "bmf_pauschalen_import",
        "bmf_aktualitaet_bestaetigt",
        "bmf_pauschalen_import",
    ]
    assert {str(eintrag[1]) for eintrag in audit} == {str(ADMIN_ID)}
    assert audit[0][2] is None
    assert audit[2][2]["stand_datum"] == "2026-12-04" and len(audit[2][2]["pruefsumme"]) == 64


def test_leistungsnachweis_mit_bmf_zustand(client, auth_headers_admin):
    assert _sync(client, _dokument(), auth_headers_admin).status_code == 200

    json_antwort = client.get(
        f"{BASE}/analytics/leistungsnachweis",
        params={"von_datum": "2027-06-01", "bis_datum": "2027-06-30"},
        headers=auth_headers_admin,
    )
    assert json_antwort.status_code == 200
    aktualitaet = json_antwort.json()["bmf_aktualitaet"]
    assert aktualitaet["status"] == "standard" and aktualitaet["kennung"] == KENNUNG
    assert aktualitaet["bezugsdatum"] == "2027-06-30"

    csv_antwort = client.get(
        f"{BASE}/analytics/leistungsnachweis",
        params={"von_datum": "2027-06-01", "bis_datum": "2027-06-30", "format": "csv"},
        headers=auth_headers_admin,
    )
    assert csv_antwort.status_code == 200
    fussnote = _fussnote(csv_antwort)
    assert fussnote.startswith('BMF-Pauschalen 2027: geladener Stand "BMF-Schreiben')
    assert "ohne Gewähr" in fussnote


def test_registry_ist_mandantenbezogen(client, auth_headers, auth_headers_admin):
    assert _sync(client, _dokument(), auth_headers_admin).status_code == 200
    _sql(
        EINFUEGEN,
        (str(OTHER_TENANT_ID), "bmf-fremd-2027", '[{"code": "DE"}]', "0" * 64),
        schreiben=True,
    )

    stand = _stand(client, auth_headers)

    assert [v["kennung"] for v in stand["versionen"]] == [STANDARD, KENNUNG]
    assert _sql("SELECT tenant_id, kennung FROM bmf_pauschalen_version ORDER BY kennung") == [
        (str(OTHER_TENANT_ID), "bmf-fremd-2027"),
        (str(TENANT_ID), KENNUNG),
    ]


def test_bestaetigung_nur_wirksamer_stand(client, auth_headers_admin):
    assert _sync(client, _dokument(), auth_headers_admin).status_code == 200

    frueher = client.post(
        f"{BASE}/vma/aktualitaet/bestaetigen", json={"jahr": 2026, "kennung": KENNUNG}, headers=auth_headers_admin
    )
    unbekannt = client.post(
        f"{BASE}/vma/aktualitaet/bestaetigen", json={"jahr": 2027, "kennung": "bmf-unbekannt"}, headers=auth_headers_admin
    )

    assert frueher.status_code == 409 and "gilt im Jahr 2026 nicht" in frueher.json()["detail"]
    assert unbekannt.status_code == 404
    assert _sql("SELECT count(*) FROM bmf_aktualitaet_bestaetigung")[0][0] == 0
    # nur der Import des Tests selbst ist protokolliert, die abgelehnten Bestaetigungen nicht
    assert [eintrag[0] for eintrag in _audit()] == ["bmf_pauschalen_import"]


def test_abruf_aus_der_quelle(client, auth_headers_admin, monkeypatch):
    monkeypatch.setattr(settings, "BMF_PAUSCHALEN_QUELLE_URL", None)
    ohne = client.post(f"{BASE}/vma/sync", json={"quelle": "url"}, headers=auth_headers_admin)
    assert ohne.status_code == 409 and "BMF_PAUSCHALEN_QUELLE_URL" in ohne.json()["detail"]

    monkeypatch.setattr(settings, "BMF_PAUSCHALEN_QUELLE_URL", "https://quelle.example.com/bmf.json")
    monkeypatch.setattr(bmf_sync, "lade_quelle", AsyncMock(return_value=_dokument()))
    abgerufen = client.post(f"{BASE}/vma/sync", json={"quelle": "url"}, headers=auth_headers_admin)

    assert abgerufen.status_code == 200
    version = _stand(client, auth_headers_admin)["version"]
    # die Abruf-URL ist Server-Konfiguration und kann Zugangsdaten enthalten: sie wird nicht gespeichert
    assert (version["kennung"], version["quelle_typ"], version["quelle_url"]) == (KENNUNG, "url", None)


def test_unzulaessiger_import_aendert_nichts(client, auth_headers_admin):
    unzulaessig = {**PAUSCHALE, "vma_24h_eur": "-5.00"}

    antwort = _sync(client, _dokument(pauschalen=[unzulaessig]), auth_headers_admin)

    assert antwort.status_code == 422
    assert "pauschalen.0.vma_24h_eur" in antwort.json()["detail"]
    assert _sql("SELECT count(*) FROM bmf_pauschalen_version")[0][0] == 0
    assert _audit() == []


def test_fallback_ohne_registry_tabellen(client, auth_headers, auth_headers_admin):
    migration = importlib.util.spec_from_file_location(
        "wave10b_bmf_migration_it",
        Path(__file__).resolve().parents[2] / "migrations" / "versions" / "d9e0f1a2b3c4_wave10b_bmf_pauschalen_registry.py",
    )
    modul = importlib.util.module_from_spec(migration)
    migration.loader.exec_module(modul)
    _sql("DROP TABLE bmf_aktualitaet_bestaetigung, bmf_pauschalen_version", schreiben=True)
    try:
        lesend = _aktualitaet(client, auth_headers, "2027-01-01", "2027-12-31")
        assert lesend.status_code == 200
        assert lesend.json()["status"] == "standard" and lesend.json()["fallback"] is True
        assert "gerade nicht lesbar" in lesend.json()["warnung"]
        assert _stand(client, auth_headers)["bmf_aktualitaet"]["fallback"] is True

        export = client.get(
            f"{BASE}/analytics/leistungsnachweis",
            params={"von_datum": "2027-06-01", "bis_datum": "2027-06-30", "format": "csv"},
            headers=auth_headers_admin,
        )
        assert export.status_code == 200
        assert _fussnote(export).startswith("BMF-Pauschalen: Registry nicht lesbar")

        bestaetigen = client.post(
            f"{BASE}/vma/aktualitaet/bestaetigen",
            json={"jahr": 2027, "kennung": STANDARD},
            headers=auth_headers_admin,
        )
        assert bestaetigen.status_code == 503
        assert _sync(client, _dokument(), auth_headers_admin).status_code == 503
    finally:
        for statement in modul._UPGRADE_STATEMENTS:
            _sql(statement, schreiben=True)


@pytest.mark.parametrize(
    "kennung, pruefsumme",
    [("bmf-it-ungueltig", "kein-sha"), ("Ungültig", "a" * 64)],
)
def test_check_constraints_am_api_vorbei(kennung, pruefsumme):
    with pytest.raises(psycopg2.errors.CheckViolation):
        _sql(EINFUEGEN, (str(TENANT_ID), kennung, '[{"code": "DE"}]', pruefsumme), schreiben=True)
    assert _sql("SELECT count(*) FROM bmf_pauschalen_version")[0][0] == 0
