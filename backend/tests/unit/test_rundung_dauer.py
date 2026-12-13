"""
TimeStamps Backend - Tests für die DAUER-basierte Rundung
KRITISCH: Abrechnungsrelevanter Pfad (Lohn) — Tests müssen ALLE grün sein!

Getestet werden:
- runde_dauer(): kaufmännische Rundung einer Dauer (exakt 50% = AUFRUNDEN,
  bewusst nicht Python-round(), da dort Banker's Rounding greift)
- berechne_arbeitsdauer(): ROHE Zeitpunkte → Pausen (überlappungsfrei gemergt)
  → EINMALIGE Rundung der Netto-Dauer

Gegenstück für die zeitpunkt-basierte runde_zeit(): test_rundung.py
"""
import pytest
from datetime import datetime, timedelta
from app.utils.rundung import RundungsService, RundungsTyp


@pytest.mark.unit
@pytest.mark.rundung
@pytest.mark.critical
class TestRundeDauer:
    """Tests für dauer-basierte Rundung (abrechnungsrelevanter Pfad)"""

    @pytest.fixture
    def service(self):
        """Fixture: RundungsService Instance"""
        return RundungsService()

    def test_dauer_keine_unveraendert(self, service):
        """Test: KEINE gibt die Dauer exakt unverändert zurück"""
        dauer = timedelta(hours=8, minutes=2, seconds=17)
        assert service.runde_dauer(dauer, RundungsTyp.KEINE) == dauer

    def test_dauer_exakt_50_prozent_rundet_auf(self, service):
        """Test: 7min30s bei 15_min → 15min (exakt 50% = AUFRUNDEN, kaufmännisch)"""
        result = service.runde_dauer(timedelta(minutes=7, seconds=30), RundungsTyp.FUENFZEHN_MIN)
        assert result == timedelta(minutes=15)

    def test_dauer_bankers_rounding_gegenprobe(self, service):
        """Gegenprobe: Python round() nutzt Banker's Rounding (round(0.5) == 0),
        runde_dauer muss bei exakt 50% trotzdem AUFRUNDEN"""
        assert round(0.5) == 0  # Beweis: Python-round() wäre hier falsch
        result = service.runde_dauer(timedelta(minutes=7, seconds=30), RundungsTyp.FUENFZEHN_MIN)
        assert result == timedelta(minutes=15)

    def test_dauer_knapp_drunter(self, service):
        """Test: 7min29s → 0 (knapp unter 50% der 15min-Schwelle)"""
        result = service.runde_dauer(timedelta(minutes=7, seconds=29), RundungsTyp.FUENFZEHN_MIN)
        assert result == timedelta(0)

    def test_dauer_knapp_draeber(self, service):
        """Test: 7min31s → 15min (knapp über 50% der 15min-Schwelle)"""
        result = service.runde_dauer(timedelta(minutes=7, seconds=31), RundungsTyp.FUENFZEHN_MIN)
        assert result == timedelta(minutes=15)

    def test_dauer_exakt_auf_grenze_unveraendert(self, service):
        """Test: Exakt auf der Grenze bleibt in ALLEN Richtungen unverändert"""
        for richtung in ("mathematisch", "auf", "ab"):
            result = service.runde_dauer(timedelta(minutes=15), RundungsTyp.FUENFZEHN_MIN, richtung)
            assert result == timedelta(minutes=15), f"Failed für richtung={richtung}"

    def test_dauer_richtung_auf(self, service):
        """Test: Richtung 'auf' rundet immer auf"""
        result = service.runde_dauer(timedelta(minutes=7), RundungsTyp.FUENFZEHN_MIN, "auf")
        assert result == timedelta(minutes=15)

    def test_dauer_richtung_ab(self, service):
        """Test: Richtung 'ab' rundet immer ab"""
        result = service.runde_dauer(timedelta(minutes=8), RundungsTyp.FUENFZEHN_MIN, "ab")
        assert result == timedelta(0)

    def test_dauer_negativ_klemmt_auf_null(self, service):
        """Test: Negative Dauer wird vor der Rundung auf 0 geklemmt.
        KEINE bleibt definitionsgemäß UNVERÄNDERT (auch negativ) —
        die Klemmung greift nur im echten Rundungspfad."""
        assert service.runde_dauer(timedelta(minutes=-3), RundungsTyp.KEINE) == timedelta(minutes=-3)
        for rundung in (RundungsTyp.FUENF_MIN, RundungsTyp.FUENFZEHN_MIN, RundungsTyp.DREISSIG_MIN):
            result = service.runde_dauer(timedelta(minutes=-3), rundung)
            assert result == timedelta(0), f"Failed für rundung={rundung}"

    def test_dauer_unbekannter_typ_unveraendert(self, service):
        """Test: Unbekannter Rundungstyp gibt Dauer unverändert zurück (konsistent zu runde_zeit)"""
        dauer = timedelta(hours=8, minutes=2)
        result = service.runde_dauer(dauer, None)
        assert result == dauer


