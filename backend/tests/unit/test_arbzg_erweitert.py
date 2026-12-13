"""
Unit-Tests fuer die erweiterte ArbZG-Compliance (app/services/arbzg_erweitert.py).

Deckt ab (Recalc-gebundener Bericht, WARN/HINWEIS — nie BLOCK):
- §3 Abs. 2: Ausgleichsdurchschnitt 6 Monate / 24 Wochen (Werktage-Nenner),
  Fenster-Grenzen, fehlende Recalc-Daten => Hinweis statt Fehler
- §6: Nachtschicht-Erkennung (>= 2h Anteil 23:00-06:00), 8h/24h, Durchschnitt
- §9: Sonn-/Feiertagsarbeit (Feiertage aus Tenant-Kalender)
- §11 Abs. 3: Ersatzruhetag 14 Tage (Sonntag) / 56 Tage (Feiertag)

Repo/DB gemockt wie in test_ist_abgleich.py / test_arbzg_service.py
(SimpleNamespace + AsyncMock, kein Postgres).
"""
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.services.arbzg_erweitert import ArbZGErweitertService

BERLIN = ZoneInfo("Europe/Berlin")
TENANT = uuid4()
USER = uuid4()

ACHT_H = 8 * 3600


def zeit_von_datum(tag: date, stunde: int, minute: int = 0) -> datetime:
    """Lokale Berlin-Zeit als UTC-Zeitstempel (wie in der DB gespeichert)."""
    return datetime(
        tag.year, tag.month, tag.day, stunde, minute, tzinfo=BERLIN
    ).astimezone(timezone.utc)


def zeile(
    tag: date,
    *,
    netto_sek: int = 0,
    saldierung: str = "arbeit",
    schicht=None,
    weitere=None,
):
    """arbeitstag-Zeilen-Stub; schicht = (start, ende) als UTC-datetimes."""
    return SimpleNamespace(
        tag=tag,
        schicht_start=schicht[0] if schicht else None,
        schicht_ende=schicht[1] if schicht else None,
        weitere_schichten=weitere,
        netto_gerundet_sek=netto_sek,
        saldierung_typ=saldierung,
    )


def alle_tage(von: date, bis: date):
    tage = []
    tag = von
    while tag <= bis:
        tage.append(tag)
        tag += timedelta(days=1)
    return tage


def werktage(von: date, bis: date):
    """Mo-Sa (gleicher Maßstab wie der Service, Test baut nur realistische Daten)."""
    return [t for t in alle_tage(von, bis) if t.weekday() != 6]


def service_mit_zeilen(zeilen, *, feiertage=None):
    """ArbZGErweitertService mit gemocktem tag_repo (filtert wie die DB)."""
    svc = ArbZGErweitertService(session=None)

    async def list_tage(*, tenant_id, user_id, von, bis):
        return sorted([z for z in zeilen if von <= z.tag <= bis], key=lambda z: z.tag)

    svc.tag_repo = SimpleNamespace(list_tage=AsyncMock(side_effect=list_tage))
    svc.soll = SimpleNamespace(
        lade_feiertage=AsyncMock(return_value=feiertage or set())
    )
    svc.audit = SimpleNamespace(log=AsyncMock())
    return svc


async def pruefe(svc, von, bis):
    return await svc.pruefe_zeitraum(
        tenant_id=TENANT, user_id=USER, von=von, bis=bis
    )


# === §3 Abs. 2: Ausgleichsdurchschnitt ===

async def test_para3_durchschnitt_8h_ok():
    """Werktags exakt 8h über das ganze Ausgleichsfenster => keine §3-Meldung."""
    bis = date(2026, 6, 28)
    zeilen = [
        zeile(t, netto_sek=ACHT_H) for t in werktage(date(2025, 12, 1), bis)
    ]
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=date(2026, 6, 1), bis=bis)
    assert not any("§3" in w for w in ergebnis["warnungen"])
    assert not any("§3" in h for h in ergebnis["hinweise"])


async def test_para3_durchschnitt_ueber_8h_beide_rahmen_warnt():
    """Werktags 9h über 6 Monate => 6-Monate- UND 24-Wochen-Rahmen verletzt."""
    bis = date(2026, 6, 28)
    zeilen = [
        zeile(t, netto_sek=9 * 3600) for t in werktage(date(2025, 12, 1), bis)
    ]
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=date(2026, 6, 1), bis=bis)
    assert any("§3" in w and "Durchschnitt" in w for w in ergebnis["warnungen"])


