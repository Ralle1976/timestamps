"""
Unit-Tests fuer die ArbZG-Compliance-Engine (app/services/arbzg_service.py).

Deckt die P0-Fixes ab:
- §5 blockiert NUR Arbeitsaufnahme (kommen/dienstgang/pause_ende nach einem
  Schichtende), nie gehen/Pause starten; in offener Schicht nie (#38)
- pause_ende ist weder Schichtende noch Schichtbeginn
- §3 Tagesarbeitszeit wird NETTO (ohne Pausen) gerechnet
- Tagesgrenze in Ortszeit (Europe/Berlin), nicht UTC
- §4 Schwellen: MEHR ALS 6h/9h (nicht >=)
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.services.arbzg_service import ArbZGService, ArbZGViolation, letztes_schichtende

BERLIN = ZoneInfo("Europe/Berlin")
TENANT = uuid4()
USER = uuid4()


def zeit(jahr, monat, tag, stunde, minute=0):
    """Lokale Berlin-Zeit als UTC-Zeitstempel (wie in der DB gespeichert)."""
    return datetime(jahr, monat, tag, stunde, minute, tzinfo=BERLIN).astimezone(
        timezone.utc
    )


def eintrag(typ, ts):
    return SimpleNamespace(typ=typ, timestamp=ts)


def service_mit_eintraegen(eintraege):
    """ArbZGService mit gemocktem Repo, das Zeitfenster, Typen und Limit wie die DB filtert."""
    svc = ArbZGService(session=None)
    svc.audit = SimpleNamespace(log=AsyncMock())

    async def list_for_user(*, tenant_id, user_id, von_datum=None, bis_datum=None,
                            typ=None, typen=None, limit=50, **kwargs):
        gefiltert = [
            e for e in eintraege
            if (von_datum is None or e.timestamp >= von_datum)
            and (bis_datum is None or e.timestamp <= bis_datum)
            and (typ is None or e.typ == typ)
            and (typen is None or e.typ in typen)
        ]
        return sorted(gefiltert, key=lambda e: e.timestamp, reverse=True)[:limit]

    svc.repo = SimpleNamespace(list_for_user=AsyncMock(side_effect=list_for_user))
    return svc


async def validate(svc, typ, clock_time):
    return await svc.validate_clock_in(
        tenant_id=TENANT, user_id=USER, clock_time=clock_time, typ=typ
    )


# === §5 Ruhezeit ===

async def test_gehen_nach_pause_wird_nicht_blockiert():
    """Regression: pause_ende galt als Schichtende -> 422 beim Ausstempeln."""
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 6)),
        eintrag("pause_start", zeit(2026, 1, 12, 12)),
        eintrag("pause_ende", zeit(2026, 1, 12, 12, 30)),
    ])
    warnings = await validate(svc, "gehen", zeit(2026, 1, 12, 16))
    assert isinstance(warnings, list)


async def test_pause_start_wird_nie_blockiert():
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 6)),
        eintrag("gehen", zeit(2026, 1, 12, 16)),
    ])
    # Nur 1h nach Schichtende: Pause starten ist keine Arbeitsaufnahme
    await validate(svc, "pause_start", zeit(2026, 1, 12, 17))


@pytest.mark.parametrize(
    "aelteste_zuerst, schichtende_typ",
    [
        ([], None),
        (["kommen"], None),
        (["gehen"], "gehen"),
        (["gehen", "pause_start"], "gehen"),  # #38: Pause nach Feierabend
        (["gehen", "pause_start", "pause_ende"], "gehen"),  # Altlast aus der Luecke
        (["kommen", "pause_start", "gehen", "pause_ende"], "gehen"),  # Automatik-Pause
        (["gehen", "kommen", "pause_start"], None),  # offene Schicht, auch in Pause
        (["gehen", "dienstgang"], None),  # auf Montage
    ],
)
def test_letztes_schichtende(aelteste_zuerst, schichtende_typ):
    base = datetime(2026, 1, 12, 18, tzinfo=timezone.utc)
    eintraege = [
        eintrag(typ, base + timedelta(minutes=30 * i))
        for i, typ in enumerate(aelteste_zuerst)
    ]
    # list_for_user liefert neueste zuerst
    assert letztes_schichtende(reversed(eintraege)) == next(
        (e.timestamp for e in reversed(eintraege) if e.typ == schichtende_typ), None
    )


@pytest.mark.parametrize("typ", ["kommen", "dienstgang", "pause_ende"])
async def test_arbeitsaufnahme_nach_gehen_vor_11h_blockiert(typ):
    """Regression #38: Gehen -> Pause starten -> Pause beenden umging die Ruhezeit."""
    svc = service_mit_eintraegen([
        eintrag("gehen", zeit(2026, 1, 12, 18)),
        eintrag("pause_start", zeit(2026, 1, 12, 19)),
    ])
    with pytest.raises(ArbZGViolation) as exc:
        await validate(svc, typ, zeit(2026, 1, 13, 3))
    assert exc.value.regel == "ArbZG_5_Ruhezeit"
    # Ab 05:00 (11 h nach Schichtende) ist die Arbeitsaufnahme wieder frei
    await validate(svc, typ, zeit(2026, 1, 13, 5))