@pytest.mark.unit
@pytest.mark.rundung
@pytest.mark.critical
class TestBerechneArbeitsdauerDauerbasiert:
    """Tests: dauer-basierte Rundung in berechne_arbeitsdauer (ROHE Zeitpunkte rein)"""

    @pytest.fixture
    def service(self):
        """Fixture: RundungsService Instance"""
        return RundungsService()

    def test_rohe_zeitpunkte_15min_rundet_netto(self, service):
        """Test: 08:14–16:16 roh = 8:02 brutto → mit 15_min → 8:00 NETTO
        (zeitpunkt-basiert wäre 8:15 — hier bewusst dauer-basiert!)"""
        start = datetime(2025, 1, 15, 8, 14, 0)
        ende = datetime(2025, 1, 15, 16, 16, 0)

        dauer = service.berechne_arbeitsdauer(start, ende, rundung=RundungsTyp.FUENFZEHN_MIN)

        assert dauer == timedelta(hours=8)

    def test_rohe_zeitpunkte_mit_pause(self, service):
        """Test: 08:14–16:16 mit Pause 12:00–12:30 → netto 7:32 → gerundet 7:30"""
        start = datetime(2025, 1, 15, 8, 14, 0)
        ende = datetime(2025, 1, 15, 16, 16, 0)
        pausen = [(datetime(2025, 1, 15, 12, 0, 0), datetime(2025, 1, 15, 12, 30, 0))]

        dauer = service.berechne_arbeitsdauer(start, ende, pausen, RundungsTyp.FUENFZEHN_MIN)

        assert dauer == timedelta(hours=7, minutes=30)

    def test_ueberlappende_pausen_werden_nur_einmal_abgezogen(self, service):
        """Regression: Überlappende Pausen werden als UNION abgezogen:
        [12:00–12:30] ∪ [12:15–12:45] = 45min Abzug (alter Bug: Einzeldauern
        summiert = 60min Abzug → 7:00 statt korrekt 7:15)."""
        start = datetime(2025, 1, 15, 8, 0, 0)
        ende = datetime(2025, 1, 15, 16, 0, 0)
        pausen = [
            (datetime(2025, 1, 15, 12, 0, 0), datetime(2025, 1, 15, 12, 30, 0)),
            (datetime(2025, 1, 15, 12, 15, 0), datetime(2025, 1, 15, 12, 45, 0)),
        ]

        dauer = service.berechne_arbeitsdauer(start, ende, pausen)

        # 8h brutto - 45min Union = 7h 15min
        assert dauer == timedelta(hours=7, minutes=15)

    def test_ueber_mitternacht_mit_30min_rundung(self, service):
        """Test: Nachtschicht 22:00–06:00 (exakt 8h) über Mitternacht mit 30_min"""
        start = datetime(2025, 1, 15, 22, 0, 0)
        ende = datetime(2025, 1, 16, 6, 0, 0)

        dauer = service.berechne_arbeitsdauer(start, ende, rundung=RundungsTyp.DREISSIG_MIN)

        assert dauer == timedelta(hours=8)

    def test_ende_vor_start_gibt_null_auch_mit_rundung(self, service):
        """Test: ende <= start → 0 (auch wenn Rundung gesetzt ist)"""
        dauer = service.berechne_arbeitsdauer(
            datetime(2025, 1, 15, 16, 0, 0),
            datetime(2025, 1, 15, 8, 0, 0),
            rundung=RundungsTyp.FUENFZEHN_MIN
        )

        assert dauer == timedelta(0)

    def test_keine_rundung_brutto_minus_pausen_exakt(self, service):
        """Test: KEINE = brutto − pausen exakt (Sekunden bleiben erhalten)"""
        start = datetime(2025, 1, 15, 8, 0, 3)
        ende = datetime(2025, 1, 15, 16, 0, 47)
        pausen = [(datetime(2025, 1, 15, 12, 0, 0), datetime(2025, 1, 15, 12, 30, 0))]

        dauer = service.berechne_arbeitsdauer(start, ende, pausen, RundungsTyp.KEINE)

        brutto = ende - start
        assert dauer == brutto - timedelta(minutes=30)
        assert dauer == timedelta(hours=7, minutes=30, seconds=44)

    def test_invalide_pausen_werden_uebersprungen(self, service):
        """Test: Pausen mit ende <= start werden ignoriert"""
        start = datetime(2025, 1, 15, 8, 0, 0)
        ende = datetime(2025, 1, 15, 16, 0, 0)
        pausen = [
            (datetime(2025, 1, 15, 13, 0, 0), datetime(2025, 1, 15, 12, 0, 0)),  # invers
            (datetime(2025, 1, 15, 14, 0, 0), datetime(2025, 1, 15, 14, 0, 0)),  # leer
        ]

        dauer = service.berechne_arbeitsdauer(start, ende, pausen)

        assert dauer == timedelta(hours=8)

    def test_pause_vor_schichtbeginn_wird_geclippt(self, service):
        """Regression (D2): Arbeit 08-16, Pause 07:30-08:30 — nur der
        Teil INNERHALB der Schicht zählt (30min Abzug, nicht 60min)."""
        start = datetime(2025, 1, 15, 8, 0, 0)
        ende = datetime(2025, 1, 15, 16, 0, 0)
        pausen = [(datetime(2025, 1, 15, 7, 30, 0), datetime(2025, 1, 15, 8, 30, 0))]

        dauer = service.berechne_arbeitsdauer(start, ende, pausen)

        assert dauer == timedelta(hours=7, minutes=30)

    def test_pause_nach_schichtende_wird_geclippt(self, service):
        """Pause vollständig außerhalb der Schicht => kein Abzug."""
        start = datetime(2025, 1, 15, 8, 0, 0)
        ende = datetime(2025, 1, 15, 16, 0, 0)
        pausen = [(datetime(2025, 1, 15, 17, 0, 0), datetime(2025, 1, 15, 18, 0, 0))]

        dauer = service.berechne_arbeitsdauer(start, ende, pausen)

        assert dauer == timedelta(hours=8)

    def test_pause_ueber_schichtfenster_hinaus_teilweise_geclippt(self, service):
        """Pause 15:30-17:00 bei Schicht 08-16: nur 15:30-16:00 zählt (30min)."""
        start = datetime(2025, 1, 15, 8, 0, 0)
        ende = datetime(2025, 1, 15, 16, 0, 0)
        pausen = [(datetime(2025, 1, 15, 15, 30, 0), datetime(2025, 1, 15, 17, 0, 0))]

        dauer = service.berechne_arbeitsdauer(start, ende, pausen)

        assert dauer == timedelta(hours=7, minutes=30)


