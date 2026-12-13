"""Demo-Seed: Realistische Auftragsbuchungen (Schicht B), VMA/Uebernachtung (In-/Ausland) & Regie.

Befuellt alle 6 Demo-Auftraege mit produktiven & unproduktiven Zeitbuchungen,
zugehoerigen Auftragsleistungen, GPS-Standortkoordinaten, BMF-Auslandspauschalen
(Wien/AT: 50 EUR VMA + 117 EUR Uebernachtung) und weiteren Bautages-/Regieberichten,
damit Leistungsnachweis, Budget-Ist-Diagramme und Nachkalkulation sofort echte Werte liefern.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Dict, List
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.auftrag_leistung import AuftragLeistung
from app.models.aussendienst import AussendienstBuchung
from app.models.mitarbeiter import Mitarbeiter
from app.models.regiebericht import Regiebericht
from app.models.tenant import Tenant
from app.models.zeitbuchung import Zeitbuchung

BERLIN_TZ = ZoneInfo("Europe/Berlin")


async def seed_leistungs_buchungen(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    auftraege: List[Auftrag],
    today: date,
) -> Dict[str, int]:
    """Erzeugt auftragsbezogene Buchungen, Leistungen, VMA/Uebernachtungen & Regieberichte."""
    if not auftraege or len(employees) < 6:
        return {"leistungs_buchungen": 0, "aussendienst_erweitert": 0, "regie_erweitert": 0}

    res = await db.execute(
        select(AuftragLeistung).where(AuftragLeistung.tenant_id == tenant.id)
    )
    scalars_fn = getattr(res, "scalars", None)
    leistungen = list(scalars_fn().all()) if callable(scalars_fn) else []
    leist_by_auftrag: Dict = {}
    for l in leistungen:
        leist_by_auftrag.setdefault(l.auftrag_id, []).append(l)

    markus = employees[1]   # Kolonne Nord
    lukas = employees[2]    # Kolonne Nord
    anna = employees[3]     # Kolonne Nord (auftragsbezogen)
    jan = employees[4]      # Kolonne Sued (multikolonne)
    tim = employees[5]      # Kolonne Sued (auftragsbezogen)

    buchungen: List[Zeitbuchung] = []
    # Letzte 14 Werktage ueber alle 6 Auftraege verteilen
    workdays: List[date] = []
    cursor = today - timedelta(days=1)
    while len(workdays) < 14:
        if cursor.weekday() < 5:
            workdays.append(cursor)
        cursor -= timedelta(days=1)
    workdays.reverse()

    coords = [
        (Decimal("52.5290500"), Decimal("13.4010500")),
        (Decimal("52.5245000"), Decimal("13.3879000")),
        (Decimal("52.4872000"), Decimal("13.3940000")),
        (Decimal("52.5481000"), Decimal("13.4123000")),
        (Decimal("48.2325000"), Decimal("16.4152000")),  # Wien Donau-City
        (Decimal("52.5186000"), Decimal("13.3761000")),
    ]

    vienna_booking_targets: List[Zeitbuchung] = []

    for idx, d in enumerate(workdays):
        for o_idx, auftrag in enumerate(auftraege):
            l_list = leist_by_auftrag.get(auftrag.id, [])
            l_id = l_list[idx % len(l_list)].id if l_list else None
            emp = (anna if o_idx % 2 == 0 else markus) if o_idx in (0, 1, 3, 5) else (tim if idx % 2 == 0 else jan)
            start_h = 7 + (o_idx % 2)
            dur_h = 8 if o_idx != 4 else 10
            start_dt = datetime.combine(d, time(start_h, 0), tzinfo=BERLIN_TZ).astimezone(timezone.utc)
            end_dt = start_dt + timedelta(hours=dur_h)
            lat, lng = coords[o_idx % len(coords)]
            is_prod = not (idx % 5 == 0 and o_idx == 1)
            zb = Zeitbuchung(
                tenant_id=tenant.id,
                user_id=emp.id,
                auftrag_id=auftrag.id,
                auftrag_leistung_id=l_id,
                kolonne_id=emp.kolonne_id,
                start_zeit=start_dt,
                end_zeit=end_dt,
                notiz=f"Demo Leistung Tag {d.isoformat()}",
                kunden_leistungsbeschreibung=(
                    "Ausfuehrung gemaess LV-Position & Bautagesbericht"
                    if is_prod
                    else "Ruest- und Materialanlieferungszeit"
                ),
                ist_produktiv=is_prod,
                unproduktiv_grund=None if is_prod else "Materialanlieferung / Baustelleneinrichtung",
                start_gps_lat=lat,
                start_gps_lng=lng,
                start_gps_status="captured_high_accuracy",
                start_gps_zone_status="green",
                is_storniert=False,
            )
            buchungen.append(zb)
            if o_idx == 4 and idx >= max(0, len(workdays) - 4):
                vienna_booking_targets.append(zb)

    db.add_all(buchungen)
    await db.flush()

    ad_rows: List[AussendienstBuchung] = []
    for v_idx, v_zb in enumerate(vienna_booking_targets):
        ad_rows.append(
            AussendienstBuchung(
                tenant_id=tenant.id,
                zeitbuchung_id=v_zb.id,
                auftrag_id=v_zb.auftrag_id,
                fahrtzeit_minuten=115 if v_idx == 0 else 25,
                fahrtzeit_bezahlt=True,
                kilometer=Decimal("640.0") if v_idx == 0 else Decimal("14.0"),
                vma_typ="24h",
                vma_eur=Decimal("50.00"),  # BMF 2026 Oesterreich 24h
                ausloese_eur=Decimal("30.00"),
                material_notiz="Montagematerial Wien Donau-City (BMF AT)",
                uebernachtung=True,
                uebernachtung_pauschale_eur=Decimal("117.00"),  # BMF 2026 Oesterreich Hotelpauschale
                uebernachtung_ort="Wien (Österreich · BMF AT)",
            )
        )
    db.add_all(ad_rows)

    regie_extra = [
        Regiebericht(
            tenant_id=tenant.id,
            auftrag_id=auftraege[0].id,
            erstellt_von_user_id=markus.id,
            bericht_nummer="RG-2026-BTP-02",
            titel="Bautagesbericht Kita Sonnenblume — Rohbau & Decke",
            positionen=[
                {"beschreibung": "Betonierarbeiten Decke EG inkl. Bewehrungskontrolle", "menge": 14.5, "einheit": "Std"},
                {"beschreibung": "Schalungselemente gereinigt & umgesetzt", "menge": 4.0, "einheit": "Std"},
            ],
            material_notiz="Beton C25/30 (18 m3), Baustahlmatten Q257",
            kunden_notiz="Abnahme durch Bauleitung vor Ort ohne Maengel.",
            status="signiert",
            ist_produktiv=True,
            uebernachtung=False,
            kilometer=Decimal("18.5"),
        ),
        Regiebericht(
            tenant_id=tenant.id,
            auftrag_id=auftraege[4].id if len(auftraege) > 4 else auftraege[0].id,
            erstellt_von_user_id=jan.id,
            bericht_nummer="RG-2026-BTP-03",
            titel="Bautagesbericht Montage Wien — Tag 1 & Übernachtung",
            positionen=[
                {"beschreibung": "Unterkonstruktion Fassade West montiert", "menge": 10.0, "einheit": "Std"},
            ],
            material_notiz="Ankerschienen & Edelstahl-Befestiger",
            kunden_notiz="Auslandseinsatz Wien inkl. VMA AT (50 EUR) & Hotelpauschale (117 EUR)",
            status="signiert",
            ist_produktiv=True,
            uebernachtung=True,
            kilometer=Decimal("640.0"),
        ),
    ]
    db.add_all(regie_extra)
    await db.flush()
    return {
        "leistungs_buchungen": len(buchungen),
        "aussendienst_erweitert": len(ad_rows),
        "regie_erweitert": len(regie_extra),
    }