@pytest.mark.parametrize(
    "eintraege",
    [
        # Altlast aus der Luecke: die Pause wurde nach dem Gehen beendet
        [
            eintrag("gehen", zeit(2026, 1, 12, 18)),
            eintrag("pause_start", zeit(2026, 1, 12, 19)),
            eintrag("pause_ende", zeit(2026, 1, 12, 19, 30)),
        ],
        # automatisch ergaenzte Pause, gerundet hinter das Schichtende
        [
            eintrag("kommen", zeit(2026, 1, 12, 8)),
            eintrag("pause_start", zeit(2026, 1, 12, 12)),
            eintrag("gehen", zeit(2026, 1, 12, 17, 3)),
            eintrag("pause_ende", zeit(2026, 1, 12, 17, 5)),
        ],
    ],
    ids=["altlast-pause-nach-gehen", "automatik-pause-nach-gehen"],
)
async def test_pause_nach_gehen_bleibt_ruhezeit(eintraege):
    """Ein pause_ende nach dem Gehen beginnt keine Schicht: §5 zaehlt ab dem Gehen."""
    svc = service_mit_eintraegen(eintraege)
    with pytest.raises(ArbZGViolation) as exc:
        await validate(svc, "kommen", zeit(2026, 1, 12, 22))
    assert exc.value.regel == "ArbZG_5_Ruhezeit"
    # Ausstempeln bleibt immer moeglich
    await validate(svc, "gehen", zeit(2026, 1, 12, 22))


async def test_pausen_stempel_verdecken_gehen_nicht():
    """Regression: Das Gate liest begrenzt viele Zeilen. Mehr Pausen-Stempel
    nach dem Gehen als Zeilen im Abfragefenster durften das Gehen nicht
    verdecken."""
    gehen = zeit(2026, 1, 12, 18)
    svc = service_mit_eintraegen([
        eintrag("gehen", gehen),
        *[eintrag("pause_start", gehen + timedelta(minutes=i)) for i in range(1, 102)],
    ])
    with pytest.raises(ArbZGViolation) as exc:
        await validate(svc, "kommen", zeit(2026, 1, 12, 22))
    assert exc.value.regel == "ArbZG_5_Ruhezeit"


@pytest.mark.parametrize("neuestester", ["gehen", "kommen"])
async def test_gleichzeitiges_gehen_ist_schichtende(neuestester):
    """Gleichzeitige Eintraege kommen in zufaelliger Reihenfolge (UUID): In
    beiden Faellen endet die Schicht in diesem Augenblick."""
    gehen = zeit(2026, 1, 12, 20)
    zweiter = "kommen" if neuestester == "gehen" else "gehen"
    svc = service_mit_eintraegen([eintrag(neuestester, gehen), eintrag(zweiter, gehen)])
    with pytest.raises(ArbZGViolation) as exc:
        await validate(svc, "dienstgang", zeit(2026, 1, 13, 2))
    assert exc.value.regel == "ArbZG_5_Ruhezeit"


@pytest.mark.parametrize("typ", ["kommen", "dienstgang", "pause_ende"])
async def test_arbeitsaufnahme_in_offener_schicht_ok(typ):
    """Innerhalb einer laufenden Schicht ist keine Arbeitsaufnahme ein neuer
    Schichtbeginn - auch wenn die Schicht (per Korrektur) weniger als 11 h
    nach dem letzten Gehen begann."""
    svc = service_mit_eintraegen([
        eintrag("gehen", zeit(2026, 1, 12, 22)),
        eintrag("kommen", zeit(2026, 1, 13, 6)),
        eintrag("pause_start", zeit(2026, 1, 13, 6, 30)),
    ])
    await validate(svc, typ, zeit(2026, 1, 13, 7))


