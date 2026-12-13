"""
MS 8 — Guards: ArbZG §5 (Ruhezeit), §6 (Nachtarbeit), TzBfG §12 (Ankündigung).
Rein funktional, keine DB.
"""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.services.schicht_guards import pruefe_schicht

TZ = ZoneInfo("Europe/Berlin")
HEUTE = date(2026, 12, 8)
TAG = date(2026, 12, 10)


def _schicht(tag, h_start, h_ende):
    start = datetime(tag.year, tag.month, tag.day, h_start, tzinfo=TZ).astimezone(timezone.utc)
    ende_d = tag if h_ende > h_start else tag + timedelta(days=1)
    ende = datetime(ende_d.year, ende_d.month, ende_d.day, h_ende, tzinfo=TZ).astimezone(timezone.utc)
    return (start, ende)


def _regeln(ergebnisse, regel=None):
    wenn = [e for e in ergebnisse if regel is None or e.regel == regel]
    return [(e.ebene, e.regel) for e in wenn]


class TestArbZG5Ruhezeit:
    def test_null_stunden_ruhezeit_ist_hard(self):
        vorher = _schicht(TAG - timedelta(days=1), 22, 6)
        frueh = _schicht(TAG, 6, 14)
        r = pruefe_schicht(heute=HEUTE, datum=TAG, schicht=frueh,
                           vorherige_schicht=vorher)
        assert ("hard", "ArbZG §5") in _regeln(r, "ArbZG §5")

    def test_kurzer_wechsel_10h30_warnung(self):
        vorher = _schicht(TAG - timedelta(days=1), 22, 6)
        spaet = _schicht(TAG, 16, 23)
        r = pruefe_schicht(heute=HEUTE, datum=TAG, schicht=spaet,
                           vorherige_schicht=vorher)
        assert ("warnung", "ArbZG §5") in _regeln(r, "ArbZG §5")

    def test_11h_ruhezeit_ist_ruhig(self):
        vorher = _schicht(TAG - timedelta(days=1), 22, 9)
        spaet = _schicht(TAG, 20, 23)
        r = pruefe_schicht(heute=HEUTE, datum=TAG, schicht=spaet,
                           vorherige_schicht=vorher)
        assert not [e for e in r if e.regel == "ArbZG §5"]

    def test_ruhezeit_nach_der_schicht_hard(self):
        # Frueh 06-14, naechste Nacht startet 22:00 am selben Tag → 8h → hard
        frueh = _schicht(TAG, 6, 14)
        r = pruefe_schicht(heute=HEUTE, datum=TAG, schicht=frueh,
                           naechste_schicht=_schicht(TAG, 22, 6))
        assert ("hard", "ArbZG §5") in _regeln(r, "ArbZG §5")

    def test_pausen_verlaengern_ruhezeit_nicht(self):
        # Schicht mit Pause: 06:00-16:00 mit 1h Pause = 9h Arbeit,
        # Ruhezeit bis Folgetag 01:00 = 9h → hard (Ruhezeit ist kalendarisch)
        frueh = _schicht(TAG, 6, 16)
        folge = _schicht(TAG + timedelta(days=1), 1, 9)
        r = pruefe_schicht(heute=HEUTE, datum=TAG + timedelta(days=1), schicht=folge,
                           vorherige_schicht=frueh)
        assert ("hard", "ArbZG §5") in _regeln(r, "ArbZG §5")


class TestArbZG6Nachtarbeit:
    def test_8h_nachtschicht_ist_ruhig(self):
        # 22:00-06:00 = 8h netto, 7h Nacht (>2h → Nachtschicht), 8h nicht > 8h
        r = pruefe_schicht(heute=HEUTE, datum=TAG, schicht=_schicht(TAG, 22, 6))
        assert not [e for e in r if "§6" in e.regel]

    def test_9h_nachtschicht_warnung(self):
        # 22:00-07:00 = 9h netto → >8h → warnung (Ausgleich nötig)
        r = pruefe_schicht(heute=HEUTE, datum=TAG, schicht=_schicht(TAG, 22, 7))
        assert ("warnung", "ArbZG §6") in _regeln(r, "ArbZG §6")

    def test_13h_nachtschicht_hard(self):
        # 20:00-09:00 = 13h netto → >10h → hard
        r = pruefe_schicht(heute=HEUTE, datum=TAG, schicht=_schicht(TAG, 20, 9))
        assert ("hard", "ArbZG §6") in _regeln(r, "ArbZG §6")

    def test_verlaengerte_tagschicht_kein_false_positive(self):
        # 05:00-14:00 = 9h netto, aber nur 1h Nacht (<2h → keine Nachtschicht)
        r = pruefe_schicht(heute=HEUTE, datum=TAG, schicht=_schicht(TAG, 5, 14))
        assert not [e for e in r if "§6" in e.regel]

    def test_pausen_senken_netto(self):
        # 20:00-09:00 (13h brutto) mit 3.5h Pause → 9.5h netto → nur warnung
        nacht = _schicht(TAG, 20, 9)
        pause = (_schicht(TAG, 22, 22)  # Platzhalter-Fenster
                 if False else (
                     datetime(TAG.year, TAG.month, TAG.day, 23, 30, tzinfo=TZ).astimezone(timezone.utc),
                     datetime(TAG.year, TAG.month, TAG.day + 1, 3, 0, tzinfo=TZ).astimezone(timezone.utc),
                 ))
        r = pruefe_schicht(heute=HEUTE, datum=TAG, schicht=nacht, pausen=[pause])
        ebenen = [e.ebene for e in r if "§6" in e.regel]
        assert ebenen == ["warnung"], ebenen


class TestTzBfG12Ankuendigung:
    def test_zwei_tage_vorlauf_warnung(self):
        r = pruefe_schicht(heute=HEUTE, datum=HEUTE + timedelta(days=2),
                           schicht=_schicht(HEUTE + timedelta(days=2), 6, 14))
        assert ("warnung", "TzBfG §12") in _regeln(r, "TzBfG §12")

    def test_vier_tage_genug(self):
        r = pruefe_schicht(heute=HEUTE, datum=HEUTE + timedelta(days=4),
                           schicht=_schicht(HEUTE + timedelta(days=4), 6, 14))
        assert not [e for e in r if "TzBfG" in e.regel]

    def test_sechs_tage_ruhig(self):
        r = pruefe_schicht(heute=HEUTE, datum=HEUTE + timedelta(days=6),
                           schicht=_schicht(HEUTE + timedelta(days=6), 6, 14))
        assert not [e for e in r if "TzBfG" in e.regel]


class TestGuardSammelVerhalten:
    def test_alle_relevanten_guards_gleichzeitig(self):
        # Nacht 22-06, Frueh am Folgetag 06-14 → §5 hard + TzBfG-Warnung
        # (Planung "heute" für TAG = 2 Tage Vorlauf)
        vorher = _schicht(TAG - timedelta(days=1), 22, 6)
        frueh = _schicht(TAG, 6, 14)
        r = pruefe_schicht(heute=HEUTE, datum=TAG, schicht=frueh,
                           vorherige_schicht=vorher)
        regeln = {e.regel for e in r}
        assert "ArbZG §5" in regeln and "TzBfG §12" in regeln
        assert any(e.ebene == "hard" for e in r)
