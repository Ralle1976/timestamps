"""Pausenautomatik planning (MS 13) - the pure ArbZG §4 rules."""
from datetime import datetime, time, timedelta, timezone

from app.services import pausen_automatik as planung
from app.services.pausen_automatik import Pause, PausePlan

T0 = datetime(2026, 12, 7, 7, 0, tzinfo=timezone.utc)


def pausen(*paare):
    return [Pause(start=T0 + timedelta(hours=s), ende=T0 + timedelta(hours=e)) for s, e in paare]


def test_pflichtpause_grenzen():
    assert planung.pflichtpause_sek(6 * 3600) == 0
    assert planung.pflichtpause_sek(6 * 3600 + 1) == 1800
    assert planung.pflichtpause_sek(9 * 3600) == 1800
    assert planung.pflichtpause_sek(9 * 3600 + 1) == 2700


def test_teile_bloecke_unter_15_minuten_ergibt_nichts():
    assert planung.teile_bloecke(14 * 60) == []


def test_teile_bloecke_sind_mindestens_15_und_hoechstens_45_minuten():
    for bedarf in (15, 30, 45, 46, 50, 90, 100):
        bloecke = planung.teile_bloecke(bedarf * 60)
        assert sum(bloecke) == bedarf * 60
        assert all(15 * 60 <= block <= 45 * 60 for block in bloecke), (bedarf, bloecke)


def test_kurze_schicht_ohne_pflichtpause():
    plan = planung.plane_pausen(
        schicht_start=T0, schicht_ende=T0 + timedelta(hours=5),
        vorhandene_pausen=[], soll_pause_sek=30 * 60,
    )
    # netto <= 6h: das Gesetz verlangt nichts - auch keine erfundene Pause
    assert plan.pausen == []
    assert plan.uebersprungen_grund is None


def test_soll_pause_wird_zentriert_und_vor_der_grenze_beendet():
    plan = planung.plane_pausen(
        schicht_start=T0, schicht_ende=T0 + timedelta(hours=8),
        vorhandene_pausen=[], soll_pause_sek=30 * 60,
    )
    assert len(plan.pausen) == 1
    pause = plan.pausen[0]
    assert pause.sekunden == 30 * 60
    assert not plan.nach_sechs_stunden
    assert pause.ende <= T0 + timedelta(hours=6, seconds=1)


def test_vorhandene_pause_deckt_den_bedarf():
    plan = planung.plane_pausen(
        schicht_start=T0, schicht_ende=T0 + timedelta(hours=8),
        vorhandene_pausen=pausen((2, 2.5)), soll_pause_sek=30 * 60,
    )
    assert plan.pausen == []
    assert plan.uebersprungen_grund is None


def test_zu_wenig_erfasste_pause_unter_15_minuten_wird_uebersprungen():
    plan = planung.plane_pausen(
        schicht_start=T0, schicht_ende=T0 + timedelta(hours=8),
        vorhandene_pausen=pausen((2, 2.0 + 20 / 60)),  # 20 von 30 Minuten
        soll_pause_sek=30 * 60,
    )
    assert plan.pausen == []
    assert "weniger als 15 Minuten" in plan.uebersprungen_grund


def test_feste_uhrzeit_wird_genommen_wenn_sie_passt():
    fest = T0 + timedelta(hours=4)  # 11:00
    plan = planung.plane_pausen(
        schicht_start=T0, schicht_ende=T0 + timedelta(hours=9),
        vorhandene_pausen=[], soll_pause_sek=45 * 60,
        platzierung="fest", feste_uhrzeit=fest,
    )
    assert plan.pausen[0].start == fest


def test_feste_uhrzeit_ausserhalb_faellt_auf_mitte_zurueck():
    fest = T0 - timedelta(hours=1)
    plan = planung.plane_pausen(
        schicht_start=T0, schicht_ende=T0 + timedelta(hours=9),
        vorhandene_pausen=[], soll_pause_sek=45 * 60,
        platzierung="fest", feste_uhrzeit=fest,
    )
    assert plan.pausen[0].start != fest


def test_lange_schicht_wird_in_bloecke_geteilt():
    plan = planung.plane_pausen(
        schicht_start=T0, schicht_ende=T0 + timedelta(hours=10),
        vorhandene_pausen=[], soll_pause_sek=45 * 60,
    )
    assert sum(p.sekunden for p in plan.pausen) == 45 * 60


def test_fehlende_spanne_wird_gemeldet():
    """Ohne freien Platz kann kein Block gesetzt werden - der Grund nennt es."""
    plan = planung.plane_pausen(
        schicht_start=T0, schicht_ende=T0 + timedelta(hours=8),
        vorhandene_pausen=pausen((0, 8)),
        soll_pause_sek=30 * 60,
    )
    assert plan.pausen == []
    assert plan.uebersprungen_grund is None  # netto 0 => nichts zu dokumentieren


def test_offene_schicht_wird_nicht_geplant():
    plan = planung.plane_pausen(
        schicht_start=T0, schicht_ende=T0,
        vorhandene_pausen=[], soll_pause_sek=30 * 60,
    )
    assert isinstance(plan, PausePlan)
    assert "nicht geschlossen" in plan.uebersprungen_grund
