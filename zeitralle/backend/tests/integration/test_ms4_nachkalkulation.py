"""TimeStamps MS 4 - Integrationstests fuer die Soll-Ist-Nachkalkulation.

Kernversprechen: die Saetze werden HISTORISCH zum Buchungstag aufgeloest
(Satzwechsel zwischen zwei Buchungstagen), Zuschlaege greifen nur in ihre
Fenster (Nacht 22-06, Feiertag), fehlende Saetze warnen statt zu raten.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from tests.integration.db_support import OTHER_USER_ID, TENANT_ID, USER_ID

ADMIN = datetime.now(timezone.utc)
TAG1 = (ADMIN - timedelta(days=10)).date()
TAG2 = (ADMIN - timedelta(days=9)).date()
AUFTRAG_ID = uuid4()
SATZ1_ID = uuid4()
SATZ2_ID = uuid4()
VERRECHNUNG_ID = uuid4()
NACHT_ID = uuid4()
FEIERTAG_ID = uuid4()


@pytest.fixture
def admin_headers(admin_token: str):
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture
async def kalkulation_data(owner_db_connection):
    """Auftrag, historische Saetze, Feiertag - alles als echte DB-Zeilen.

    Satz 1 gilt nur an TAG1 (Lohn 20/15), Satz 2 ab TAG2 (Lohn 22, Kosten 15):
    identische Buchungen an beiden Tagen MUSSSEN unterschiedliche Ergebnisse
    liefern, sonst rechnet die Nachkalkulation mit den falschen Saetzen.
    """
    await owner_db_connection.execute(
        "INSERT INTO auftraege (id, tenant_id, name) VALUES ($1, $2, 'Baustelle Sonne') "
        "ON CONFLICT (id) DO NOTHING",
        AUFTRAG_ID, TENANT_ID,
    )
    await owner_db_connection.execute(
        "INSERT INTO mitarbeiter_stundensaetze "
        "(id, tenant_id, mitarbeiter_id, lohnsatz_eur, kostensatz_eur, "
        " gueltig_von, gueltig_bis, grund) "
        "VALUES ($1, $2, $3, 20.00, 15.00, $4, $4, 'Altstufe') ON CONFLICT (id) DO NOTHING",
        SATZ1_ID, TENANT_ID, USER_ID, TAG1,
    )
    await owner_db_connection.execute(
        "INSERT INTO mitarbeiter_stundensaetze "
        "(id, tenant_id, mitarbeiter_id, lohnsatz_eur, kostensatz_eur, "
        " gueltig_von, gueltig_bis, grund) "
        "VALUES ($1, $2, $3, 22.00, 15.00, $4, NULL, 'Neue Stufe') ON CONFLICT (id) DO NOTHING",
        SATZ2_ID, TENANT_ID, USER_ID, TAG2,
    )
    await owner_db_connection.execute(
        "INSERT INTO verrechnungssaetze "
        "(id, tenant_id, auftrag_id, leistung, satz_eur, gueltig_von, gueltig_bis, grund) "
        "VALUES ($1, $2, $3, 'Baustelle Sonne', 50.00, $4, NULL, 'VO/2026') "
        "ON CONFLICT (id) DO NOTHING",
        VERRECHNUNG_ID, TENANT_ID, AUFTRAG_ID, TAG1,
    )
    await owner_db_connection.execute(
        "INSERT INTO zuschlagssaetze "
        "(id, tenant_id, typ, prozent, fix_eur, gueltig_von, gueltig_bis, grund) "
        "VALUES ($1, $2, 'nacht', 25.00, NULL, $3, NULL, 'Tarifvertrag Nacht') "
        "ON CONFLICT (id) DO NOTHING",
        NACHT_ID, TENANT_ID, TAG1,
    )
    await owner_db_connection.execute(
        "INSERT INTO zuschlagssaetze "
        "(id, tenant_id, typ, prozent, fix_eur, gueltig_von, gueltig_bis, grund) "
        "VALUES ($1, $2, 'feiertag', NULL, 2.50, $3, NULL, 'Feiertagspauschale') "
        "ON CONFLICT (id) DO NOTHING",
        FEIERTAG_ID, TENANT_ID, TAG1,
    )
    await owner_db_connection.execute(
        "INSERT INTO feiertag (id, tenant_id, datum, bezeichnung) "
        "VALUES ($1, $2, $3, 'Testfeiertag') ON CONFLICT (id) DO NOTHING",
        uuid4(), TENANT_ID, TAG2,
    )
    return None


async def _eintrag(owner_db_connection, user_id, tag, beginn_utc, ende_utc):
    """Zeiteintrag fuer einen abgeschlossenen Arbeitstag (historischer Timestamp).

    Der Server-Timestamp-Trigger erzwingt nahe Jetzt-Werte und wird darum
    fuer den Test voruebergehend abgeschaltet (wie im Archiv-Test).
    """
    eintrag_id = uuid4()
    await owner_db_connection.execute(
        "ALTER TABLE zeiteintrag DISABLE TRIGGER enforce_server_timestamp_and_round"
    )
    try:
        await owner_db_connection.execute(
            """
            INSERT INTO zeiteintrag (
                id, tenant_id, user_id, auftrag_id, typ, timestamp,
                arbeitsbeginn, arbeitsende, created_at, updated_at
            ) VALUES ($1, $2, $3, $4, 'kommen', $5, $5, $6, $5, $5)
            """,
            eintrag_id, TENANT_ID, user_id, AUFTRAG_ID,
            beginn_utc, ende_utc,
        )
    finally:
        await owner_db_connection.execute(
            "ALTER TABLE zeiteintrag ENABLE TRIGGER enforce_server_timestamp_and_round"
        )
    return eintrag_id


async def test_soll_ist_historisch_aufgeloest(
    owner_db_connection, client, admin_headers, kalkulation_data
):
    """8h am TAG1 mit Alt-Satz, 10h Nachtschicht am TAG2 (Feiertag) mit Neu-Satz."""
    await _eintrag(
        owner_db_connection, USER_ID, TAG1,
        datetime(TAG1.year, TAG1.month, TAG1.day, 8, 0, tzinfo=timezone.utc),
        datetime(TAG1.year, TAG1.month, TAG1.day, 16, 0, tzinfo=timezone.utc),
    )
    await _eintrag(
        owner_db_connection, USER_ID, TAG2,
        datetime(TAG2.year, TAG2.month, TAG2.day, 20, 0, tzinfo=timezone.utc),
        datetime(TAG2.year, TAG2.month, TAG2.day, 20, 0, tzinfo=timezone.utc)
        + timedelta(hours=10),
    )

    antwort = client.post(
        "/api/v1/nachkalkulation/berechnen",
        json={
            "zeitraum_von": TAG1.isoformat(),
            "zeitraum_bis": TAG2.isoformat(),
            "auftrag_id": str(AUFTRAG_ID),
        },
        headers=admin_headers,
    )
    assert antwort.status_code == 200, antwort.text
    body = antwort.json()
    assert body["warnungen"] == [], body["warnungen"]
    assert len(body["gruppen"]) == 1
    gruppe = body["gruppen"][0]
    assert gruppe["auftrag_name"] == "Baustelle Sonne"

    zeilen = {z["tag"]: z for z in gruppe["zeilen"]}
    assert set(zeilen) == {TAG1.isoformat(), TAG2.isoformat()}

    alt = zeilen[TAG1.isoformat()]
    assert alt["satz_basis"] == "mitarbeiter"
    assert alt["lohnsatz_eur"] == "20.00"
    assert alt["stunden"] == 8.0
    assert alt["lohn_eur"] == "160.00"
    assert alt["kosten_eur"] == "120.00"
    assert alt["verrechnung_eur"] == "400.00"
    assert alt["deckungsbeitrag_eur"] == "280.00"
    assert alt["zuschlaege"] == []

    neu = zeilen[TAG2.isoformat()]
    assert neu["lohnsatz_eur"] == "22.00"  # historisch TAG2, nicht der Alt-Satz
    nacht = [z for z in neu["zuschlaege"] if z["typ"] == "nacht"]
    feiertag = [z for z in neu["zuschlaege"] if z["typ"] == "feiertag"]
    assert nacht and nacht[0]["stunden"] == 8.0
    assert nacht[0]["betrag_eur"] == "44.00"
    assert feiertag and feiertag[0]["betrag_eur"] == "25.00"
    assert neu["lohn_eur"] == "289.00"  # 22 * 10 + 44 + 25
    assert neu["kosten_eur"] == "150.00"
    assert neu["verrechnung_eur"] == "500.00"
    assert neu["deckungsbeitrag_eur"] == "350.00"

    summen = body["summen"]
    assert summen["stunden"] == 18.0
    assert summen["zuschlag_eur"] == "69.00"
    assert summen["lohn_eur"] == "449.00"
    assert summen["kosten_eur"] == "270.00"
    assert summen["verrechnung_eur"] == "900.00"
    assert summen["deckungsbeitrag_eur"] == "630.00"


async def test_kein_satz_warnt_ehrlich(
    owner_db_connection, client, admin_headers, kalkulation_data
):
    """Mitarbeiter ohne historischen Satz: satz_basis=kein_satz + Warnung, 0 EUR."""
    await _eintrag(
        owner_db_connection, OTHER_USER_ID, TAG1,
        datetime(TAG1.year, TAG1.month, TAG1.day, 8, 0, tzinfo=timezone.utc),
        datetime(TAG1.year, TAG1.month, TAG1.day, 16, 0, tzinfo=timezone.utc),
    )

    antwort = client.post(
        "/api/v1/nachkalkulation/berechnen",
        json={"zeitraum_von": TAG1.isoformat(), "zeitraum_bis": TAG1.isoformat()},
        headers=admin_headers,
    )
    assert antwort.status_code == 200, antwort.text
    body = antwort.json()
    assert any("kein historischer Satz" in w for w in body["warnungen"])
    zeile = body["gruppen"][0]["zeilen"][0]
    assert zeile["satz_basis"] == "kein_satz"
    assert zeile["lohnsatz_eur"] is None
    assert zeile["lohn_eur"] == "0.00"
    assert zeile["verrechnung_eur"] == "400.00"  # Verrechnungssatz gilt weiter (50*8)


def test_export_csv_und_pdf(client, admin_headers):
    """CSV (Semikolon, Kopfzeile) und PDF (%PDF-Magie) als Controlling-Ausgabe."""
    csv_antwort = client.post(
        "/api/v1/nachkalkulation/export",
        json={
            "zeitraum_von": TAG1.isoformat(),
            "zeitraum_bis": TAG2.isoformat(),
            "format": "csv",
        },
        headers=admin_headers,
    )
    assert csv_antwort.status_code == 200, csv_antwort.text
    assert csv_antwort.headers["content-type"].startswith("text/csv")
    inhalt = csv_antwort.content.decode("utf-8-sig")
    assert inhalt.splitlines()[0].startswith("Auftrag")
    assert "attachment" in csv_antwort.headers.get("content-disposition", "")

    pdf_antwort = client.post(
        "/api/v1/nachkalkulation/export",
        json={
            "zeitraum_von": TAG1.isoformat(),
            "zeitraum_bis": TAG2.isoformat(),
            "format": "pdf",
        },
        headers=admin_headers,
    )
    assert pdf_antwort.status_code == 200, pdf_antwort.text
    assert pdf_antwort.headers["content-type"] == "application/pdf"
    assert pdf_antwort.content.startswith(b"%PDF")

    falsch = client.post(
        "/api/v1/nachkalkulation/export",
        json={
            "zeitraum_von": TAG1.isoformat(),
            "zeitraum_bis": TAG2.isoformat(),
            "format": "xlsx",
        },
        headers=admin_headers,
    )
    assert falsch.status_code == 422