async def test_para3_nur_ein_rahmen_verletzt_nur_hinweis():
    """24-Wochen-Rahmen im Soll, 6-Monate-Rahmen darueber => Hinweis statt
    Warnung (Ausgleich im jeweils anderen Rahmen noch moeglich)."""
    bis = date(2026, 6, 28)
    beginn_24w = bis - timedelta(days=24 * 7 - 1)
    frueher = werktage(date(2025, 12, 28), beginn_24w - timedelta(days=1))
    aktuell = werktage(beginn_24w, bis)
    zeilen = (
        [zeile(t, netto_sek=10 * 3600) for t in frueher]          # Alt-Ueberstunden
        + [zeile(t, netto_sek=int(7.9 * 3600)) for t in aktuell]  # zuletzt im Soll
    )
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=date(2026, 6, 1), bis=bis)
    assert not any("§3" in w for w in ergebnis["warnungen"])
    assert any("§3" in h and "6_monate" in h for h in ergebnis["hinweise"])


async def test_para3_fenstergrenze_24_wochen_zaehlt_nicht_ausserhalb():
    """Zeile einen Tag VOR dem 24-Wochen-Fenster darf den Durchschnitt
    nicht anheben; Zeile auf dem Fensterrand zaehlt."""
    ref = date(2026, 6, 28)
    beginn_24w = ref - timedelta(days=24 * 7 - 1)
    basis = [zeile(t, netto_sek=ACHT_H) for t in werktage(beginn_24w, ref)]

    svc = service_mit_zeilen(basis)
    info = await svc.berechne_durchschnittsarbeitszeit(
        tenant_id=TENANT, user_id=USER, referenz_datum=ref, fenster="24_wochen"
    )
    assert info["durchschnitt_sek"] == pytest.approx(ACHT_H)
    assert info["werktage"] == 24 * 6  # 168 Tage => exakt 24 Sonntage

    # Fensterrand (beginn_24w, Montag) MIT Ueberstunden schlaegt durch
    mit_rand = [z for z in basis if z.tag != beginn_24w] + [
        zeile(beginn_24w, netto_sek=ACHT_H + 8 * 3600)
    ]
    info2 = await service_mit_zeilen(mit_rand).berechne_durchschnittsarbeitszeit(
        tenant_id=TENANT, user_id=USER, referenz_datum=ref, fenster="24_wochen"
    )
    assert info2["durchschnitt_sek"] > ACHT_H

    # Ein Tag VOR dem Fenster (Sonntag davor, 24h) zaehlt NICHT
    mit_ausserhalb = basis + [
        zeile(beginn_24w - timedelta(days=1), netto_sek=24 * 3600)
    ]
    info3 = await service_mit_zeilen(mit_ausserhalb).berechne_durchschnittsarbeitszeit(
        tenant_id=TENANT, user_id=USER, referenz_datum=ref, fenster="24_wochen"
    )
    assert info3["durchschnitt_sek"] == pytest.approx(ACHT_H)


async def test_para3_keine_recalc_daten_hinweis_statt_fehler():
    svc = service_mit_zeilen([])
    ergebnis = await pruefe(svc, von=date(2026, 6, 1), bis=date(2026, 6, 28))
    assert not any("§3" in w for w in ergebnis["warnungen"])
    assert any("§3" in h and "recalc" in h.lower() for h in ergebnis["hinweise"])


async def test_unbekanntes_fenster_wirft_valueerror():
    svc = service_mit_zeilen([])
    with pytest.raises(ValueError):
        await svc.berechne_durchschnittsarbeitszeit(
            tenant_id=TENANT, user_id=USER,
            referenz_datum=date(2026, 6, 28), fenster="2_wochen",
        )


# === §6: Nachtarbeit ===

async def test_para6_nachtschicht_ueber_8h_warnt():
    """22:00-06:45 = 7h Nachtanteil => Nachtschicht; 8.75h netto > 8h/24h."""
    bis = date(2026, 6, 28)
    tag = date(2026, 6, 23)  # Dienstag
    zeilen = [
        zeile(
            tag,
            netto_sek=int(8.75 * 3600),
            schicht=(zeit_von_datum(tag, 22), zeit_von_datum(tag + timedelta(days=1), 6, 45)),
        )
    ]
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=tag, bis=bis)
    assert any("§6" in w and "24 Stunden" in w for w in ergebnis["warnungen"])


async def test_para6_tagschicht_ueber_8h_keine_para6_meldung():
    """8.75h am Tag (08:00-16:45) ist kein §6-Fall — kein Nachtanteil."""
    tag = date(2026, 6, 23)
    zeilen = [
        zeile(
            tag,
            netto_sek=int(8.75 * 3600),
            schicht=(zeit_von_datum(tag, 8), zeit_von_datum(tag, 16, 45)),
        )
    ]
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=tag, bis=date(2026, 6, 28))
    assert not any("§6" in m for m in ergebnis["warnungen"] + ergebnis["hinweise"])


