"""Hilfen der Wave-11-Integrationstests: feste Zeilen fuer Forensik und Wunschbericht.

Forensik und Wunschbericht lesen viele Tabellen mit festen Zeiten. Diese
Hilfen legen die Zeilen per Roh-SQL an (Tabelleneigner), damit Stempel-,
Erfassungs- und Stornozeit unabhaengig voneinander sind. Der Stempel-Trigger,
der timestamp = NOW() erzwingt, ist dabei kurz abgeschaltet (siehe ms3_support).

Buchungen des Wunschberichts liegen in wave11_buchungen_support, die selteneren
Forensik-Quellen in wave11_historie_support.
"""
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List
from uuid import UUID

import jwt
from psycopg2.extras import Json

from app.core.config import settings
from tests.integration.db_support import ADMIN_ID, OTHER_TENANT_ID, TENANT_ID, USER_ID, connect
from tests.integration.ms3_support import lokal

PRUEFER_ID = UUID("12345678-1234-1234-1234-123456789042")
ZWEITE_PERSON_ID = UUID("22222222-2222-4222-8222-222222222222")
FREMD_PERSON_ID = UUID("55555555-5555-4555-8555-555555555555")
FORENSIK = "/api/v1/audit/forensik"
MAERZ = {"von": "2026-03-01", "bis": "2026-03-31"}

_TRIGGER = "enforce_server_timestamp_and_round"


def run(statement: str, zeilen=(), *, ohne_trigger: bool = False) -> None:
    """Roh-SQL als Tabelleneigner; ohne_trigger laesst feste Stempelzeiten zu."""
    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            if ohne_trigger:
                cur.execute(f"ALTER TABLE zeiteintrag DISABLE TRIGGER {_TRIGGER}")
            try:
                for zeile in zeilen or ((),):
                    cur.execute(statement, zeile)
            finally:
                if ohne_trigger:
                    cur.execute(f"ALTER TABLE zeiteintrag ENABLE TRIGGER {_TRIGGER}")
    finally:
        conn.close()


def stempel(*zeilen: dict) -> List[str]:
    """Zeiteintraege mit fester Stempel-, Erfassungs- und Stornozeit; liefert die IDs.

    Schluessel je Zeile: stempel (Pflicht), erstellt, typ, herkunft, grund, drift,
    user, tenant, storniert, storniert_am, storniert_von, storno_grund.
    """
    werte = []
    for eintrag in zeilen:
        stempelzeit = eintrag["stempel"]
        herkunft = eintrag.get("herkunft", "stempel")
        storniert_von = eintrag.get("storniert_von")
        werte.append(
            (
                str(uuid.uuid4()),
                str(eintrag.get("tenant", TENANT_ID)),
                str(eintrag.get("user", USER_ID)),
                eintrag.get("typ", "kommen"),
                stempelzeit,
                stempelzeit,
                herkunft == "manuell",
                herkunft,
                eintrag.get("grund"),
                eintrag.get("erstellt", stempelzeit),
                eintrag.get("drift"),
                bool(eintrag.get("storniert")),
                eintrag.get("storniert_am"),
                str(storniert_von) if storniert_von is not None else None,
                eintrag.get("storno_grund"),
            )
        )
    run(
        """
        INSERT INTO zeiteintrag (
            id, tenant_id, user_id, typ, timestamp, timestamp_gerundet, is_manual,
            herkunft, herkunft_grund, created_at, client_clock_drift_sec,
            is_storniert, storniert_am, storniert_von, storno_grund
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        werte,
        ohne_trigger=True,
    )
    return [zeile[0] for zeile in werte]


def person_anlegen(
    kennung: UUID,
    *,
    tenant: UUID,
    email: str,
    name: str,
    rolle: str = "mitarbeiter",
    vorname: str = None,
    nachname: str = None,
) -> None:
    run(
        """
        INSERT INTO mitarbeiter (
            id, tenant_id, auth_user_id, email, name, vorname, nachname, rolle,
            is_active, erfasst_eigene_zeit
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, true, false)
        """,
        [(str(kennung), str(tenant), str(kennung), email, name, vorname, nachname, rolle)],
    )


def pruefer_anlegen() -> None:
    person_anlegen(
        PRUEFER_ID,
        tenant=TENANT_ID,
        email="test.pruefer@testbetrieb.de",
        name="Paula Prüfer",
        rolle="pruefer_readonly",
        vorname="Paula",
        nachname="Prüfer",
    )


def fremde_person_anlegen() -> None:
    person_anlegen(
        FREMD_PERSON_ID,
        tenant=OTHER_TENANT_ID,
        email="test.fremd@example.com",
        name="Fremdperson",
    )


def zweite_person_anlegen() -> None:
    """Zweite Person des eigenen Mandanten, fuer den Personenfilter."""
    person_anlegen(
        ZWEITE_PERSON_ID,
        tenant=TENANT_ID,
        email="test.zweit@testbetrieb.de",
        name="Zweite Person",
    )


def pruefer_headers() -> Dict[str, str]:
    """Token der Prueferin; die Rolle liest die API aus der mitarbeiter-Zeile."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(PRUEFER_ID),
        "tenant_id": str(TENANT_ID),
        "email": "test.pruefer@testbetrieb.de",
        "role": "authenticated",
        "aud": "authenticated",
        "exp": int((now + timedelta(hours=1)).timestamp()),
        "iat": int(now.timestamp()),
    }
    return {"Authorization": f"Bearer {jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)}"}


