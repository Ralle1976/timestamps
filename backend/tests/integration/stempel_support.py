"""Helpers of the stamp tests (#177): the API in tests, a frozen clock, rounding, audit.

The trigger enforce_server_timestamp_and_round writes timestamp = NOW() on
every stamp. The API can therefore only stamp "now"; who needs a predictable
answer freezes the clock of the router instead. Everything the stamp request
computes follows that clock - the answer, the drift gate, the "today" of the
sequence gate, the ArbZG gate - while the row in the database keeps the real
NOW(). Routes of their own count with the real clock: the status endpoint,
the day matrix, the corrections.
Claims about a frozen stamp are made on the answer of the API, never on the row.
"""
import uuid
from datetime import datetime, timezone

import pytest

from app.core.config import settings
from app.core.limiter import limiter
from app.routers import zeiterfassung_secure
from tests.fixtures import jwt_helpers
from tests.integration.db_support import TENANT_ID, connect
from tests.integration.ms3_support import insert_entry
from tests.integration.wave11_support import run

STEMPEL = "/api/v1/zeiterfassung/clockin"
HISTORY = "/api/v1/zeiterfassung/history"
STATUS = "/api/v1/zeiterfassung/meine/status"
MATRIX = "/api/v1/kalender/matrix"
KORREKTUREN = "/api/v1/korrekturen"
FREIGEBEN = f"{KORREKTUREN}/{{}}/freigeben"

KOMMEN, GEHEN = "kommen", "gehen"
PAUSE_START, PAUSE_ENDE, DIENSTGANG = "pause_start", "pause_ende", "dienstgang"


@pytest.fixture(autouse=True)
def rate_limiter_zurueck():
    """The limiter counts per endpoint and IP - without a reset the file sums up."""
    limiter.reset()
    yield
    limiter.reset()


def utc(wert: datetime) -> datetime:
    """A timestamp of the API or the database as UTC; without a zone it is the UTC wall clock."""
    return wert.replace(tzinfo=timezone.utc) if wert.tzinfo is None else wert.astimezone(timezone.utc)


def moment(iso: str) -> datetime:
    return utc(datetime.fromisoformat(iso.replace("Z", "+00:00")))


def stempel(client, headers, typ: str, **zusatz):
    """One stamp over the API; the answer is the caller's to judge."""
    return client.post(STEMPEL, headers=headers, json={"typ": typ, **zusatz})


def regel(response) -> str:
    """The rule a 422 names."""
    assert response.status_code == 422, response.text
    return response.json()["detail"]["regel"]


def historie(client, headers, **params) -> list[dict]:
    response = client.get(HISTORY, headers=headers, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def eigenen_stempel_status(client, headers) -> dict:
    response = client.get(STATUS, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def antrag_stellen(client, headers, entry_id, feld, neuer_wert, grund) -> dict:
    response = client.post(
        KORREKTUREN,
        headers=headers,
        json={
            "zeiteintrag_id": str(entry_id),
            "feld": feld,
            "neuer_wert": neuer_wert,
            "grund": grund,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def einfuegen(**eintrag) -> str:
    """An entry placed straight into the table; its id as the API names it."""
    return str(insert_entry(**eintrag))


def token(kennung, tenant_id=TENANT_ID, email="test.user@testbetrieb.de") -> dict:
    """Headers of any account; the API reads the role from the mitarbeiter row."""
    claims = jwt_helpers.payload(kennung, tenant_id, email=email)
    token = jwt_helpers.encode(claims, settings.JWT_SECRET, settings.JWT_ALGORITHM)
    return {"Authorization": f"Bearer {token}"}


def kolonne_und_auftrag() -> tuple[uuid.UUID, uuid.UUID]:
    """A kolonne and an auftrag of the own tenant."""
    kolonne, auftrag = uuid.uuid4(), uuid.uuid4()
    run(
        "INSERT INTO kolonnen (id, tenant_id, name) VALUES (%s, %s, 'Kolonne West')",
        [(str(kolonne), str(TENANT_ID))],
    )
    run(
        "INSERT INTO auftraege (id, tenant_id, name) VALUES (%s, %s, 'Baustelle Nord')",
        [(str(auftrag), str(TENANT_ID))],
    )
    return kolonne, auftrag


def rundung_setzen(wert: str) -> None:
    """Rounding of the own tenant; without a row the server default applies."""
    run(
        "INSERT INTO tenant_settings (tenant_id, rundung) VALUES (%s, %s) "
        "ON CONFLICT (tenant_id) DO UPDATE SET rundung = EXCLUDED.rundung",
        [(str(TENANT_ID), wert)],
    )


def stempeluhr_modul(an: bool) -> None:
    """The stamp clock of the own tenant: an override wins over the preset."""
    run(
        "INSERT INTO tenant_settings (tenant_id, module_flags) VALUES (%s, %s) "
        "ON CONFLICT (tenant_id) DO UPDATE SET module_flags = EXCLUDED.module_flags",
        [(str(TENANT_ID), f'{{"stempeluhr": {str(an).lower()}}}')],
    )


def _lesen(sql: str, parameter=()) -> tuple[list[str], list[tuple]]:
    """One read on a connection of its own: the column names and the rows."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, parameter)
            return [spalte.name for spalte in cur.description], cur.fetchall()
    finally:
        conn.close()


def gespeichert(entry_id) -> dict:
    """Raw row of the entry: what the database kept."""
    namen, zeilen = _lesen(
        "SELECT typ, timestamp, timestamp_gerundet, notiz, is_storniert, "
        "herkunft, herkunft_grund FROM zeiteintrag WHERE id = %s",
        (str(entry_id),),
    )
    return dict(zip(namen, zeilen[0])) if zeilen else {}


def eintraege_von(kennung) -> list[str]:
    """Ids of the entries a person has, straight from the table."""
    _, zeilen = _lesen("SELECT id::text FROM zeiteintrag WHERE user_id = %s", (str(kennung),))
    return [zeile[0] for zeile in zeilen]


def datenbank_rundung(wert: datetime) -> datetime:
    """What the database rounds a moment to: the function the stamp trigger calls,
    with the rounding of the own tenant."""
    _, zeilen = _lesen(
        "SELECT calculate_rounded_timestamp(%s::timestamptz, %s::uuid)", (wert, str(TENANT_ID))
    )
    return utc(zeilen[0][0])


def audit_zeilen(aktion: str, entitaet_id) -> list[dict]:
    """Audit rows of one action on one entity, oldest first."""
    _, zeilen = _lesen(
        "SELECT user_id, alt_wert, neuer_wert FROM audit_log "
        "WHERE aktion = %s AND entitaet_id = %s ORDER BY timestamp",
        (aktion, str(entitaet_id)),
    )
    return [{"user_id": z[0], "alt_wert": z[1], "neuer_wert": z[2]} for z in zeilen]


class FesteUhr(datetime):
    """datetime of the router, pinned to one moment by uhr_einfrieren()."""

    moment: datetime | None = None

    @classmethod
    def now(cls, tz=None):
        assert cls.moment is not None, "FesteUhr is read without a frozen moment"
        if tz is None:
            return cls.moment.replace(tzinfo=None)
        return cls.moment.astimezone(tz)


def uhr_einfrieren(monkeypatch, zeitpunkt: datetime) -> None:
    """The router stamps every request with this moment; after the test the clock is gone."""
    monkeypatch.setattr(zeiterfassung_secure, "datetime", FesteUhr)
    monkeypatch.setattr(FesteUhr, "moment", zeitpunkt)