@pytest.mark.unit
@pytest.mark.rundung
@pytest.mark.critical
class TestArbeitsdauerBasis:
    """Basis-Verhalten von berechne_arbeitsdauer (ohne Rundung, KEINE als Default)"""

    @pytest.fixture
    def service(self):
        """Fixture: RundungsService Instance"""
        return RundungsService()

    def test_arbeitsdauer_ohne_pause(self, service):
        """Test: Arbeitsdauer ohne Pause (8h)"""
        start = datetime(2025, 1, 15, 8, 0, 0)
        ende = datetime(2025, 1, 15, 16, 0, 0)

        dauer = service.berechne_arbeitsdauer(start, ende)

        assert dauer == timedelta(hours=8)
        assert dauer.total_seconds() / 3600 == 8.0

    def test_arbeitsdauer_mit_einer_pause(self, service):
        """Test: Arbeitsdauer mit 30min Pause (7.5h netto)"""
        start = datetime(2025, 1, 15, 8, 0, 0)
        ende = datetime(2025, 1, 15, 16, 0, 0)
        pausen = [(datetime(2025, 1, 15, 12, 0, 0), datetime(2025, 1, 15, 12, 30, 0))]

        dauer = service.berechne_arbeitsdauer(start, ende, pausen)

        assert dauer == timedelta(hours=7, minutes=30)

    def test_arbeitsdauer_mit_mehreren_pausen(self, service):
        """Test: Arbeitsdauer mit mehreren Pausen"""
        start = datetime(2025, 1, 15, 8, 0, 0)
        ende = datetime(2025, 1, 15, 17, 0, 0)
        pausen = [
            (datetime(2025, 1, 15, 10, 0, 0), datetime(2025, 1, 15, 10, 15, 0)),  # 15min
            (datetime(2025, 1, 15, 12, 0, 0), datetime(2025, 1, 15, 12, 45, 0)),  # 45min
        ]

        dauer = service.berechne_arbeitsdauer(start, ende, pausen)

        # 9h - 1h = 8h
        assert dauer == timedelta(hours=8)

    def test_arbeitsdauer_invalide_reihenfolge(self, service):
        """Test: Ende vor Start gibt 0h"""
        start = datetime(2025, 1, 15, 16, 0, 0)
        ende = datetime(2025, 1, 15, 8, 0, 0)

        dauer = service.berechne_arbeitsdauer(start, ende)

        assert dauer == timedelta(0)

    def test_arbeitsdauer_gleiche_zeit(self, service):
        """Test: Start == Ende gibt 0h"""
        zeit = datetime(2025, 1, 15, 8, 0, 0)

        dauer = service.berechne_arbeitsdauer(zeit, zeit)

        assert dauer == timedelta(0)

    def test_arbeitsdauer_pause_laenger_als_arbeit(self, service):
        """Test: Pause länger als Arbeitszeit → 0h (nie negativ)"""
        start = datetime(2025, 1, 15, 8, 0, 0)
        ende = datetime(2025, 1, 15, 10, 0, 0)
        pausen = [(datetime(2025, 1, 15, 8, 0, 0), datetime(2025, 1, 15, 12, 0, 0))]

        dauer = service.berechne_arbeitsdauer(start, ende, pausen)

        assert dauer == timedelta(0)
        assert dauer >= timedelta(0)  # Nie negativ!

    def test_arbeitsdauer_ueber_mitternacht(self, service):
        """Test: Nachtschicht über Mitternacht"""
        start = datetime(2025, 1, 15, 22, 0, 0)
        ende = datetime(2025, 1, 16, 6, 0, 0)

        dauer = service.berechne_arbeitsdauer(start, ende)

        assert dauer == timedelta(hours=8)

    def test_szenario_ueberstunden(self, service):
        """Test: Überstunden (12h Tag)"""
        clock_in = datetime(2025, 1, 15, 6, 0, 0)
        clock_out = datetime(2025, 1, 15, 18, 0, 0)

        pausen = [
            (datetime(2025, 1, 15, 9, 30, 0), datetime(2025, 1, 15, 9, 45, 0)),
            (datetime(2025, 1, 15, 12, 0, 0), datetime(2025, 1, 15, 12, 30, 0)),
            (datetime(2025, 1, 15, 15, 0, 0), datetime(2025, 1, 15, 15, 15, 0)),
        ]

        dauer = service.berechne_arbeitsdauer(clock_in, clock_out, pausen)

        # 12h - 1h pausen (15+30+15 min) = 11h
        assert dauer == timedelta(hours=11)
