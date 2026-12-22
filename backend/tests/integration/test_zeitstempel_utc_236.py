"""#236: timestamps stay exact when neither the app process nor the database
session runs in UTC.

Guided flow including its dependants, in a child process with ``TZ`` set to
UTC+1: an admin creates an account and reads the list back, the same admin
requests a four-eyes approval and a second admin decides on it at once. The
database session of the app role stands on a third zone for the time of the
run. Judged are the answers of the API against the instant the database kept,
the zone of every answer, and the gaps between request, decision and expiry -
before the fix they were 3600 s.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import psycopg2
import pytest

from scripts.testdb import database as testdb
from tests.integration.db_support import connect, database_url

pytestmark = pytest.mark.integration

BACKEND_ROOT = Path(__file__).resolve().parents[2]
KIND = "tests.integration.zeitstempel_support"
PROZESS_ZONE = "XYZ-1"  # UTC+1 without daylight saving; POSIX form, read on Linux and Windows
SITZUNGSZONE = "Asia/Kathmandu"  # +05:45: neither UTC nor the zone of the process
MIT_ZONE = (
    "post_created_at",
    "get_created_at",
    "get_updated_at",
    "angefordert_am",
    "entschieden_am",
)
FREIGABE_SPALTEN = ("angefordert_am", "entschieden_am", "ablauf_am")
EPOCHE = "extract(epoch FROM date_trunc('second', {}))::bigint"
# Zone offsets differ by multiples of a quarter of an hour, so a wrong zone
# shifts a value by at least that much.
VIERTEL_STUNDE = 900


def _sekunde(wert: str) -> int:
    """Whole seconds of an answer; without a zone it is read as the UTC wall
    clock it was written from."""
    zeit = datetime.fromisoformat(wert.replace("Z", "+00:00"))
    if zeit.tzinfo is None:
        zeit = zeit.replace(tzinfo=timezone.utc)
    return int(zeit.timestamp())


def _gespeichert(sql: str, schluessel: str) -> tuple[int, ...]:
    """Whole seconds the database kept; read as the table owner, outside the
    session of the app."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, (schluessel,))
            return tuple(int(wert) for wert in cur.fetchone())
    finally:
        conn.close()


def test_exact_outside_utc(tmp_path):
    url = database_url()
    teile = testdb.url_parts(url)
    rolle = f'"{teile["user"]}" IN DATABASE "{teile["database"]}"'
    try:
        admin = testdb.connect(testdb.superuser_url(url))
        admin.autocommit = True
        with admin.cursor() as cur:
            # A killed run cannot reset the default, so every run starts clean.
            cur.execute(f"ALTER ROLE {rolle} RESET timezone")
            cur.execute(f"ALTER ROLE {rolle} SET timezone TO %s", (SITZUNGSZONE,))
    except (psycopg2.OperationalError, psycopg2.errors.InsufficientPrivilege) as exc:
        pytest.skip(f"the session zone of the app cannot be pinned: {exc}")

    ausgabe = tmp_path / "befund.json"
    vorher = time.time()
    try:
        kind = subprocess.run(
            [sys.executable, "-m", KIND, str(ausgabe)],
            cwd=BACKEND_ROOT,
            env={**os.environ, "TZ": PROZESS_ZONE},
            capture_output=True,
            text=True,
            # importing and starting the app alone takes minutes on a loaded runner
            timeout=600,
        )
    finally:
        with admin.cursor() as cur:
            cur.execute(f"ALTER ROLE {rolle} RESET timezone")
        admin.close()
    nachher = time.time()

    assert kind.returncode == 0, kind.stderr[-3000:]
    befund = json.loads(ausgabe.read_text(encoding="utf-8"))
    if befund["ortszeit_offset"] != 3600:
        pytest.skip(
            f"TZ={PROZESS_ZONE} is not applied on this platform "
            f"(local offset {befund['ortszeit_offset']} s)"
        )
    assert befund["sitzungszone"] == SITZUNGSZONE

    konto = _gespeichert(
        f"SELECT {EPOCHE.format('created_at')} FROM urlaubskonten WHERE id = %s",
        befund["konto_id"],
    )[0]
    freigabe = dict(
        zip(
            FREIGABE_SPALTEN,
            _gespeichert(
                "SELECT "
                + ", ".join(EPOCHE.format(spalte) for spalte in FREIGABE_SPALTEN)
                + " FROM vier_augen_freigaben WHERE id = %s",
                befund["freigabe_id"],
            ),
        )
    )

    # Every finding is reported, so that a run against the old code names all
    # symptoms of the issue at once.
    fehler = []
    if befund["post_created_at"] != befund["get_created_at"]:
        fehler.append(
            f"POST created_at {befund['post_created_at']} != GET {befund['get_created_at']}"
        )
    for feld in MIT_ZONE:
        if not befund[feld].endswith("Z"):
            fehler.append(f"{feld} without zone: {befund[feld]}")

    # What the write path answers is the instant the database kept.
    gespeichert = {"post_created_at": konto, **freigabe}
    for feld in ("post_created_at", "angefordert_am", "entschieden_am"):
        abstand = _sekunde(befund[feld]) - gespeichert[feld]
        if abstand:
            fehler.append(
                f"{feld} {befund[feld]}: answer is {abstand} s away from the stored instant"
            )

    # The database kept the moment of writing, not an hour earlier.
    if not vorher - 2 <= konto <= nachher + 2:
        fehler.append(f"created_at is stored {konto - int(vorher)} s away from the write")

    # Request, decision and expiry stem from one moment; a zone shows as a gap
    # that is not a whole number of days.
    for feld in ("entschieden_am", "ablauf_am"):
        luecke = freigabe[feld] - freigabe["angefordert_am"]
        if VIERTEL_STUNDE <= luecke % 86400 <= 86400 - VIERTEL_STUNDE:
            fehler.append(f"{feld} - angefordert_am = {luecke} s")
    assert fehler == [], "; ".join(fehler)