async def test_kommen_vor_11h_ruhezeit_blockiert():
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 6)),
        eintrag("gehen", zeit(2026, 1, 12, 16)),
    ])
    with pytest.raises(ArbZGViolation) as exc:
        await validate(svc, "kommen", zeit(2026, 1, 12, 20))
    assert exc.value.regel == "ArbZG_5_Ruhezeit"


async def test_ruhezeit_nennt_uhrzeit():
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 6)),
        eintrag("gehen", zeit(2026, 1, 12, 16)),
    ])
    with pytest.raises(ArbZGViolation) as exc:
        await validate(svc, "kommen", zeit(2026, 1, 12, 20))
    # Schichtende 16:00 Uhr + 11 h, in Ortszeit statt als Minutenzahl
    assert "am 13.01.2026 um 03:00 Uhr" in str(exc.value)


async def test_dienstgang_zaehlt_als_arbeitsaufnahme():
    svc = service_mit_eintraegen([
        eintrag("gehen", zeit(2026, 1, 12, 16)),
    ])
    with pytest.raises(ArbZGViolation):
        await validate(svc, "dienstgang", zeit(2026, 1, 12, 20))


async def test_kommen_am_folgetag_nach_pause_ok():
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 6)),
        eintrag("pause_start", zeit(2026, 1, 12, 12)),
        eintrag("pause_ende", zeit(2026, 1, 12, 12, 30)),
        eintrag("gehen", zeit(2026, 1, 12, 16)),
    ])
    warnings = await validate(svc, "kommen", zeit(2026, 1, 13, 6))
    assert not any("§5" in w for w in warnings)


async def test_offene_schicht_loest_keine_ruhezeit_pruefung_aus():
    """pause_ende ohne gehen = offene Schicht, kein abgeschlossenes Ende."""
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 6)),
        eintrag("pause_start", zeit(2026, 1, 12, 12)),
        eintrag("pause_ende", zeit(2026, 1, 12, 12, 30)),
    ])
    await validate(svc, "kommen", zeit(2026, 1, 12, 13))


# === §3 Netto-Tagesarbeitszeit ===

async def test_tagesarbeitszeit_ist_netto_ohne_pausen():
    """08-17 mit 60min Pause = 8h netto -> keine §3-Warnung (brutto waeren 9h)."""
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("pause_start", zeit(2026, 1, 12, 12)),
        eintrag("pause_ende", zeit(2026, 1, 12, 13)),
        eintrag("gehen", zeit(2026, 1, 12, 17)),
    ])
    warnings = await validate(svc, "gehen", zeit(2026, 1, 12, 17))
    assert warnings == []


async def test_ueberschreitung_netto_warnt():
    """08-17 mit nur 15min Pause = 8.75h netto -> §3 + §4 Warnung."""
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("pause_start", zeit(2026, 1, 12, 12)),
        eintrag("pause_ende", zeit(2026, 1, 12, 12, 15)),
        eintrag("gehen", zeit(2026, 1, 12, 17)),
    ])
    warnings = await validate(svc, "gehen", zeit(2026, 1, 12, 17))
    assert any("§3" in w for w in warnings)
    assert any("§4" in w for w in warnings)


async def test_offene_pause_stoppt_arbeitszeit():
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("pause_start", zeit(2026, 1, 12, 12)),
    ])
    sek = await svc._berechne_tagesarbeitszeit(
        tenant_id=TENANT, user_id=USER, referenz_zeit=zeit(2026, 1, 12, 12, 30)
    )
    assert sek == 4 * 3600  # 08-12, nicht 08-12:30


# === §4 Schwellen (mehr als 6h/9h) ===

async def test_exakt_6h_keine_pausenpflicht():
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("gehen", zeit(2026, 1, 12, 14)),
    ])
    warnings = await validate(svc, "gehen", zeit(2026, 1, 12, 14))
    assert warnings == []


async def test_mehr_als_6h_verlangt_30min_pause():
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("gehen", zeit(2026, 1, 12, 14, 30)),
    ])
    warnings = await validate(svc, "gehen", zeit(2026, 1, 12, 14, 30))
    assert any("§4" in w and "30" in w for w in warnings)


# === Lokale Tagesgrenze ===

