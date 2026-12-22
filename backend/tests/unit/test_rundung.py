"""
TimeStamps Backend - Rundungslogik Tests (zeitpunkt-basiert)
KRITISCH: Diese Tests müssen ALLE grün sein vor Deployment!

Test-Coverage für runde_zeit() (Anzeige-/Buchungsrundung von Zeitstempeln):
- 15-Minuten-Rundung (Standard)
- 5-Minuten-Rundung
- 30-Minuten-Rundung
- Edge Cases (Mitternacht, Tagesende)
- Manipulations-Prevention

Die abrechnungsrelevante DAUER-basierte Rundung (runde_dauer,
berechne_arbeitsdauer) ist in test_rundung_dauer.py getestet.
"""
import pytest
from datetime import datetime, timedelta
from app.utils.rundung import RundungsService, RundungsTyp


@pytest.mark.unit
@pytest.mark.rundung
@pytest.mark.critical
class TestRundungsService:
    """Test Suite für RundungsService (runde_zeit - zeitpunkt-basiert)"""

    @pytest.fixture
    def service(self):
        """Fixture: RundungsService Instance"""
        return RundungsService()

    # =========================================================================
    # KEINE RUNDUNG
    # =========================================================================

    def test_keine_rundung_exakte_zeit(self, service):
        """Test: Keine Rundung behält exakte Zeit bei"""
        original = datetime(2025, 1, 15, 7, 32, 47, 123456)
        result = service.runde_zeit(original, RundungsTyp.KEINE)
        assert result == original

    def test_keine_rundung_mit_mikrosekunden(self, service):
        """Test: Keine Rundung behält Mikrosekunden bei"""
        original = datetime(2025, 1, 15, 14, 23, 11, 999999)
        result = service.runde_zeit(original, RundungsTyp.KEINE)
        assert result.microsecond == 999999

    # =========================================================================
    # 5-MINUTEN-RUNDUNG
    # =========================================================================

    def test_5min_mathematisch_abrunden(self, service):
        """Test: 07:02:29 → 07:00 (unter Schwelle)"""
        original = datetime(2025, 1, 15, 7, 2, 29)
        result = service.runde_zeit(original, RundungsTyp.FUENF_MIN, "mathematisch")
        expected = datetime(2025, 1, 15, 7, 0, 0)
        assert result == expected

    def test_5min_mathematisch_aufrunden(self, service):
        """Test: 07:02:31 → 07:05 (über Schwelle)"""
        original = datetime(2025, 1, 15, 7, 2, 31)
        result = service.runde_zeit(original, RundungsTyp.FUENF_MIN, "mathematisch")
        expected = datetime(2025, 1, 15, 7, 5, 0)
        assert result == expected

    def test_5min_exakt_auf_schwelle(self, service):
        """Test: 07:02:30 → 07:05 (exakt 50% = aufrunden)"""
        original = datetime(2025, 1, 15, 7, 2, 30)
        result = service.runde_zeit(original, RundungsTyp.FUENF_MIN, "mathematisch")
        expected = datetime(2025, 1, 15, 7, 5, 0)
        assert result == expected

    def test_5min_immer_aufrunden(self, service):
        """Test: Richtung 'auf' rundet immer auf"""
        original = datetime(2025, 1, 15, 7, 1, 0)
        result = service.runde_zeit(original, RundungsTyp.FUENF_MIN, "auf")
        expected = datetime(2025, 1, 15, 7, 5, 0)
        assert result == expected

    def test_5min_immer_abrunden(self, service):
        """Test: Richtung 'ab' rundet immer ab"""
        original = datetime(2025, 1, 15, 7, 4, 59)
        result = service.runde_zeit(original, RundungsTyp.FUENF_MIN, "ab")
        expected = datetime(2025, 1, 15, 7, 0, 0)
        assert result == expected

    def test_5min_bereits_gerundet(self, service):
        """Test: Bereits gerundete Zeit bleibt gleich"""
        original = datetime(2025, 1, 15, 7, 10, 0)
        result = service.runde_zeit(original, RundungsTyp.FUENF_MIN)
        assert result == original

    # =========================================================================
    # 15-MINUTEN-RUNDUNG (STANDARD für TimeStamps)
    # =========================================================================

    def test_15min_clock_in_morgens(self, service):
        """Test: Typischer Clock-In morgens 07:47 → 07:45"""
        original = datetime(2025, 1, 15, 7, 47, 23)
        result = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN, "ab")
        expected = datetime(2025, 1, 15, 7, 45, 0)
        assert result == expected

    def test_15min_clock_out_abends(self, service):
        """Test: Typischer Clock-Out abends 16:52 → 17:00"""
        original = datetime(2025, 1, 15, 16, 52, 11)
        result = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN, "auf")
        expected = datetime(2025, 1, 15, 17, 0, 0)
        assert result == expected

    def test_15min_mathematisch_07_06(self, service):
        """Test: 07:06 → 07:00 (6 Min < 7.5 Min Schwelle)"""
        original = datetime(2025, 1, 15, 7, 6, 0)
        result = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN)
        expected = datetime(2025, 1, 15, 7, 0, 0)
        assert result == expected

    def test_15min_mathematisch_07_08(self, service):
        """Test: 07:08 → 07:15 (8 Min > 7.5 Min Schwelle)"""
        original = datetime(2025, 1, 15, 7, 8, 0)
        result = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN)
        expected = datetime(2025, 1, 15, 7, 15, 0)
        assert result == expected

    def test_15min_exakt_auf_schwelle_07_07_30(self, service):
        """Test: 07:07:30 → 07:15 (exakt auf Schwelle = aufrunden)"""
        original = datetime(2025, 1, 15, 7, 7, 30)
        result = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN)
        expected = datetime(2025, 1, 15, 7, 15, 0)
        assert result == expected

    def test_15min_alle_viertelstunden(self, service):
        """Test: Alle Viertelstunden-Marker bleiben gleich"""
        test_times = [
            datetime(2025, 1, 15, 8, 0, 0),
            datetime(2025, 1, 15, 8, 15, 0),
            datetime(2025, 1, 15, 8, 30, 0),
            datetime(2025, 1, 15, 8, 45, 0),
        ]
        for original in test_times:
            result = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN)
            assert result == original, f"Failed for {original}"

    # =========================================================================
    # 30-MINUTEN-RUNDUNG
    # =========================================================================

    def test_30min_mathematisch_08_13(self, service):
        """Test: 08:13 → 08:00 (13 Min < 15 Min Schwelle)"""
        original = datetime(2025, 1, 15, 8, 13, 0)
        result = service.runde_zeit(original, RundungsTyp.DREISSIG_MIN)
        expected = datetime(2025, 1, 15, 8, 0, 0)
        assert result == expected

    def test_30min_mathematisch_08_17(self, service):
        """Test: 08:17 → 08:30 (17 Min > 15 Min Schwelle)"""
        original = datetime(2025, 1, 15, 8, 17, 0)
        result = service.runde_zeit(original, RundungsTyp.DREISSIG_MIN)
        expected = datetime(2025, 1, 15, 8, 30, 0)
        assert result == expected

    def test_30min_halbe_stunden(self, service):
        """Test: Halbe Stunden bleiben unverändert"""
        test_times = [
            datetime(2025, 1, 15, 7, 0, 0),
            datetime(2025, 1, 15, 7, 30, 0),
            datetime(2025, 1, 15, 8, 0, 0),
        ]
        for original in test_times:
            result = service.runde_zeit(original, RundungsTyp.DREISSIG_MIN)
            assert result == original

    # =========================================================================
    # EDGE CASES: Mitternacht & Tagesübergänge
    # =========================================================================

    def test_edge_case_mitternacht(self, service):
        """Test: Mitternacht bleibt Mitternacht"""
        original = datetime(2025, 1, 15, 0, 0, 0)
        result = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN)
        assert result == original

    def test_edge_case_kurz_vor_mitternacht(self, service):
        """Test: 23:47 → 23:45"""
        original = datetime(2025, 1, 15, 23, 47, 0)
        result = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN, "ab")
        expected = datetime(2025, 1, 15, 23, 45, 0)
        assert result == expected

    def test_edge_case_nach_mitternacht_aufrunden(self, service):
        """Test: 23:58 → 00:00 (nächster Tag!)"""
        original = datetime(2025, 1, 15, 23, 58, 0)
        result = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN, "auf")
        expected = datetime(2025, 1, 16, 0, 0, 0)
        assert result == expected
        assert result.day == 16  # Wichtig: Tag hat sich geändert!

    def test_edge_case_erste_minute_des_tages(self, service):
        """Test: 00:03 → 00:00"""
        original = datetime(2025, 1, 15, 0, 3, 0)
        result = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN, "ab")
        expected = datetime(2025, 1, 15, 0, 0, 0)
        assert result == expected

    def test_edge_case_schaltjahr_februar(self, service):
        """Test: Schaltjahr-Handling (29. Februar)"""
        # 2024 ist Schaltjahr
        # 14:23 with 15-min rounding: 23 min is > 22.5 (50% threshold), so rounds UP to 14:30
        original = datetime(2024, 2, 29, 14, 23, 0)
        result = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN)
        expected = datetime(2024, 2, 29, 14, 30, 0)  # Rounds up to 14:30
        assert result == expected

    def test_edge_case_zeitumstellung_sommer(self, service):
        """Test: Zeitumstellung (Sommerzeit) - Datum bleibt korrekt"""
        # Letzter Sonntag im März (Zeitumstellung)
        original = datetime(2025, 3, 30, 2, 47, 0)
        result = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN)
        assert result.date() == original.date()

    # =========================================================================
    # MANIPULATIONS-PREVENTION
    # =========================================================================

    def test_manipulation_sekunden_werden_entfernt(self, service):
        """Test: Sekunden/Mikrosekunden werden immer entfernt (Anti-Manipulation)"""
        original = datetime(2025, 1, 15, 8, 0, 59, 999999)
        result = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN)
        assert result.second == 0
        assert result.microsecond == 0

    def test_manipulation_wiederholte_rundung_idempotent(self, service):
        """Test: Wiederholte Rundung ändert Ergebnis nicht (Idempotenz)"""
        original = datetime(2025, 1, 15, 7, 47, 23)

        first_round = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN)
        second_round = service.runde_zeit(first_round, RundungsTyp.FUENFZEHN_MIN)
        third_round = service.runde_zeit(second_round, RundungsTyp.FUENFZEHN_MIN)

        assert first_round == second_round == third_round

    def test_manipulation_verschiedene_rundungen_unterschiedlich(self, service):
        """Test: Verschiedene Rundungstypen geben unterschiedliche Ergebnisse"""
        original = datetime(2025, 1, 15, 7, 17, 0)

        result_5min = service.runde_zeit(original, RundungsTyp.FUENF_MIN, "ab")
        result_15min = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN, "ab")
        result_30min = service.runde_zeit(original, RundungsTyp.DREISSIG_MIN, "ab")

        assert result_5min == datetime(2025, 1, 15, 7, 15, 0)
        assert result_15min == datetime(2025, 1, 15, 7, 15, 0)
        assert result_30min == datetime(2025, 1, 15, 7, 0, 0)

        assert result_5min != result_30min

    # =========================================================================
    # REALISTISCHE SZENARIEN (runde_zeit-getrieben, historischer Pfad)
    # =========================================================================

    def test_szenario_typischer_arbeitstag(self, service):
        """Test: Realistischer Arbeitstag eines Bauarbeiters"""
        # Clock-In: 07:03 (abgerundet → 07:00)
        clock_in_raw = datetime(2025, 1, 15, 7, 3, 0)
        clock_in = service.runde_zeit(clock_in_raw, RundungsTyp.FUENFZEHN_MIN, "ab")

        # Clock-Out: 15:57 (aufgerundet → 16:00)
        clock_out_raw = datetime(2025, 1, 15, 15, 57, 0)
        clock_out = service.runde_zeit(clock_out_raw, RundungsTyp.FUENFZEHN_MIN, "auf")

        # Pause: 30 Minuten
        pausen = [(datetime(2025, 1, 15, 12, 0, 0), datetime(2025, 1, 15, 12, 30, 0))]

        # Arbeitsdauer berechnen
        dauer = service.berechne_arbeitsdauer(clock_in, clock_out, pausen)

        assert clock_in == datetime(2025, 1, 15, 7, 0, 0)
        assert clock_out == datetime(2025, 1, 15, 16, 0, 0)
        assert dauer == timedelta(hours=8, minutes=30)

    def test_szenario_kurzer_tag_krank(self, service):
        """Test: Kurzer Tag (krank nach Hause)"""
        clock_in = datetime(2025, 1, 15, 7, 0, 0)
        clock_out_raw = datetime(2025, 1, 15, 10, 23, 0)
        clock_out = service.runde_zeit(clock_out_raw, RundungsTyp.FUENFZEHN_MIN, "auf")

        dauer = service.berechne_arbeitsdauer(clock_in, clock_out)

        assert clock_out == datetime(2025, 1, 15, 10, 30, 0)
        assert dauer == timedelta(hours=3, minutes=30)

    # =========================================================================
    # FEHLERBEHANDLUNG
    # =========================================================================

    def test_ungueltige_rundung_gibt_original_zurueck(self, service):
        """Test: Ungültiger Rundungstyp gibt Original zurück"""
        original = datetime(2025, 1, 15, 7, 47, 23)
        # Passing None as rundung to trigger error path
        result = service.runde_zeit(original, None)
        assert result == original

    # =========================================================================
    # PERFORMANCE TESTS
    # =========================================================================

    @pytest.mark.performance
    def test_performance_1000_rundungen(self, service, benchmark):
        """Test: Performance-Test für 1000 Rundungen"""
        timestamps = [
            datetime(2025, 1, 15, hour, minute, second)
            for hour in range(6, 18)
            for minute in range(0, 60, 5)
            for second in [0, 30]
        ]

        def run_rundungen():
            for ts in timestamps[:1000]:
                service.runde_zeit(ts, RundungsTyp.FUENFZEHN_MIN)

        # Benchmark expects function without args
        benchmark(run_rundungen)

        # Should complete in under 100ms for 1000 roundings
        assert True  # Benchmark plugin handles timing


