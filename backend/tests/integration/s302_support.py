"""Helpers of the Entskippung (#302): raw reads, accounts over the API, measured time.

The five files of #302 were written against fixtures that never existed. The
repaired tests get here what they need beyond stempel_support: a second read
from the table, an account made the way the product makes one (there is no
/auth/register - the admin creates accounts), and the time of the slowest of
five runs.
"""
import time

from tests.integration.db_support import connect

AUTH = "/api/v1/auth"
EMAIL = "ralf.rohde@testbetrieb.de"
PASSWORT = "Rohde2026"


def lesen(sql: str, parameter=()) -> list[tuple]:
    """Rows straight from the table: the second read of every write."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, parameter)
            return cur.fetchall()
    finally:
        conn.close()


def konto_koerper(password: str = PASSWORT, email: str = EMAIL) -> dict:
    """The body of an account creation, with this password unless said otherwise."""
    return {"vorname": "Ralf", "nachname": "Rohde", "email": email, "password": password, "rolle": "mitarbeiter"}


def konto_anlegen(client, admin_headers, *, email: str = EMAIL, password: str = PASSWORT, rolle: str = "mitarbeiter") -> dict:
    """An account made by the admin, the only way the product makes one."""
    response = client.post(
        "/api/v1/mitarbeiter",
        headers=admin_headers,
        json={"vorname": "Ralf", "nachname": "Rohde", "email": email, "password": password, "rolle": rolle},
    )
    assert response.status_code == 201, response.text
    return response.json()


def login(client, email: str = EMAIL, password: str = PASSWORT):
    """Employee login; the answer is the caller's to judge."""
    return client.post(f"{AUTH}/login", json={"email": email, "password": password})


def dauer_von(aufruf, laeufe: int = 5) -> float:
    """Seconds of the slowest of five runs; the call judges its own answer.
    One fast run proves nothing: the first pays the imports, a later one the garbage collector."""
    dauer = 0.0
    for _ in range(laeufe):
        start = time.perf_counter()
        aufruf()
        dauer = max(dauer, time.perf_counter() - start)
    return dauer