async def test_tagesgrenze_ortszeit_nicht_utc():
    """Fruehschicht 00:15 MEZ (= 23:15 UTC Vortag) darf nicht die 8h des
    Vortags mitzaehlen (UTC-Mitternacht waere 01:00 MEZ)."""
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 9, 8)),
        eintrag("gehen", zeit(2026, 1, 9, 16)),
        eintrag("kommen", zeit(2026, 1, 10, 0, 15)),
    ])
    sek = await svc._berechne_tagesarbeitszeit(
        tenant_id=TENANT, user_id=USER, referenz_zeit=zeit(2026, 1, 10, 0, 45)
    )
    assert sek == 30 * 60  # nur die offene Fruehschicht, nicht 8.5h


async def test_warnungen_werden_auditiert():
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("gehen", zeit(2026, 1, 12, 18)),  # 10h ohne Pause
    ])
    warnings = await validate(svc, "gehen", zeit(2026, 1, 12, 18))
    assert warnings
    svc.audit.log.assert_awaited_once()
    kwargs = svc.audit.log.await_args.kwargs
    assert kwargs["aktion"] == "compliance_warning"


# === Nachtschicht: das 'kommen' liegt am Vortag ===

async def test_nachtschicht_gehoert_zum_starttag():
    """Nachtschicht 22:00-06:00 gehoert zum Start-Tag (12.01) - so
    aggregiert es auch der Ist-Abgleich (arbeitstag). Am Folgetag darf sie
    nicht noch einmal gezaehlt werden."""
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 22)),
        eintrag("gehen", zeit(2026, 1, 13, 6)),
    ])
    am_starttag = await svc._berechne_tagesarbeitszeit(
        tenant_id=TENANT, user_id=USER, referenz_zeit=zeit(2026, 1, 12, 22, 5)
    )
    assert am_starttag == 5 * 60  # offene Schicht 22:00->22:05

    am_folgenden_tag = await svc._berechne_tagesarbeitszeit(
        tenant_id=TENANT, user_id=USER, referenz_zeit=zeit(2026, 1, 13, 6, 30)
    )
    assert am_folgenden_tag == 0.0


async def test_zweite_schicht_am_folgenden_tag_wird_gezaehlt():
    """Nach der Nachtschicht noch eine Schicht am Folgetag: deren 9h zaehlen."""
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 22)),
        eintrag("gehen", zeit(2026, 1, 13, 6)),
        eintrag("kommen", zeit(2026, 1, 13, 8)),
        eintrag("gehen", zeit(2026, 1, 13, 17)),
    ])
    sek = await svc._berechne_tagesarbeitszeit(
        tenant_id=TENANT, user_id=USER, referenz_zeit=zeit(2026, 1, 13, 17)
    )
    assert sek == 9 * 3600


# === Pausen werden auf das Schichtfenster geclippt ===

async def test_pause_vor_schichtbeginn_wird_nur_anteilig_abgezogen():
    """Regression: die Pause 07:45-08:15 wurde voll abgezogen, obwohl die
    Schicht erst um 08:00 beginnt - die Arbeitszeit war dadurch zu kurz."""
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("pause_start", zeit(2026, 1, 12, 7, 45)),
        eintrag("pause_ende", zeit(2026, 1, 12, 8, 15)),
        eintrag("gehen", zeit(2026, 1, 12, 17)),
    ])
    sek = await svc._berechne_tagesarbeitszeit(
        tenant_id=TENANT, user_id=USER, referenz_zeit=zeit(2026, 1, 12, 17)
    )
    assert sek == 8.75 * 3600  # 9h brutto minus 15min Pause in der Schicht


async def test_pause_nach_schichtende_wird_nur_anteilig_abgezogen():
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("pause_start", zeit(2026, 1, 12, 15, 45)),
        eintrag("pause_ende", zeit(2026, 1, 12, 16, 30)),
        eintrag("gehen", zeit(2026, 1, 12, 16)),
    ])
    sek = await svc._berechne_tagesarbeitszeit(
        tenant_id=TENANT, user_id=USER, referenz_zeit=zeit(2026, 1, 12, 16)
    )
    assert sek == 7.75 * 3600  # 8h brutto minus 15min Pause in der Schicht


async def test_pausezeit_heute_ist_auf_die_schicht_geclippt():
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("pause_start", zeit(2026, 1, 12, 15, 45)),
        eintrag("pause_ende", zeit(2026, 1, 12, 16, 30)),
        eintrag("gehen", zeit(2026, 1, 12, 16)),
    ])
    sek = await svc._berechne_pausenzeit_heute(
        tenant_id=TENANT, user_id=USER, referenz_zeit=zeit(2026, 1, 12, 16)
    )
    assert sek == 15 * 60  # nur der Anteil in der Schicht
