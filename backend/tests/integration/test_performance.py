"""Timings against the routes that exist.

The file of #302 timed /zeiterfassung/clock-in, /zeiterfassung/my and
/export/csv - none of them exists - against fixtures that never existed
either. What the product has: the stamp under /zeiterfassung/clockin, the
history under /zeiterfassung/history, the CSV of the integrations router,
the month of the working-time account.
Every duration is the slowest of five runs; the thresholds are those of the
old file, the measured values are printed. The rounding and lookup timings
moved to tests/unit/test_performance_logik.py, where the default run
collects them. Three old tests had nothing left to measure - SPEC_WALL.md
names what runs instead of each.
"""
import contextlib
import gc
import logging
import os
import time
import tracemalloc
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from tests.integration.db_support import OTHER_USER_ID, USER_ID
from tests.integration.perf_support import (
    baustelle,
    ebenen,
    eintrage_einfuegen,
    gleichzeitig,
    personen,
    plan_der_history,
    statistik_aktualisieren,
)
from tests.integration.s302_support import dauer_von, lesen
from tests.integration.stempel_support import (
    HISTORY,
    STEMPEL,
    rate_limiter_zurueck,  # noqa: F401 - fixture, autouse
    stempel,
    uhr_einfrieren,
)

pytestmark = pytest.mark.integration

EXPORT = "/api/v1/integrations/zeitbuchungen/export"
RECALC = "/api/v1/arbeitszeitkonto/recalc"
MONAT = "/api/v1/arbeitszeitkonto/monat"
MONTAG = datetime(2026, 3, 2, 6, 0, tzinfo=timezone.utc)
MAERZ = [tag for tag in range(1, 32) if datetime(2026, 3, tag).weekday() < 5]


def stempel_nacheinander(momente) -> int:
    """One "kommen" per moment, as many minutes apart as the moments are."""
    return eintrage_einfuegen(USER_ID, [("kommen", moment) for moment in momente])


class TestAPIPerformance:
    @pytest.mark.performance
    def test_health_endpoint_response_time(self, client):
        antwort = client.get("/health")
        assert antwort.status_code == 200 and antwort.json()["status"] == "healthy"

        def aufruf():
            assert client.get("/health").status_code == 200

        dauer = dauer_von(aufruf)
        print(f"\n/health, slowest of 5: {dauer * 1000:.1f} ms")
        assert dauer < 0.05, f"Health check too slow: {dauer * 1000:.2f}ms"

    @pytest.mark.performance
    def test_clock_in_response_time(self, client, auth_headers_admin, monkeypatch):
        uhr_einfrieren(monkeypatch, MONTAG)
        frisch = iter(personen(client, auth_headers_admin, 5))

        def aufruf():
            # every run the first stamp of a person of its own: the sequence gate takes one "kommen" each
            antwort = stempel(client, next(frisch)[1], "kommen")
            assert antwort.status_code == 200, antwort.text
            assert antwort.json()["typ"] == "kommen"

        dauer = dauer_von(aufruf)
        print(f"\nstamp, slowest of 5: {dauer * 1000:.0f} ms")
        assert dauer < 0.2, f"Clock-In too slow: {dauer * 1000:.2f}ms"

    @pytest.mark.performance
    def test_zeiterfassung_list_response_time(self, client, auth_headers):
        stempel_nacheinander(MONTAG + timedelta(minutes=n) for n in range(100))

        def aufruf():
            antwort = client.get(HISTORY, headers=auth_headers, params={"limit": 100})
            assert antwort.status_code == 200, antwort.text
            return antwort.json()

        assert len({eintrag["id"] for eintrag in aufruf()}) == 100
        dauer = dauer_von(aufruf)
        print(f"\nhistory, 100 entries, slowest of 5: {dauer * 1000:.0f} ms")
        assert dauer < 0.5, f"List query too slow: {dauer * 1000:.2f}ms"

    @pytest.mark.performance
    def test_csv_export_response_time(self, client, auth_headers_admin):
        anzahl = eintrage_einfuegen(USER_ID, baustelle(MAERZ))

        def aufruf():
            return client.get(
                EXPORT,
                headers=auth_headers_admin,
                params={"von_datum": "2026-03-01", "bis_datum": "2026-03-31", "format": "csv"},
            )

        antwort = aufruf()
        assert antwort.status_code == 200, antwort.text
        assert antwort.headers["content-type"].startswith("text/csv")
        zeilen = antwort.content.decode("utf-8-sig").splitlines()
        assert len(zeilen) == anzahl + 1  # the header, then one line per stamp
        assert all(zeile.startswith("stempel:") for zeile in zeilen[1:])
        dauer = dauer_von(aufruf)
        print(f"\nCSV of a month ({anzahl} stamps), slowest of 5: {dauer * 1000:.0f} ms")
        assert dauer < 2.0, f"CSV export too slow: {dauer:.2f}s"