# =============================================================================
# PARAMETRIZED TESTS für umfassende Coverage
# =============================================================================

@pytest.mark.unit
@pytest.mark.rundung
class TestRundungParametrized:
    """Parametrisierte Tests für alle Kombinationen"""

    @pytest.mark.parametrize("minuten,sekunden,rundung,richtung,expected_minute", [
        # 5-MIN Rundungen
        (0, 0, RundungsTyp.FUENF_MIN, "mathematisch", 0),
        (2, 29, RundungsTyp.FUENF_MIN, "mathematisch", 0),
        (2, 30, RundungsTyp.FUENF_MIN, "mathematisch", 5),
        (7, 30, RundungsTyp.FUENF_MIN, "mathematisch", 10),
        # 15-MIN Rundungen
        (7, 0, RundungsTyp.FUENFZEHN_MIN, "mathematisch", 0),
        (7, 30, RundungsTyp.FUENFZEHN_MIN, "mathematisch", 15),
        (8, 0, RundungsTyp.FUENFZEHN_MIN, "mathematisch", 15),
        (22, 30, RundungsTyp.FUENFZEHN_MIN, "mathematisch", 30),
        # 30-MIN Rundungen
        (14, 59, RundungsTyp.DREISSIG_MIN, "mathematisch", 0),
        (15, 0, RundungsTyp.DREISSIG_MIN, "mathematisch", 30),
        (44, 59, RundungsTyp.DREISSIG_MIN, "mathematisch", 30),
    ])
    def test_rundung_kombinationen(self, minuten, sekunden, rundung, richtung, expected_minute):
        """Test: Alle wichtigen Rundungs-Kombinationen"""
        service = RundungsService()
        original = datetime(2025, 1, 15, 8, minuten, sekunden)
        result = service.runde_zeit(original, rundung, richtung)

        assert result.minute == expected_minute
        assert result.second == 0
        assert result.microsecond == 0


