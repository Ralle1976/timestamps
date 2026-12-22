"""Rounding, lookups and hashing timed - no database, no client.

The rounding and lookup tests moved here from tests/integration/
test_performance.py, where the default run never collected them (--ignore
of the directory). The hashing is measured instead of benchmarked: the
benchmark plugin switches itself off under the coverage of the default run.
"""
import time
from datetime import datetime

import pytest

from app.core.security import hash_password, verify_password
from app.utils.rundung import RundungsService, RundungsTyp


@pytest.mark.performance
class TestRoundingPerformance:
    """Performance Tests für Rundungslogik"""

    def test_single_rounding_performance(self):
        """Test: Einzelne Rundung sollte < 1ms dauern"""
        service = RundungsService()
        timestamp = datetime(2025, 1, 15, 7, 47, 23)

        start = time.perf_counter()
        result = service.runde_zeit(timestamp, RundungsTyp.FUENFZEHN_MIN)
        duration = time.perf_counter() - start

        assert duration < 0.001, f"Single rounding too slow: {duration * 1000:.2f}ms"

    def test_bulk_rounding_performance(self):
        """Test: 1000 Rundungen sollten < 100ms dauern"""
        service = RundungsService()
        timestamps = [
            datetime(2025, 1, 15, hour, minute, second)
            for hour in range(6, 18)
            for minute in range(0, 60, 5)
            for second in [0, 30]
        ]

        start = time.perf_counter()
        for ts in timestamps[:1000]:
            service.runde_zeit(ts, RundungsTyp.FUENFZEHN_MIN)
        duration = time.perf_counter() - start

        assert duration < 0.1, f"Bulk rounding too slow: {duration * 1000:.2f}ms"

    def test_arbeitsdauer_calculation_performance(self):
        """Test: Arbeitsdauer-Berechnung sollte < 1ms dauern"""
        service = RundungsService()
        start_time = datetime(2025, 1, 15, 7, 0, 0)
        end_time = datetime(2025, 1, 15, 16, 0, 0)
        pausen = [
            (datetime(2025, 1, 15, 9, 0, 0), datetime(2025, 1, 15, 9, 15, 0)),
            (datetime(2025, 1, 15, 12, 0, 0), datetime(2025, 1, 15, 12, 30, 0))
        ]

        start = time.perf_counter()
        result = service.berechne_arbeitsdauer(start_time, end_time, pausen)
        duration = time.perf_counter() - start

        assert duration < 0.001, f"Duration calculation too slow: {duration * 1000:.2f}ms"


@pytest.mark.performance
class TestDataStructurePerformance:
    """Tests für Datenstruktur-Effizienz"""

    def test_list_vs_set_lookup(self):
        """Test: Set-Lookup ist schneller als List für große Datenmengen"""
        # Create test data
        user_ids_list = [f"user-{i}" for i in range(10000)]
        user_ids_set = set(user_ids_list)

        target = "user-9999"

        # List lookup
        start_list = time.perf_counter()
        result_list = target in user_ids_list
        duration_list = time.perf_counter() - start_list

        # Set lookup
        start_set = time.perf_counter()
        result_set = target in user_ids_set
        duration_set = time.perf_counter() - start_set

        assert result_list == result_set == True
        assert duration_set < duration_list * 0.1, "Set lookup should be much faster"


@pytest.mark.performance
class TestHashingPerformance:
    def test_password_hash_costs(self):
        """bcrypt is slow on purpose: cost 12, about a quarter of a second - never faster."""
        dauern = []
        for _ in range(3):
            start = time.perf_counter()
            hash_es = hash_password("TestPassword123!")
            dauern.append(time.perf_counter() - start)
            assert hash_es.startswith("$2b$12$")
            assert verify_password("TestPassword123!", hash_es)

        print(f"\nhash_password, three runs: {[f'{d * 1000:.0f} ms' for d in dauern]}")
        # too fast would mean the cost was lowered; too slow would price the login out
        assert min(dauern) > 0.05, f"Hash far too fast: {min(dauern) * 1000:.0f}ms"
        assert max(dauern) < 2.0, f"Hash too slow: {max(dauern):.2f}s"