class TestConcurrentLoad:
    @pytest.mark.performance
    def test_concurrent_clock_ins(self, client, auth_headers_admin, monkeypatch):
        uhr_einfrieren(monkeypatch, MONTAG)
        leute = personen(client, auth_headers_admin, 10)

        start = time.perf_counter()
        antworten = gleichzeitig(
            client, [{"method": "POST", "url": STEMPEL, "headers": kopf, "json": {"typ": "kommen"}} for _, kopf in leute]
        )
        dauer = time.perf_counter() - start

        assert [antwort.status_code for antwort in antworten] == [200] * 10, [
            antwort.text for antwort in antworten if antwort.status_code != 200
        ]
        gestempelt = lesen(
            "SELECT DISTINCT user_id::text FROM zeiteintrag WHERE user_id::text = ANY(%s)",
            ([kennung for kennung, _ in leute],),
        )
        assert sorted(zeile[0] for zeile in gestempelt) == sorted(kennung for kennung, _ in leute)
        print(f"\n10 stamps at once: {dauer * 1000:.0f} ms")
        assert dauer < 2.0, f"Concurrent clock-ins too slow: {dauer:.2f}s"

    @pytest.mark.performance
    @pytest.mark.slow
    def test_high_load_simulation(self, client, auth_headers):
        stempel_nacheinander(MONTAG + timedelta(minutes=n) for n in range(50))

        start = time.perf_counter()
        antworten = gleichzeitig(
            client,
            [{"method": "GET", "url": HISTORY, "headers": auth_headers, "params": {"limit": 20}} for _ in range(100)],
        )
        dauer = time.perf_counter() - start

        assert [antwort.status_code for antwort in antworten] == [200] * 100
        print(f"\n100 history requests at once: {dauer:.2f} s")
        assert dauer < 10.0, f"100 requests took {dauer:.2f}s"


