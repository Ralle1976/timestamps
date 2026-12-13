"""Demo-Seed GPS & OpenStreetMap: Auftrags-Standorte (Multi-Pin), Schicht-Wegpunkte & Consent.

Erzeugt fuer den Demo-Mandanten realitaetsnahe Berliner Baustellen-Pins (jeweils mit
Haupt- und Nebenstandort) sowie nachvollziehbare Tages-Wegpunkte (Kommen,
Auftragswechsel/Umstempeln, Gehen, inkl. Android Fused-Location-Streuung).
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings

from app.models.auftrag import Auftrag
from app.models.auftrag_standort import AuftragStandort
from app.models.gps_consent import GPSConsent
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant
from app.models.zeitbuchung import Zeitbuchung
from app.models.zeiteintrag import Zeiteintrag

BERLIN_TZ = ZoneInfo("Europe/Berlin")


def _set_if_col(obj: Any, attr: str, value: Any) -> None:
    if hasattr(type(obj), attr):
        setattr(obj, attr, value)


async def seed_gps_osm_daten(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    auftraege: List[Auftrag],
    today: date,
) -> Dict[str, int]:
    """Legt Muster-Standorte auf Auftraegen und GPS-Wegpunkte fuer die Live-Demo an."""
    if not auftraege or len(employees) < 3:
        return {"gps_standorte": 0, "gps_wegpunkte": 0, "gps_consents": 0}

    auftrag_kita = auftraege[0]
    auftrag_haupt = auftraege[1] if len(auftraege) > 1 else auftraege[0]
    auftrag_bruecke = auftraege[2] if len(auftraege) > 2 else auftraege[0]

    standorte = [
        AuftragStandort(
            id=uuid4(),
            tenant_id=tenant.id,
            auftrag_id=auftrag_kita.id,
            name="Haupteingang Baustelle",
            adresse="Torstraße 112, 10119 Berlin",
            lat=Decimal("52.5290500"),
            lng=Decimal("13.4010500"),
            radius_green_m=100,
            radius_yellow_m=280,
            is_primary=True,
            is_active=True,
        ),
        AuftragStandort(
            id=uuid4(),
            tenant_id=tenant.id,
            auftrag_id=auftrag_kita.id,
            name="Lieferparkplatz Hinterhof",
            adresse="Linienstraße 142 (Zufahrt Hof), 10115 Berlin",
            lat=Decimal("52.5276200"),
            lng=Decimal("13.3979200"),
            radius_green_m=80,
            radius_yellow_m=220,
            is_primary=False,
            is_active=True,
        ),
        AuftragStandort(
            id=uuid4(),
            tenant_id=tenant.id,
            auftrag_id=auftrag_haupt.id,
            name="Fassade Tor West",
            adresse="Friedrichstraße 120, 10117 Berlin",
            lat=Decimal("52.5245000"),
            lng=Decimal("13.3879000"),
            radius_green_m=120,
            radius_yellow_m=320,
            is_primary=True,
            is_active=True,
        ),
        AuftragStandort(
            id=uuid4(),
            tenant_id=tenant.id,
            auftrag_id=auftrag_haupt.id,
            name="Materialcontainer Ost",
            adresse="Chausseestraße 18, 10115 Berlin",
            lat=Decimal("52.5298000"),
            lng=Decimal("13.3834000"),
            radius_green_m=90,
            radius_yellow_m=250,
            is_primary=False,
            is_active=True,
        ),
        AuftragStandort(
            id=uuid4(),
            tenant_id=tenant.id,
            auftrag_id=auftrag_bruecke.id,
            name="Baulager Südabschnitt",
            adresse="Tempelhofer Ufer 22, 10963 Berlin",
            lat=Decimal("52.4988000"),
            lng=Decimal("13.3831000"),
            radius_green_m=140,
            radius_yellow_m=380,
            is_primary=True,
            is_active=True,
        ),
    ]
    db.add_all(standorte)
    await db.flush()

    st_kita_main, st_kita_hof, st_haupt_west, _, st_bruecke = standorte

    lukas = employees[2]
    anna = employees[3] if len(employees) > 3 else lukas
    jan = employees[4] if len(employees) > 4 else lukas

    now_berlin = datetime.now(BERLIN_TZ)
    rest_cutoff = now_berlin - timedelta(hours=15)
    werktag = today - timedelta(days=1)
    while (
        werktag.weekday() >= 5
        or datetime.combine(werktag, time(16, 15), tzinfo=BERLIN_TZ) > rest_cutoff
    ):
        werktag -= timedelta(days=1)

    target_today_start = datetime.combine(today, time(7, 30), tzinfo=BERLIN_TZ)
    today_start = min(now_berlin - timedelta(minutes=90), target_today_start)

    # Lukas: komplette GPS-Schicht am vorherigen Werktag (>= 15h vor Jetzt),
    # damit heute beim ersten Demo-Klick immer sofort eingestempelt werden kann.
    w_in = datetime.combine(werktag, time(7, 0), tzinfo=BERLIN_TZ)
    w_switch1 = w_in + timedelta(hours=2, minutes=15)
    w_switch2 = w_in + timedelta(hours=4, minutes=10)
    w_out = datetime.combine(werktag, time(16, 15), tzinfo=BERLIN_TZ)

    consents: List[GPSConsent] = []
    entries: List[Zeiteintrag] = []
    buchungen: List[Zeitbuchung] = []

    def _add_entry(
        *,
        emp: Mitarbeiter,
        auftrag: Auftrag,
        typ: str,
        ts: datetime,
        lat: str | None,
        lng: str | None,
        acc: str | None,
        status_val: str,
        source_hint: str,
        platform: str,
        zone: str,
        dist: str | None,
        standort: AuftragStandort | None,
        notiz: str,
    ) -> Zeiteintrag:
        ze = Zeiteintrag(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=emp.id,
            auftrag_id=auftrag.id,
            kolonne_id=emp.kolonne_id,
            typ=typ,
            timestamp=ts,
            timestamp_gerundet=ts,
            occurred_at_utc=ts.astimezone(timezone.utc),
            server_received_at_utc=ts.astimezone(timezone.utc),
            event_timezone="Europe/Berlin",
            gps_lat=Decimal(lat) if lat else None,
            gps_lng=Decimal(lng) if lng else None,
            notiz=notiz,
        )
        _set_if_col(ze, "gps_accuracy_m", Decimal(acc) if acc else None)
        _set_if_col(ze, "gps_status", status_val)
        _set_if_col(ze, "gps_source_hint", source_hint)
        _set_if_col(ze, "gps_platform", platform)
        _set_if_col(ze, "gps_zone_status", zone)
        _set_if_col(ze, "distance_to_target_m", Decimal(dist) if dist else None)
        _set_if_col(ze, "matched_standort_id", standort.id if standort else None)
        entries.append(ze)
        if lat and lng:
            consents.append(
                GPSConsent(
                    tenant_id=tenant.id,
                    user_id=emp.id,
                    zeiteintrag_id=ze.id,
                    zweck="Arbeitszeit- und Einsatzortnachweis (OSM Demo)",
                    consent_given=True,
                    gegeben_am=ts.astimezone(timezone.utc),
                    ip_adresse="127.0.0.1",
                    user_agent="TimeStamps-Demo-Seed/1.0",
                )
            )
        return ze

    # Lukas am vorherigen Werktag: komplette GPS-Schicht mit 3 Wegpunkten (Kommen + 2 Wechsel + Gehen)
    w_in_entry = _add_entry(
        emp=lukas,
        auftrag=auftrag_kita,
        typ="kommen",
        ts=w_in,
        lat="52.52912000",
        lng="13.40122000",
        acc="14.00",
        status_val="captured_high_accuracy",
        source_hint="gnss_candidate",
        platform="android",
        zone="green",
        dist="13.90",
        standort=st_kita_main,
        notiz="Arbeitsbeginn Haupteingang (GNSS)",
    )
    zb1 = Zeitbuchung(
        id=uuid4(),
        tenant_id=tenant.id,
        user_id=lukas.id,
        auftrag_id=auftrag_kita.id,
        kolonne_id=lukas.kolonne_id,
        start_zeit=w_in,
        end_zeit=w_switch1,
        notiz="Materialannahme Hinterhof",
        intern_notiz="GPS-Demo: Anlieferung ueber Nebenstandort",
        is_storniert=False,
    )
    _set_if_col(zb1, "zeiteintrag_id", w_in_entry.id)
    _set_if_col(zb1, "start_gps_lat", Decimal("52.52768000"))
    _set_if_col(zb1, "start_gps_lng", Decimal("13.39801000"))
    _set_if_col(zb1, "start_gps_accuracy_m", Decimal("18.50"))
    _set_if_col(zb1, "start_gps_status", "captured_high_accuracy")
    _set_if_col(zb1, "start_gps_source_hint", "gnss_candidate")
    _set_if_col(zb1, "start_gps_platform", "android")
    _set_if_col(zb1, "start_gps_zone_status", "green")
    _set_if_col(zb1, "start_distance_to_target_m", Decimal("9.10"))
    _set_if_col(zb1, "start_matched_standort_id", st_kita_hof.id)
    _set_if_col(zb1, "end_gps_lat", Decimal("52.52590000"))
    _set_if_col(zb1, "end_gps_lng", Decimal("13.39110000"))
    _set_if_col(zb1, "end_gps_accuracy_m", Decimal("410.00"))
    _set_if_col(zb1, "end_gps_status", "captured_coarse_or_fused")
    _set_if_col(zb1, "end_gps_source_hint", "fused_or_network_possible")
    _set_if_col(zb1, "end_gps_platform", "android")
    _set_if_col(zb1, "end_gps_zone_status", "uncertain_accuracy")
    _set_if_col(zb1, "end_distance_to_target_m", Decimal("266.80"))
    _set_if_col(zb1, "end_matched_standort_id", st_haupt_west.id)
    buchungen.append(zb1)

    zb2 = Zeitbuchung(
        id=uuid4(),
        tenant_id=tenant.id,
        user_id=lukas.id,
        auftrag_id=auftrag_haupt.id,
        kolonne_id=lukas.kolonne_id,
        start_zeit=w_switch1,
        end_zeit=w_switch2,
        notiz="Wechsel zu Sanierung Hauptstrasse (Fused-Beispiel)",
        intern_notiz="Android Fused Location mit grobem Streukreis — kein Fehlverdacht",
        is_storniert=False,
    )
    _set_if_col(zb2, "zeiteintrag_id", w_in_entry.id)
    _set_if_col(zb2, "start_gps_lat", Decimal("52.52590000"))
    _set_if_col(zb2, "start_gps_lng", Decimal("13.39110000"))
    _set_if_col(zb2, "start_gps_accuracy_m", Decimal("410.00"))
    _set_if_col(zb2, "start_gps_status", "captured_coarse_or_fused")
    _set_if_col(zb2, "start_gps_source_hint", "fused_or_network_possible")
    _set_if_col(zb2, "start_gps_platform", "android")
    _set_if_col(zb2, "start_gps_zone_status", "uncertain_accuracy")
    _set_if_col(zb2, "start_distance_to_target_m", Decimal("266.80"))
    _set_if_col(zb2, "start_matched_standort_id", st_haupt_west.id)
    _set_if_col(zb2, "end_gps_lat", Decimal("52.52360000"))
    _set_if_col(zb2, "end_gps_lng", Decimal("13.38580000"))
    _set_if_col(zb2, "end_gps_accuracy_m", Decimal("24.00"))
    _set_if_col(zb2, "end_gps_status", "captured_high_accuracy")
    _set_if_col(zb2, "end_gps_source_hint", "gnss_candidate")
    _set_if_col(zb2, "end_gps_platform", "ios")
    _set_if_col(zb2, "end_gps_zone_status", "yellow")
    _set_if_col(zb2, "end_distance_to_target_m", Decimal("173.90"))
    _set_if_col(zb2, "end_matched_standort_id", st_haupt_west.id)
    buchungen.append(zb2)

    _add_entry(
        emp=lukas,
        auftrag=auftrag_kita,
        typ="gehen",
        ts=w_out,
        lat="52.52751000",
        lng="13.39765000",
        acc="19.00",
        status_val="captured_high_accuracy",
        source_hint="gnss_candidate",
        platform="android",
        zone="green",
        dist="21.80",
        standort=st_kita_hof,
        notiz="Feierabend Lieferparkplatz Hinterhof",
    )

    # Anna am vorherigen Werktag: Tiefgarage signal_unavailable (non-blocking)
    _add_entry(
        emp=anna,
        auftrag=auftrag_haupt,
        typ="kommen",
        ts=w_in,
        lat=None,
        lng=None,
        acc=None,
        status_val="signal_unavailable",
        source_hint="unavailable",
        platform="ios",
        zone="unknown",
        dist=None,
        standort=None,
        notiz="Arbeitsbeginn Tiefgarage (ohne GPS-Signal gestempelt)",
    )
    _add_entry(
        emp=anna,
        auftrag=auftrag_haupt,
        typ="gehen",
        ts=w_out,
        lat=None,
        lng=None,
        acc=None,
        status_val="signal_unavailable",
        source_hint="unavailable",
        platform="ios",
        zone="unknown",
        dist=None,
        standort=None,
        notiz="Schichtende Tiefgarage",
    )

    # Jan (Tiefbau Team Sued) am vorherigen Werktag: gruener Beginn + Feierabend
    _add_entry(
        emp=jan,
        auftrag=auftrag_bruecke,
        typ="kommen",
        ts=w_in,
        lat="52.49892000",
        lng="13.38345000",
        acc="16.00",
        status_val="captured_high_accuracy",
        source_hint="gnss_candidate",
        platform="android",
        zone="green",
        dist="27.20",
        standort=st_bruecke,
        notiz="Baustart Suedabschnitt",
    )
    _add_entry(
        emp=jan,
        auftrag=auftrag_bruecke,
        typ="gehen",
        ts=w_out,
        lat="52.49892000",
        lng="13.38345000",
        acc="16.00",
        status_val="captured_high_accuracy",
        source_hint="gnss_candidate",
        platform="android",
        zone="green",
        dist="27.20",
        standort=st_bruecke,
        notiz="Feierabend Suedabschnitt",
    )

    bind = getattr(db, "bind", None)
    if bind is None and hasattr(db, "get_bind"):
        try:
            bind = db.get_bind()
        except Exception:
            bind = None
    is_sqlite = getattr(getattr(bind, "dialect", None), "name", "") == "sqlite"
    can_bypass = settings.DEMO_MODE and settings.ENVIRONMENT != "production" and not is_sqlite

    db.add_all(entries)
    if can_bypass:
        await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'on'"))
    await db.flush()
    if can_bypass:
        await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'off'"))
    db.add_all(buchungen)
    db.add_all(consents)
    await db.flush()

    return {
        "gps_standorte": len(standorte),
        "gps_wegpunkte": len(entries) + len(buchungen),
        "gps_consents": len(consents),
    }