async def test_para6_kurzer_nachtanteil_keine_nachtschicht():
    """22:00-00:30 = nur 1.5h Nachtanteil (< 2h-Schwelle) => keine Pruefung."""
    tag = date(2026, 6, 23)
    zeilen = [
        zeile(
            tag,
            netto_sek=int(2.5 * 3600),
            schicht=(zeit_von_datum(tag, 22), zeit_von_datum(tag + timedelta(days=1), 0, 30)),
        )
    ]
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=tag, bis=date(2026, 6, 28))
    assert not any("§6" in m for m in ergebnis["warnungen"] + ergebnis["hinweise"])


async def test_para6_durchschnitt_ueber_8h_warnt():
    """4 Wochen Nachtschichten 22:00-06:30 (8.5h netto), jeden Tag
    => Durchschnitt je Werktag > 8h in beiden §6-Rahmen."""
    bis = date(2026, 6, 28)
    zeilen = []
    for t in alle_tage(bis - timedelta(days=27), bis):
        zeilen.append(
            zeile(
                t,
                netto_sek=int(8.5 * 3600),
                schicht=(zeit_von_datum(t, 22), zeit_von_datum(t + timedelta(days=1), 6, 30)),
            )
        )
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=bis - timedelta(days=27), bis=bis)
    assert any("§6" in w and "Durchschnitt" in w for w in ergebnis["warnungen"])


async def test_para6_nachtschichten_mit_8h_durchschnitt_ok():
    """Nachtschichten nur Mo-Sa mit exakt 8h netto => Durchschnitt 8h,
    keine §6-Meldung (auch keine taegliche, 8h ist nicht > 8h)."""
    bis = date(2026, 6, 28)
    zeilen = []
    for t in werktage(bis - timedelta(days=27), bis):
        zeilen.append(
            zeile(
                t,
                netto_sek=ACHT_H,
                schicht=(zeit_von_datum(t, 22), zeit_von_datum(t + timedelta(days=1), 6)),
            )
        )
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=bis - timedelta(days=27), bis=bis)
    assert not any("§6" in m for m in ergebnis["warnungen"] + ergebnis["hinweise"])


# === §9: Sonn-/Feiertagsarbeit ===

async def test_para9_sonntagsarbeit_warnt():
    sonntag = date(2026, 6, 28)  # Sonntag
    zeilen = [
        zeile(
            sonntag,
            netto_sek=6 * 3600,
            schicht=(zeit_von_datum(sonntag, 8), zeit_von_datum(sonntag, 14)),
        )
    ]
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=sonntag, bis=sonntag)
    assert any("§9" in w and "Sonntag" in w for w in ergebnis["warnungen"])


async def test_para9_feiertagsarbeit_warnt():
    feiertag = date(2026, 6, 26)  # Freitag, Tenant-Feiertag
    zeilen = [
        zeile(
            feiertag,
            netto_sek=6 * 3600,
            schicht=(zeit_von_datum(feiertag, 8), zeit_von_datum(feiertag, 14)),
        )
    ]
    svc = service_mit_zeilen(zeilen, feiertage={feiertag})
    ergebnis = await pruefe(svc, von=feiertag, bis=date(2026, 6, 28))
    assert any("§9" in w and "Feiertag" in w for w in ergebnis["warnungen"])


async def test_para9_samstag_keine_meldung():
    samstag = date(2026, 6, 27)
    zeilen = [
        zeile(
            samstag,
            netto_sek=6 * 3600,
            schicht=(zeit_von_datum(samstag, 8), zeit_von_datum(samstag, 14)),
        )
    ]
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=samstag, bis=samstag)
    assert not any("§9" in m for m in ergebnis["warnungen"] + ergebnis["hinweise"])


# === §11 Abs. 3: Ersatzruhetag ===

def _fulltime_zeilen(von: date, bis: date, freie_tage=()):
    """8h-Arbeitstage 08-16 Uhr; freie_tage bekommen saldierung=frei, netto 0."""
    zeilen = []
    for t in alle_tage(von, bis):
        if t in freie_tage:
            zeilen.append(zeile(t, netto_sek=0, saldierung="frei"))
        else:
            zeilen.append(
                zeile(
                    t,
                    netto_sek=ACHT_H,
                    schicht=(zeit_von_datum(t, 8), zeit_von_datum(t, 16)),
                )
            )
    return zeilen


