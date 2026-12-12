"""
Unit-Tests fuer D6: Export-Zeilen aus dem Arbeitstag-Aggregat.

ExportGenerators._tag_rows baut EINE Zeile pro (Mitarbeiter, lokalem Tag)
statt pro Stempel-Event; Beginn/Ende/Pausen/Gesamt kommen aus arbeitstag,
mit Fallback auf die Event-Paarung, wenn kein Aggregat existiert (BP-001).
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.services.export_generators import ExportGenerators

BERLIN = ZoneInfo("Europe/Berlin")
USER = uuid4()


def zeit(jahr, monat, tag, stunde, minute=0):
    return datetime(jahr, monat, tag, stunde, minute, tzinfo=BERLIN).astimezone(
        timezone.utc
    )


def eintrag(typ, ts):
    return SimpleNamespace(typ=typ, timestamp=ts, user_id=USER)


def mitarbeiter():
    return SimpleNamespace(id=USER, name="Max Mustermann", sv_nummer="123")


def arbeitstag_fuer(tag, *, start, ende, pausen_sek, netto_gerundet_sek):
    return SimpleNamespace(
        user_id=USER, tag=tag, schicht_start=start, schicht_ende=ende,
        pausen_sek=pausen_sek, netto_gerundet_sek=netto_gerundet_sek,
    )


# === Zeile aus arbeitstag-Aggregat (D6 Hauptpfad) ===

async def test_tag_zeile_aus_arbeitstag_aggregat():
    gen = ExportGenerators(db=None)
    tag = zeit(2026, 1, 12, 8).astimezone(BERLIN).date()
    aggregate = {
        (USER, tag): arbeitstag_fuer(
            tag,
            start=zeit(2026, 1, 12, 8),
            ende=zeit(2026, 1, 12, 17),
            pausen_sek=3600,
            netto_gerundet_sek=8 * 3600,
        )
    }
    zeilen = gen._tag_rows([], aggregate, {USER: mitarbeiter()})
    assert len(zeilen) == 1
    zeile, ma, erster = zeilen[0]
    assert zeile["datum"] == tag.isoformat()
    assert zeile["arbeitsbeginn"] == zeit(2026, 1, 12, 8).isoformat()
    assert zeile["arbeitsende"] == zeit(2026, 1, 12, 17).isoformat()
    assert zeile["pausen"] == "1:00:00"
    assert zeile["gesamt_arbeitszeit"] == "8:00:00"
    assert zeile["mitarbeiter_name"] == "Max Mustermann"
    assert ma.sv_nummer == "123"
    assert erster is None  # keine Events, nur Aggregat


# === Fallback: kein Aggregat, Paarung aus Event-Rohdaten ===

async def test_tag_zeile_fallback_aus_events():
    gen = ExportGenerators(db=None)
    events = [
        (eintrag("kommen", zeit(2026, 1, 12, 8)), mitarbeiter()),
        (eintrag("pause_start", zeit(2026, 1, 12, 12)), mitarbeiter()),
        (eintrag("pause_ende", zeit(2026, 1, 12, 12, 30)), mitarbeiter()),
        (eintrag("gehen", zeit(2026, 1, 12, 16)), mitarbeiter()),
    ]
    zeilen = gen._tag_rows(events, {}, {USER: mitarbeiter()})
    assert len(zeilen) == 1  # EINE Zeile pro Tag, nicht vier Event-Zeilen
    zeile, _, erster = zeilen[0]
    assert zeile["arbeitsbeginn"] == zeit(2026, 1, 12, 8).isoformat()
    assert zeile["arbeitsende"] == zeit(2026, 1, 12, 16).isoformat()
    assert zeile["pausen"] == "0:30:00"
    assert zeile["gesamt_arbeitszeit"] == "7:30:00"
    assert erster is not None  # erstes Event für Anreicherung vorhanden


# === Nachtschicht: gehen nach Mitternacht bleibt beim Start-Tag ===

async def test_nachtschicht_bleibt_beim_start_tag():
    gen = ExportGenerators(db=None)
    events = [
        (eintrag("kommen", zeit(2026, 1, 13, 22)), mitarbeiter()),
        (eintrag("gehen", zeit(2026, 1, 14, 6)), mitarbeiter()),
    ]
    zeilen = gen._tag_rows(events, {}, {USER: mitarbeiter()})
    assert len(zeilen) == 1
    zeile, _, _ = zeilen[0]
    assert zeile["datum"] == "2026-01-13"
    assert zeile["gesamt_arbeitszeit"] == "8:00:00"


# === Leerer Zeitraum => keine Zeilen ===

async def test_keine_daten_keine_zeilen():
    gen = ExportGenerators(db=None)
    assert gen._tag_rows([], {}, {}) == []


# === Zeitraum-Guard: geweitetes Event-Fenster erzeugt keine Fremd-Tage ===

async def test_zeitraum_guard_filtert_tage_ausserhalb():
    from datetime import date as date_cls

    gen = ExportGenerators(db=None)
    events = [
        (eintrag("kommen", zeit(2026, 1, 12, 8)), mitarbeiter()),
        (eintrag("gehen", zeit(2026, 1, 12, 16)), mitarbeiter()),
        (eintrag("kommen", zeit(2026, 1, 15, 8)), mitarbeiter()),
        (eintrag("gehen", zeit(2026, 1, 15, 16)), mitarbeiter()),
    ]
    zeilen = gen._tag_rows(
        events, {}, {USER: mitarbeiter()},
        von_tag=date_cls(2026, 1, 13), bis_tag=date_cls(2026, 1, 14),
    )
    assert zeilen == []  # beide Event-Tage liegen außerhalb des Guards