def satz_aenderung(
    *,
    geaendert: datetime,
    wirksam: date,
    user: UUID = USER_ID,
    tenant: UUID = TENANT_ID,
    akteur: UUID = ADMIN_ID,
) -> None:
    """Aenderungshistorie: Lohnsatz wirkt ab `wirksam`, erfasst am `geaendert`."""
    run(
        """
        INSERT INTO audit_change_history (
            tenant_id, entity_type, entity_id, action, actor_user_id, actor_role,
            changed_at_utc, valid_from_date, before_json, after_json, changed_fields
        ) VALUES (%s, 'mitarbeiter_stundensatz', %s, 'UPDATE', %s, 'admin', %s, %s, %s, %s, %s)
        """,
        [
            (
                str(tenant),
                str(user),
                str(akteur),
                geaendert,
                wirksam,
                Json({}),
                Json({"mitarbeiter_id": str(user), "gueltig_von": wirksam.isoformat(), "lohnsatz_eur": "12.50"}),
                ["lohnsatz_eur"],
            )
        ],
    )


def abschluss(
    *,
    festgeschrieben: datetime,
    user: UUID = USER_ID,
    tenant: UUID = TENANT_ID,
    von: UUID = ADMIN_ID,
) -> None:
    """Maerz 2026 in der Lohn-Stufe, festgeschrieben am gegebenen Zeitpunkt."""
    run(
        """
        INSERT INTO monatsabschluesse (tenant_id, user_id, jahr, monat, stufe, festgeschrieben_am, festgeschrieben_von)
        VALUES (%s, %s, 2026, 3, 'lohn', %s, %s)
        """,
        [(str(tenant), str(user), festgeschrieben, str(von))],
    )


def korrektur(
    eintrag_id: str,
    *,
    gestellt: datetime,
    entschieden: datetime,
    user: UUID = USER_ID,
    tenant: UUID = TENANT_ID,
) -> None:
    """Genehmigter Antrag auf den Zeitstempel; Antrag und Entscheidung derselben Person.

    Die Werte passen zum nachgetragenen Stempel 02.03.2026 08:00.
    """
    run(
        """
        INSERT INTO korrektur_antrag (
            id, tenant_id, zeiteintrag_id, user_id, feld, alt_wert, neu_wert, grund,
            status, entschieden_von, entschieden_am, created_at
        ) VALUES (%s, %s, %s, %s, 'timestamp', %s, %s, 'Uhr verrutscht', 'freigegeben', %s, %s, %s)
        """,
        [
            (
                str(uuid.uuid4()),
                str(tenant),
                eintrag_id,
                str(user),
                Json({"timestamp": "2026-03-02T08:00:00+01:00"}),
                Json({"timestamp": "2026-03-02T07:45:00+01:00"}),
                str(user),
                entschieden,
                gestellt,
            )
        ],
    )


def forensik(client, headers: Dict[str, str], **params) -> dict:
    """GET /audit/forensik ueber Maerz 2026; erwartet 200."""
    res = client.get(FORENSIK, params={**MAERZ, **params}, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()
