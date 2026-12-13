"""
Unit-Tests fuer den Ist-Abgleich (D1) — app/services/ist_abgleich_service.py.

Deckt die W3-Testfaelle ab: Tag-Paarung kommen/gehen (FIFO), Nachtschicht
dem Start-Tag zugeordnet, offene Schicht, Anomalien, Pausen-Clip, Feiertag,
Rundung, lokale Tagesgrenze (Europe/Berlin), Idempotenz, Audit je Recalc.
Repo/DB gemockt wie in test_arbzg_service.py (AsyncMock, kein Postgres).
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.services.ist_abgleich_service import (
    IstAbgleichService,
    lokales_datum,
    paare_schichten,
)
from app.utils.rundung import RundungsTyp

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


def kalender():
    """Mo-Fr, 40h/Woche => tages_soll 8.00h."""
    return SimpleNamespace(
        arbeitstage_liste=["mo", "di", "mi", "do", "fr"],
        soll_wochenstunden=Decimal("40.00"),
        tages_soll=Decimal("8.00"),
    )


def service_mit_eintraegen(
    eintraege, *, feiertage=None, abwesenheiten=None, rundung=RundungsTyp.KEINE,
    zettel_summen=None,
):
    svc = IstAbgleichService(session=None)

    async def list_for_user(*, tenant_id, user_id, von_datum=None,
                            bis_datum=None, limit=500, **kwargs):
        gefiltert = [
            e for e in eintraege
            if (von_datum is None or e.timestamp >= von_datum)
            and (bis_datum is None or e.timestamp <= bis_datum)
        ]
        return sorted(gefiltert, key=lambda e: e.timestamp)

    svc.zeit_repo = SimpleNamespace(list_for_user=AsyncMock(side_effect=list_for_user))
    svc.soll = SimpleNamespace(
        lade_kalender=AsyncMock(return_value=kalender()),
        lade_feiertage=AsyncMock(return_value=feiertage or set()),
    )
    svc.antrag_repo = SimpleNamespace(
        list_abwesenheiten=AsyncMock(return_value=abwesenheiten or [])
    )
    svc.tag_repo = SimpleNamespace(
        upsert_tag=AsyncMock(),
        aggregate_monat=AsyncMock(return_value={
            "soll_stunden": Decimal("0.00"),
            "ist_stunden": Decimal("0.00"),
            "urlaub_stunden": Decimal("0.00"),
            "krank_stunden": Decimal("0.00"),
            "tage": 0,
        }),
        upsert_konto=AsyncMock(),
    )
    svc.audit = SimpleNamespace(log=AsyncMock())
    # MS 13: approved time sheets are a second source of the recalc
    svc.zettel_repo = SimpleNamespace(
        freigegebene_tagesummen=AsyncMock(return_value=zettel_summen or {})
    )
    svc._lade_rundung = AsyncMock(return_value=rundung)
    return svc


async def recalc_tag(svc, tag):
    return await svc.recalc_bereich(
        tenant_id=TENANT, user_id=USER, von=tag, bis=tag, grund="unit-test"
    )


def upsert_werte(svc, tag):
    """Die werte des upsert_tag-Aufrufs fuer den gegebenen Tag."""
    for call in svc.tag_repo.upsert_tag.await_args_list:
        if call.kwargs["tag"] == tag:
            return call.kwargs["werte"]
    raise AssertionError(f"kein upsert fuer {tag}")


# === W3: Ein Paar 8-17 mit 60min Pause => 8h netto ===

async def test_ein_paar_mit_pause():
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("pause_start", zeit(2026, 1, 12, 12)),
        eintrag("pause_ende", zeit(2026, 1, 12, 13)),
        eintrag("gehen", zeit(2026, 1, 12, 17)),
    ])
    await recalc_tag(svc, date(2026, 1, 12))  # Montag
    w = upsert_werte(svc, date(2026, 1, 12))
    assert w["brutto_sek"] == 9 * 3600
    assert w["pausen_sek"] == 3600
    assert w["netto_sek"] == 8 * 3600
    assert w["netto_gerundet_sek"] == 8 * 3600
    assert w["saldierung_typ"] == "arbeit"
    assert w["quelle"] == "stempel"
    assert w["schicht_start"] == zeit(2026, 1, 12, 8)
    assert w["schicht_ende"] == zeit(2026, 1, 12, 17)
    assert w["weitere_schichten"] is None
    assert w["anomalien"] is None


# === W3: Mehrfach-Paare (geteilte Schicht) ===

async def test_mehrfach_paare():
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("gehen", zeit(2026, 1, 12, 12)),
        eintrag("kommen", zeit(2026, 1, 12, 13)),
        eintrag("gehen", zeit(2026, 1, 12, 17)),
    ])
    await recalc_tag(svc, date(2026, 1, 12))
    w = upsert_werte(svc, date(2026, 1, 12))
    assert w["brutto_sek"] == 8 * 3600
    assert w["netto_sek"] == 8 * 3600
    assert w["schicht_start"] == zeit(2026, 1, 12, 8)
    assert w["schicht_ende"] == zeit(2026, 1, 12, 12)
    assert len(w["weitere_schichten"]) == 1
    assert w["weitere_schichten"][0]["start"] == zeit(2026, 1, 12, 13).isoformat()
    assert w["weitere_schichten"][0]["ende"] == zeit(2026, 1, 12, 17).isoformat()


# === W3: Nachtschicht 22->06 gehoert dem Start-Tag ===

async def test_nachtschicht_start_tag():
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 13, 22)),
        eintrag("gehen", zeit(2026, 1, 14, 6)),
    ])
    await recalc_tag(svc, date(2026, 1, 13))  # Dienstag = Schicht-Start-Tag
    w = upsert_werte(svc, date(2026, 1, 13))
    assert w["brutto_sek"] == 8 * 3600
    assert w["saldierung_typ"] == "arbeit"
    # Der Folgetag bekommt KEINE eigene Schicht aus dem gehen nach Mitternacht
    svc2 = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 13, 22)),
        eintrag("gehen", zeit(2026, 1, 14, 6)),
    ])
    await recalc_tag(svc2, date(2026, 1, 14))  # Mittwoch
    w2 = upsert_werte(svc2, date(2026, 1, 14))
    assert w2["schicht_start"] is None
    assert w2["brutto_sek"] == 0


# === W3: Offene Schicht => schicht_ende None, Dauer 0 ===

async def test_offene_schicht():
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 8)),
    ])
    await recalc_tag(svc, date(2026, 1, 12))
    w = upsert_werte(svc, date(2026, 1, 12))
    assert w["schicht_start"] == zeit(2026, 1, 12, 8)
    assert w["schicht_ende"] is None
    assert w["brutto_sek"] == 0
    assert w["netto_gerundet_sek"] == 0
    assert w["saldierung_typ"] == "arbeit"


# === W3: Fehlender Stempel => Anomalie ===

async def test_gehen_ohne_kommen_ist_anomalie():
    svc = service_mit_eintraegen([
        eintrag("gehen", zeit(2026, 1, 12, 16)),
    ])
    await recalc_tag(svc, date(2026, 1, 12))
    w = upsert_werte(svc, date(2026, 1, 12))
    assert w["schicht_start"] is None
    assert w["brutto_sek"] == 0
    assert any(a.startswith("gehen_ohne_kommen:") for a in w["anomalien"])


async def test_kommen_kommen_ist_anomalie():
    """Zweites kommen schliesst das erste als 'kommen ohne gehen' ab."""
    schichten, anomalien = paare_schichten([
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("kommen", zeit(2026, 1, 12, 10)),
        eintrag("gehen", zeit(2026, 1, 12, 16)),
    ])
    assert schichten == [(zeit(2026, 1, 12, 10), zeit(2026, 1, 12, 16))]
    assert any(a.startswith("kommen_ohne_gehen:") for a in anomalien)


# === W3: Pausen-Clip — Pause vor Schichtbeginn zaehlt nur teilweise ===

async def test_pause_vor_schichtbeginn_wird_geclippt():
    svc = service_mit_eintraegen([
        eintrag("pause_start", zeit(2026, 1, 12, 7, 30)),
        eintrag("pause_ende", zeit(2026, 1, 12, 8, 30)),
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("gehen", zeit(2026, 1, 12, 16)),
    ])
    await recalc_tag(svc, date(2026, 1, 12))
    w = upsert_werte(svc, date(2026, 1, 12))
    assert w["pausen_sek"] == 1800  # nur 08:00-08:30 zaehlt
    assert w["netto_sek"] == 7 * 3600 + 1800


async def test_offene_pause_stoppt_bis_schichtende():
    """pause_start ohne pause_ende: Pause laeuft bis zum Schichtende."""
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("pause_start", zeit(2026, 1, 12, 12)),
        eintrag("gehen", zeit(2026, 1, 12, 16)),
    ])
    await recalc_tag(svc, date(2026, 1, 12))
    w = upsert_werte(svc, date(2026, 1, 12))
    assert w["pausen_sek"] == 4 * 3600
    assert w["netto_sek"] == 4 * 3600


# === W3: Feiertag => saldierung feiertag, Soll 0 ===

async def test_feiertag_ohne_stempel():
    tag = date(2026, 1, 6)  # Dienstag
    svc = service_mit_eintraegen([], feiertage={tag})
    await recalc_tag(svc, tag)
    w = upsert_werte(svc, tag)
    assert w["saldierung_typ"] == "feiertag"
    assert w["soll_stunden"] == Decimal("0.00")
    assert w["brutto_sek"] == 0


async def test_arbeitstag_ohne_stempel_ist_frei_mit_soll():
    tag = date(2026, 1, 12)  # Montag, kein Feiertag, keine Events
    svc = service_mit_eintraegen([])
    await recalc_tag(svc, tag)
    w = upsert_werte(svc, tag)
    assert w["saldierung_typ"] == "frei"
    assert w["soll_stunden"] == Decimal("8.00")


async def test_krank_angezeigt_saldiert_krank():
    tag = date(2026, 1, 12)
    svc = service_mit_eintraegen([], abwesenheiten=[
        SimpleNamespace(typ="krank", status="angezeigt",
                        von_datum=tag, bis_datum=tag),
    ])
    await recalc_tag(svc, tag)
    w = upsert_werte(svc, tag)
    assert w["saldierung_typ"] == "krank"
    assert w["soll_stunden"] == Decimal("8.00")


async def test_urlaub_nur_genehmigt():
    tag = date(2026, 1, 12)
    svc = service_mit_eintraegen([], abwesenheiten=[
        SimpleNamespace(typ="urlaub", status="offen",
                        von_datum=tag, bis_datum=tag),
    ])
    await recalc_tag(svc, tag)
    assert upsert_werte(svc, tag)["saldierung_typ"] == "frei"

    svc2 = service_mit_eintraegen([], abwesenheiten=[
        SimpleNamespace(typ="urlaub", status="genehmigt",
                        von_datum=tag, bis_datum=tag),
    ])
    await recalc_tag(svc2, tag)
    assert upsert_werte(svc2, tag)["saldierung_typ"] == "urlaub"


# === W3: Rundung 7:58 => 8:00 (5_min) ===

async def test_rundung_758_auf_8h():
    svc = service_mit_eintraegen(
        [eintrag("kommen", zeit(2026, 1, 12, 8)),
         eintrag("gehen", zeit(2026, 1, 12, 15, 58))],
        rundung=RundungsTyp.FUENF_MIN,
    )
    await recalc_tag(svc, date(2026, 1, 12))
    w = upsert_werte(svc, date(2026, 1, 12))
    assert w["netto_sek"] == 7 * 3600 + 58 * 60
    assert w["netto_gerundet_sek"] == 8 * 3600
    assert w["rundung_typ"] == "5_min"


# === W3: Lokale Tagesgrenze 23:30 MEZ ===

async def test_tagesgrenze_2330_mez():
    """Schicht 23:30 MEZ -> 07:30 MEZ gehoert vollstaendig dem Start-Tag."""
    svc = service_mit_eintraegen([
        eintrag("kommen", zeit(2026, 1, 13, 23, 30)),
        eintrag("gehen", zeit(2026, 1, 14, 7, 30)),
    ])
    await recalc_tag(svc, date(2026, 1, 13))
    w = upsert_werte(svc, date(2026, 1, 13))
    assert w["brutto_sek"] == 8 * 3600
    # Lokales Datum des UTC-Zeitstempels 23:30 MEZ ist der 13., nicht der 12.
    assert lokales_datum(zeit(2026, 1, 13, 23, 30)) == date(2026, 1, 13)


# === W3: Idempotenz ===

async def test_recalc_idempotent():
    eintraege = [
        eintrag("kommen", zeit(2026, 1, 12, 8)),
        eintrag("pause_start", zeit(2026, 1, 12, 12)),
        eintrag("pause_ende", zeit(2026, 1, 12, 12, 30)),
        eintrag("gehen", zeit(2026, 1, 12, 17)),
    ]
    svc = service_mit_eintraegen(eintraege, rundung=RundungsTyp.FUENF_MIN)
    await recalc_tag(svc, date(2026, 1, 12))
    await recalc_tag(svc, date(2026, 1, 12))

    aufrufe = [c.kwargs["werte"] for c in svc.tag_repo.upsert_tag.await_args_list]
    assert len(aufrufe) == 2
    assert aufrufe[0] == aufrufe[1]
    assert svc.tag_repo.upsert_konto.await_count == 2


# === Audit je Recalc (in derselben Transaktion, mit grund) ===

async def test_audit_je_recalc():
    svc = service_mit_eintraegen([])
    ergebnis = await svc.recalc_bereich(
        tenant_id=TENANT, user_id=USER,
        von=date(2026, 1, 12), bis=date(2026, 1, 12),
        grund="Monatsabschluss",
    )
    assert ergebnis["tage"] == 1
    svc.audit.log.assert_awaited_once()
    kwargs = svc.audit.log.await_args.kwargs
    assert kwargs["aktion"] == "ist_abgleich_recalc"
    assert kwargs["entitaet_typ"] == "arbeitstag"
    assert kwargs["neuer_wert"]["grund"] == "Monatsabschluss"
    assert kwargs["neuer_wert"]["tage"] == 1


# === Per-Tenant-Rundung: Fallback auf globales Setting ===

async def test_rundung_fallback_auf_globales_setting():
    from app.core.config import settings as app_settings

    svc = IstAbgleichService(session=None)
    svc.session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=lambda: None))
    )
    rundung = await svc._lade_rundung(TENANT)
    assert rundung == RundungsTyp(app_settings.DEFAULT_RUNDUNG)


# === MS 13: freigegebener Stundenzettel als zweite Quelle ===

async def test_stundenzettel_tag_wird_manueller_arbeitstag():
    """Ein Tag ohne Stempel, aber mit freigegebenen Stunden, traegt die
    Netto-Stunden des Bogens - ohne erfundene Uhrzeiten."""
    svc = service_mit_eintraegen([], zettel_summen={date(2026, 1, 12): 7 * 3600 + 1800})
    await recalc_tag(svc, date(2026, 1, 12))
    w = upsert_werte(svc, date(2026, 1, 12))
    assert w["quelle"] == "manuell"
    assert w["netto_sek"] == 7 * 3600 + 1800
    assert w["netto_gerundet_sek"] == 7 * 3600 + 1800
    assert w["brutto_sek"] == 0
    assert w["pausen_sek"] == 0
    assert w["schicht_start"] is None
    assert w["saldierung_typ"] == "arbeit"


async def test_stempel_schlaegt_stundenzettel():
    """Liegen fuer den Tag Stempel vor, gewinnt der Stempel - keine Doppelzaehlung."""
    svc = service_mit_eintraegen(
        [eintrag("kommen", zeit(2026, 1, 12, 8)), eintrag("gehen", zeit(2026, 1, 12, 12))],
        zettel_summen={date(2026, 1, 12): 8 * 3600},
    )
    await recalc_tag(svc, date(2026, 1, 12))
    w = upsert_werte(svc, date(2026, 1, 12))
    assert w["quelle"] == "stempel"
    assert w["netto_sek"] == 4 * 3600