async def test_para11_ersatzruhetag_sonntag_vorhanden():
    """Sonntagsarbeit mit einem freien Tag in den Folgetagen => keine §11-Meldung."""
    sonntag = date(2026, 6, 21)
    zeilen = [
        zeile(
            sonntag,
            netto_sek=6 * 3600,
            schicht=(zeit_von_datum(sonntag, 8), zeit_von_datum(sonntag, 14)),
        )
    ] + _fulltime_zeilen(date(2026, 6, 22), date(2026, 7, 4), freie_tage={date(2026, 6, 25)})
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=sonntag, bis=date(2026, 7, 4))
    assert not any("§11" in w for w in ergebnis["warnungen"])


async def test_para11_ersatzruhetag_sonntag_fehlt():
    """Sonntagsarbeit ohne einzigen freien Tag binnen 14 Tagen => §11-Warnung."""
    sonntag = date(2026, 6, 21)
    zeilen = [
        zeile(
            sonntag,
            netto_sek=6 * 3600,
            schicht=(zeit_von_datum(sonntag, 8), zeit_von_datum(sonntag, 14)),
        )
    ] + _fulltime_zeilen(date(2026, 6, 22), date(2026, 7, 5))
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=sonntag, bis=date(2026, 7, 5))
    assert any(
        "§11" in w and "2026-06-21" in w for w in ergebnis["warnungen"]
    )


async def test_para11_ersatzruhetag_feiertag_8_wochen():
    """Feiertagsarbeit ohne freien Tag binnen 8 Wochen (56 Tage) => §11-Warnung."""
    feiertag = date(2026, 6, 3)  # Mittwoch, Tenant-Feiertag
    zeilen = [
        zeile(
            feiertag,
            netto_sek=6 * 3600,
            schicht=(zeit_von_datum(feiertag, 8), zeit_von_datum(feiertag, 14)),
        )
    ] + _fulltime_zeilen(date(2026, 6, 4), date(2026, 7, 29))
    svc = service_mit_zeilen(zeilen, feiertage={feiertag})
    ergebnis = await pruefe(svc, von=date(2026, 6, 1), bis=date(2026, 6, 28))
    treffer = [w for w in ergebnis["warnungen"] if "§11" in w and "2026-06-03" in w]
    assert treffer and "56" in treffer[0]


async def test_para11_fenster_reicht_ueber_datenstand_hinweis():
    """Sonntagsarbeit am letzten Datenstand: Fristfenster liegt in der
    Zukunft => Hinweis (noch offen), keine Warnung."""
    sonntag = date(2026, 6, 28)
    zeilen = [
        zeile(
            sonntag,
            netto_sek=6 * 3600,
            schicht=(zeit_von_datum(sonntag, 8), zeit_von_datum(sonntag, 14)),
        )
    ]
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=sonntag, bis=sonntag)
    assert not any("§11" in w for w in ergebnis["warnungen"])
    assert any("§11" in h for h in ergebnis["hinweise"])


# === Audit / Sauberkeit ===

async def test_befunde_werden_auditiert():
    sonntag = date(2026, 6, 28)
    zeilen = [
        zeile(
            sonntag,
            netto_sek=6 * 3600,
            schicht=(zeit_von_datum(sonntag, 8), zeit_von_datum(sonntag, 14)),
        )
    ]
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=sonntag, bis=sonntag)
    assert ergebnis["warnungen"]
    svc.audit.log.assert_awaited_once()
    kwargs = svc.audit.log.await_args.kwargs
    assert kwargs["aktion"] == "compliance_warning"
    assert kwargs["entitaet_typ"] == "arbeitstag"
    assert kwargs["neuer_wert"]["kontext"] == "arbzg_erweitert_zeitraum"


async def test_sauberer_bestand_kein_audit():
    """Werktags (Mo-Sa) 8h, alles im Rahmen => leere Listen, kein Audit."""
    von, bis = date(2026, 6, 1), date(2026, 6, 27)
    zeilen = [
        zeile(
            t,
            netto_sek=ACHT_H,
            schicht=(zeit_von_datum(t, 8), zeit_von_datum(t, 16)),
        )
        for t in werktage(von, bis)
    ]
    svc = service_mit_zeilen(zeilen)
    ergebnis = await pruefe(svc, von=von, bis=bis)
    assert ergebnis == {"warnungen": [], "hinweise": []}
    svc.audit.log.assert_not_awaited()


async def test_vor_bis_validierung():
    svc = service_mit_zeilen([])
    with pytest.raises(ValueError):
        await pruefe(svc, von=date(2026, 6, 2), bis=date(2026, 6, 1))