class TestDatabasePerformance:
    @pytest.mark.performance
    def test_zeiterfassung_query_with_pagination(self, client, auth_headers):
        stempel_nacheinander(datetime(2025, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=7 * n) for n in range(1000))

        def seite(offset: int) -> list[dict]:
            antwort = client.get(HISTORY, headers=auth_headers, params={"limit": 50, "offset": offset})
            assert antwort.status_code == 200, antwort.text
            return antwort.json()

        erste, zweite = seite(0), seite(50)
        assert len(erste) == len(zweite) == 50
        # a page never hands out a row twice
        assert not {eintrag["id"] for eintrag in erste} & {eintrag["id"] for eintrag in zweite}

        dauer = dauer_von(lambda: seite(500))
        print(f"\nhistory, page 11 of 1000 entries, slowest of 5: {dauer * 1000:.0f} ms")
        assert dauer < 0.1, f"Paginated query too slow: {dauer * 1000:.2f}ms"

    @pytest.mark.performance
    def test_aggregate_query_performance(self, client, auth_headers, auth_headers_admin):
        eintrage_einfuegen(USER_ID, baustelle(MAERZ))
        abgleich = client.post(
            RECALC,
            headers=auth_headers_admin,
            json={
                "user_id": str(USER_ID),
                "von": "2026-03-01",
                "bis": "2026-03-31",
                "grund": "Monatsabgleich fuer die Messung",
            },
        )
        assert abgleich.status_code == 200, abgleich.text

        def aufruf():
            antwort = client.get(MONAT, headers=auth_headers, params={"monat": "2026-03"})
            assert antwort.status_code == 200, antwort.text
            return antwort.json()

        monat = aufruf()
        assert monat["monat"] == "2026-03-01" and monat["user_id"] == str(USER_ID)
        assert monat["tage"] == 31  # the recalculation keeps a day row for every calendar day, worked or not
        assert Decimal(monat["ist_stunden"]) == Decimal("187.0")  # 22 working days, 8.5 hours each
        dauer = dauer_von(aufruf)
        print(f"\nmonth aggregate, slowest of 5: {dauer * 1000:.0f} ms")
        assert dauer < 0.3, f"Aggregate query too slow: {dauer * 1000:.2f}ms"

    @pytest.mark.performance
    def test_index_efficiency(self, client, auth_headers):
        stempel_nacheinander(MONTAG + timedelta(minutes=n) for n in range(20))
        # 5000 stamps of somebody else: the user's twenty are a needle in the haystack
        eintrage_einfuegen(
            OTHER_USER_ID,
            [("kommen", datetime(2026, 1, 5, 6, tzinfo=timezone.utc) + timedelta(minutes=n)) for n in range(5000)],
        )
        statistik_aktualisieren()

        plan = plan_der_history(client, auth_headers, von_datum="2026-03-01", bis_datum="2026-03-31")

        tabelle = [knoten for knoten in ebenen(plan) if knoten.get("Relation Name") == "zeiteintrag"]
        for knoten in tabelle:
            print(f"\n{knoten['Node Type']} on zeiteintrag, index: {knoten.get('Index Name')}")
        assert tabelle, "the plan never reaches zeiteintrag"
        assert all(knoten["Node Type"] != "Seq Scan" for knoten in tabelle), tabelle
        assert any("Index Name" in knoten for knoten in tabelle), tabelle


class TestMemoryUsage:
    @pytest.mark.performance
    def test_no_memory_leaks_in_requests(self, client, auth_headers, caplog, monkeypatch):
        stempel_nacheinander(MONTAG + timedelta(minutes=n) for n in range(50))

        def hundert():
            for _ in range(100):
                assert client.get(HISTORY, headers=auth_headers).status_code == 200

        # what pytest captures would count as growth: every log line of every
        # request stays in memory until the test ends. So the app logs to nowhere here.
        caplog.set_level(logging.WARNING)
        with open(os.devnull, "w", encoding="utf-8") as nirgendwo, contextlib.redirect_stdout(nirgendwo), monkeypatch.context() as stumm:
            # ENVIRONMENT=development makes the engine echo every statement, past any
            # logger level (sqlalchemy/log.py calls logger._log directly). The echo stays
            # on; its output goes nowhere and does not reach what pytest captures.
            echo = logging.getLogger("sqlalchemy.engine.Engine")
            stumm.setattr(echo, "propagate", False)
            for handler in echo.handlers:
                stumm.setattr(handler, "stream", nirgendwo)
            # the first hundred fill the pools and the caches; growth after that is the question
            hundert()
            gc.collect()
            tracemalloc.start()
            try:
                vor = tracemalloc.take_snapshot()
                hundert()
                gc.collect()
                nach = tracemalloc.take_snapshot()
            finally:
                tracemalloc.stop()

        unterschiede = nach.compare_to(vor, "lineno")
        wachstum = sum(stat.size_diff for stat in unterschiede)
        print(f"\n100 history requests: {wachstum / 1024:.0f} KiB more")
        for stat in sorted(unterschiede, key=lambda stat: stat.size_diff, reverse=True)[:3]:
            print(f"  {stat.size_diff / 1024:.0f} KiB: {stat.traceback[0]}")
        # the old ceiling was 10 MB; without the capture the app grows by kilobytes, so a megabyte is plenty
        assert wachstum < 1024 * 1024, f"Memory leak detected: {wachstum / 1024:.0f} KiB"
