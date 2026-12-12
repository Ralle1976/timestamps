"""Hilfen fuer die MS3-Integrationstests: Zeiteintraege mit echten Zeiten.

Der DB-Trigger `enforce_server_timestamp_and_round` setzt beim INSERT
`timestamp = NOW()`. Fuer Kalender-/Korrektur-Tests braucht es aber
bestimmte Tage, deshalb wird der Trigger - wie in test_archiving.py -
kurz abgeschaltet (nur der Tabelleneigner darf das).
"""
from datetime import date, datetime, time
from zoneinfo import ZoneInfo
import uuid

from tests.integration.db_support import TENANT_ID, USER_ID, connect

BERLIN = ZoneInfo("Europe/Berlin")

_TRIGGER = "enforce_server_timestamp_and_round"


def lokal(tag: date, stunde: int, minute: int = 0) -> datetime:
    """Lokale Berliner Zeit als aware datetime (DB speichert UTC)."""
    return datetime.combine(tag, time(stunde, minute), tzinfo=BERLIN)


def insert_entry(
    *,
    user_id: uuid.UUID = USER_ID,
    typ: str = "kommen",
    timestamp: datetime,
    tenant_id: uuid.UUID = TENANT_ID,
    notiz: str | None = None,
    herkunft: str = "stempel",
) -> uuid.UUID:
    """Zeiteintrag mit vorgegebener Zeit einfuegen (Test-Setup)."""
    entry_id = uuid.uuid4()
    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(f"ALTER TABLE zeiteintrag DISABLE TRIGGER {_TRIGGER}")
            try:
                cur.execute(
                    """
                    INSERT INTO zeiteintrag (
                        id, tenant_id, user_id, typ, timestamp,
                        timestamp_gerundet, notiz, is_manual, herkunft,
                        is_storniert, created_at, updated_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, false, %s, false, NOW(), NOW())
                    """,
                    (
                        str(entry_id),
                        str(tenant_id),
                        str(user_id),
                        typ,
                        timestamp,
                        timestamp,
                        notiz,
                        herkunft,
                    ),
                )
            finally:
                cur.execute(f"ALTER TABLE zeiteintrag ENABLE TRIGGER {_TRIGGER}")
    finally:
        conn.close()
    return entry_id


def fetch_entry(entry_id: uuid.UUID) -> dict:
    """Rohzeile eines Zeiteintrags (Dict mit Spaltennamen)."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, user_id, typ, timestamp, timestamp_gerundet,
                       notiz, is_storniert, herkunft, herkunft_grund,
                       korrektur_von_id, geklont_von_zeiteintrag_id,
                       erstellt_von_user_id
                FROM zeiteintrag WHERE id = %s
                """,
                (str(entry_id),),
            )
            spalten = [beschreibung[0] for beschreibung in cur.description]
            zeile = cur.fetchone()
            return dict(zip(spalten, zeile)) if zeile else {}
    finally:
        conn.close()


def count_audit(aktion: str, entitaet_id: uuid.UUID) -> int:
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM audit_log WHERE aktion = %s AND entitaet_id = %s",
                (aktion, str(entitaet_id)),
            )
            return cur.fetchone()[0]
    finally:
        conn.close()