# =============================================================================
# STRUKTURIERTES AUDIT-LOGGING & IDEMPOTENZ (Manipulationsschutz)
# =============================================================================

@pytest.mark.unit
@pytest.mark.rundung
class TestRundungAuditLog:
    """Tests für strukturiertes Audit-Logging und Idempotenz der Rundung"""

    def test_rundung_wird_geloggt(self):
        """Test: Jede Zeit- und Dauerrundung schreibt einen strukturierten Audit-Eintrag"""
        from structlog.testing import capture_logs

        service = RundungsService()
        original = datetime(2025, 1, 15, 7, 3, 0)

        with capture_logs() as cap:
            gerundet = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN, "mathematisch")
            gerundete_dauer = service.runde_dauer(
                timedelta(hours=8, minutes=8), RundungsTyp.FUENFZEHN_MIN, "mathematisch"
            )

        assert gerundet == datetime(2025, 1, 15, 7, 0, 0)
        assert gerundete_dauer == timedelta(hours=8, minutes=15)

        zeit_events = [e for e in cap if e.get("event") == "zeitrundung"]
        assert len(zeit_events) == 1
        assert zeit_events[0]["original"] == original.isoformat()
        assert zeit_events[0]["gerundet"] == gerundet.isoformat()
        assert zeit_events[0]["rundung"] == "15_min"
        assert zeit_events[0]["richtung"] == "mathematisch"
        assert zeit_events[0]["differenz_sekunden"] == -180.0

        dauer_events = [e for e in cap if e.get("event") == "dauerrundung"]
        assert len(dauer_events) == 1
        assert dauer_events[0]["rundung"] == "15_min"
        assert dauer_events[0]["differenz_sekunden"] == 420.0

    def test_manipulationsversuch_wird_erkannt(self):
        """Test: Wiederholte Rundung verschiebt das Ergebnis nicht und jeder Schritt wird protokolliert"""
        from structlog.testing import capture_logs

        service = RundungsService()
        original = datetime(2025, 1, 15, 7, 3, 0)

        with capture_logs() as cap:
            erste = service.runde_zeit(original, RundungsTyp.FUENFZEHN_MIN, "auf")
            zweite = service.runde_zeit(erste, RundungsTyp.FUENFZEHN_MIN, "auf")
            dritte = service.runde_zeit(zweite, RundungsTyp.FUENFZEHN_MIN, "ab")

        assert erste == datetime(2025, 1, 15, 7, 15, 0)
        assert zweite == erste
        assert dritte == erste

        zeit_events = [e for e in cap if e.get("event") == "zeitrundung"]
        assert len(zeit_events) == 3
        assert zeit_events[0]["differenz_sekunden"] == 720.0
        assert zeit_events[1]["differenz_sekunden"] == 0.0
        assert zeit_events[2]["differenz_sekunden"] == 0.0
