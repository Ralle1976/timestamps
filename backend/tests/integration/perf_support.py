"""What the performance tests need: load data, parallel requests, a query plan.

Timings alone prove little without data and without competition: the entries
come straight from the table (the stamp trigger would write NOW() over every
timestamp), the requests go out in the one event loop the app runs in, and
the plan is the one Postgres makes for the statement the history route
really sends.
"""
import asyncio
import re
import uuid
from datetime import date, datetime, time, timezone
from typing import Iterable

import httpx
from psycopg2.extras import execute_values
from sqlalchemy import event

from app.db.database import get_engine
from tests.integration.db_support import TENANT_ID, connect
from tests.integration.ms3_support import _TRIGGER as STEMPEL_TRIGGER
from tests.integration.s302_support import konto_anlegen, lesen
from tests.integration.stempel_support import HISTORY, token

# Berlin 07:00 to 16:00 with half an hour of lunch, in UTC
TAG = [("kommen", time(6, 0)), ("pause_start", time(11, 0)), ("pause_ende", time(11, 30)), ("gehen", time(15, 0))]


def personen(client, admin_headers, anzahl: int) -> list[tuple[str, dict]]:
    """As many fresh employees as a load needs: id and headers of each."""
    leute = []
    for nummer in range(anzahl):
        email = f"last{nummer}@testbetrieb.de"
        konto_id = konto_anlegen(client, admin_headers, email=email)["id"]
        leute.append((konto_id, token(uuid.UUID(konto_id), email=email)))
    return leute


def baustelle(tage: Iterable[int]) -> list[tuple[str, datetime]]:
    """Four stamps for every listed day of March 2026."""
    return [
        (typ, datetime.combine(date(2026, 3, tag), uhr, tzinfo=timezone.utc)) for tag in tage for typ, uhr in TAG
    ]


def eintrage_einfuegen(kennung, stempel: Iterable[tuple[str, datetime]]) -> int:
    """Entries straight into the table, as many as there are stamps."""
    zeilen = [
        (str(uuid.uuid4()), str(TENANT_ID), str(kennung), typ, moment, moment, False, "stempel", False)
        for typ, moment in stempel
    ]
    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(f"ALTER TABLE zeiteintrag DISABLE TRIGGER {STEMPEL_TRIGGER}")
            try:
                execute_values(
                    cur,
                    "INSERT INTO zeiteintrag (id, tenant_id, user_id, typ, timestamp, timestamp_gerundet, "
                    "is_manual, herkunft, is_storniert) VALUES %s",
                    zeilen,
                )
            finally:
                cur.execute(f"ALTER TABLE zeiteintrag ENABLE TRIGGER {STEMPEL_TRIGGER}")
    finally:
        conn.close()
    return len(zeilen)


def gleichzeitig(client, anfragen: list[dict]) -> list[httpx.Response]:
    """Responses of requests sent at the same time, in the order given: in the
    one event loop the app runs in, the way the traffic really arrives."""

    async def alle():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=client.app), base_url="http://test"
        ) as dabei:
            return list(await asyncio.gather(*(dabei.request(**anfrage) for anfrage in anfragen)))

    return client.portal.call(alle)


def plan_der_history(client, headers, **params) -> dict:
    """The plan of the statement the history route sends - not of a copy of it."""
    gefangen = []

    def festhalten(conn, cursor, statement, parameters, context, executemany):
        if "FROM zeiteintrag" in statement and "OFFSET" in statement:
            gefangen.append((statement, parameters))

    engine = get_engine().sync_engine
    event.listen(engine, "before_cursor_execute", festhalten)
    try:
        assert client.get(HISTORY, headers=headers, params=params).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", festhalten)

    (statement, parameter), = gefangen
    # asyncpg numbers its placeholders and binds its own types; psycopg2 takes
    # %s and text: one number per parameter, in order
    assert re.findall(r"\$(\d+)", statement) == [str(nummer + 1) for nummer in range(len(parameter))]
    werte = tuple(wert if isinstance(wert, (int, float)) else str(wert) for wert in parameter)
    plan, = lesen("EXPLAIN (FORMAT JSON) " + re.sub(r"\$\d+", "%s", statement), werte)[0][0]
    return plan["Plan"]


def ebenen(plan: dict) -> Iterable[dict]:
    """Every node of a plan, parents before children."""
    yield plan
    for kind in plan.get("Plans", []):
        yield from ebenen(kind)


def statistik_aktualisieren() -> None:
    """The planner decides on the statistics of a table; TRUNCATE leaves none."""
    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("ANALYZE zeiteintrag")
    finally:
        conn.close()
