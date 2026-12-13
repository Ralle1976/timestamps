"""Feiertags-Kalender: fixe/moving Days + Bundesland-Differenzen."""
from datetime import date

from app.services.feiertagskalender import feiertage_bundesland, ist_feiertag


def test_gemeinsame_feiertage_2026():
    f = feiertage_bundesland(2026, "NI")
    assert date(2026, 1, 1) in f  # Neujahr
    assert date(2026, 4, 3) in f  # Karfreitag (Ostern 2026-04-05)
    assert date(2026, 4, 6) in f  # Ostermontag
    assert date(2026, 5, 1) in f  # 1. Mai
    assert date(2026, 5, 14) in f  # Himmelfahrt (Ostern + 39)
    assert date(2026, 5, 25) in f  # Pfingstmontag (Ostern + 50)
    assert date(2026, 10, 3) in f  # Tag der Einheit
    assert date(2026, 12, 25) in f and date(2026, 12, 26) in f
    assert len(f) == 10  # NI hat keine zusaetzlichen regionalen


def test_bundesland_differenzen():
    by = feiertage_bundesland(2026, "BY")
    assert date(2026, 1, 6) in by  # 3. Koenig (BW/BY/ST)
    assert date(2026, 11, 1) in by  # Allerheiligen (BW/BY/NW/RP/SL)
    assert date(2026, 6, 4) in by  # Fronleichnam (Ostern + 60)

    sl = feiertage_bundesland(2026, "SL")
    assert date(2026, 8, 15) in sl  # Mariae Himmelfahrt (nur Saarland)

    th = feiertage_bundesland(2026, "TH")
    assert date(2026, 9, 20) in th  # Weltkindertag

    sn = feiertage_bundesland(2026, "SN")
    assert date(2026, 11, 18) in sn  # Buess-/Bettag (Mittwoch vor 23.11.)

    be = feiertage_bundesland(2026, "BE")
    assert date(2026, 3, 8) in be  # Frauentag (BE/MV)


def test_ist_feiertag_namen():
    name = ist_feiertag(date(2026, 4, 3), "NI")
    assert name and "Karfreitag" in name
    assert ist_feiertag(date(2026, 2, 10), "NI") is None


def test_kein_unbekanntes_bundesland():
    import pytest
    with pytest.raises(ValueError):
        feiertage_bundesland(2026, "XX")


def test_halbe_feiertage_24_31():
    """24.12./31.12. als halbe Feiertage (MS-9/10-Export)."""
    from app.services.feiertagskalender import ist_halber_feiertag

    assert ist_halber_feiertag(date(2026, 12, 24)) is not None
    assert ist_halber_feiertag(date(2026, 12, 31)) is not None
    assert ist_halber_feiertag(date(2026, 12, 23)) is None
    assert ist_halber_feiertag(date(2026, 6, 15)) is None


def test_betriebsferien_hook():
    """Betriebsferien-Zeitraeume fuer IST-Kalender/Ressourcenplaner (MS 9/10)."""
    from datetime import timedelta
    from app.services.feiertagskalender import ist_betriebsferien

    zeitraeume = [
        {"von": "2026-07-20", "bis": "2026-08-07"},
        {"von": "2026-12-23", "bis": "2027-01-05"},
    ]
    assert ist_betriebsferien(zeitraeume, date(2026, 7, 20)) is True  # von
    assert ist_betriebsferien(zeitraeume, date(2026, 8, 7)) is True   # bis (inkl.)
    assert ist_betriebsferien(zeitraeume, date(2026, 12, 24)) is True
    assert ist_betriebsferien(zeitraeume, date(2027, 1, 5)) is True   # Jahreswechsel
    assert ist_betriebsferien(zeitraeume, date(2026, 8, 8)) is False
    assert ist_betriebsferien(None, date(2026, 7, 20)) is False
    assert ist_betriebsferien([], date(2026, 7, 20)) is False
