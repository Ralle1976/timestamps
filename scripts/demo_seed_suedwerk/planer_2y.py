"""Demo-Seed SüdWerk: Volle Planer-2.0-Tiefe 2025–2026 (Ressourcen, Serien, Phasen, Einsätze)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Dict, List, Sequence
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.einsatz import Einsatz
from app.models.kolonne import Kolonne
from app.models.maschine import Maschine
from app.models.maschinen_zeit import MaschinenZeiteintrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.plan_qualifikation import PlanQualifikation
from app.models.planung_einstellung import PlanEinstellung
from app.models.planung_eintrag import PlanEintrag, PlanEintragRessource
from app.models.planung_serie import PlanSerie
from app.models.planungsansicht import PlanungsAnsicht
from app.models.ressource import Ressource
from app.models.ressource_details import (
    RessourceQualifikation,
    RessourceSperrzeit,
    RessourceStundensatz,
)
from app.models.tenant import Tenant

from demo_seed_suedwerk.plan_2y import _det_uuid

_BERLIN_TZ = ZoneInfo("Europe/Berlin")

_PLAN_QUALS = (
    ("KRAN_SCHEIN", "Kranführerschein (DGUV V52)", "Mobilkran- und Hallenkran-Berechtigung"),
    ("BAGGER_SCHEIN", "Erdbaumaschinenführer (DGUV R 100-500)", "Kettenbagger & Radlader bis 35t"),
    ("STAPLER_SCHEIN", "Flurfördermittelschein (DGUV V68)", "Elektrostapler und Teleskoplader"),
    ("LKW_CE", "Führerschein Klasse CE + Modul 95", "Schwerlast-LKW & Tieflader"),
    ("EFK_ELEKTRO", "Elektrofachkraft (VDE 1000-10)", "Photovoltaik & Mittelspannung"),
    ("SCHWEISS_EN1090", "Schweißerprüfung EN ISO 9606 / EN 1090", "Stahlbau Tragwerksschweißer"),
    ("UVV_HOEHEN", "PSAgA & Hubarbeitsbühnen (DGUV 308-008)", "Absturzsicherung & Steiger"),
    ("CNC_EINRICHTER", "5-Achs CNC Einrichter", "DMG MORI Fertigungszentrum"),
)

_FAHRZEUGE = (
    ("Mercedes Sprinter 317 — Montagetrupp 1", "SW-MH 101", "Transporter", "MHB Team", Decimal("48.00")),
    ("Mercedes Sprinter 316 Pritsche", "SW-MH 102", "Transporter", "MHB Team 2", Decimal("46.00")),
    ("Ford Transit 24/7 Servicewagen", "SW-AS 401", "Bereitschaftswagen", "ANS Team", Decimal("44.00")),
    ("VW Crafter Elektro-Service", "SW-ES 301", "Servicefahrzeug", "ELS Team", Decimal("45.00")),
    ("MAN TGS 26.440 Kran-LKW", "SW-FL 201", "LKW", "FUL Team", Decimal("92.00")),
    ("DAF XF Schwerlast-Tieflader", "SW-FL 202", "Schwertransport", "FUL Team", Decimal("115.00")),
)

_MASCHINEN = (
    ("Liebherr LTM 1060 Mobilkran", "SW-KRAN-01", "KRAN_SCHEIN", "MHB Team", Decimal("185.00")),
    ("CAT 320 Kettenbagger", "SW-BAG-02", "BAGGER_SCHEIN", "MHB Team 2", Decimal("135.00")),
    ("DMG MORI 5-Achs CNC Zentrum", "SW-CNC-03", "CNC_EINRICHTER", "WVF Team", Decimal("145.00")),
    ("Linde E30 Elektrostapler", "SW-STP-04", "STAPLER_SCHEIN", "FUL Team", Decimal("52.00")),
    ("Genie Z-60 Gelenkteleskopbühne", "SW-HUB-05", "UVV_HOEHEN", "ELS Team", Decimal("68.00")),
)

_EXTERNE = (
    ("Kranverleih Rhein-Ruhr (Sub-Team)", "SUB-KRAN-01", "MHB Team", Decimal("220.00")),
    ("Gerüstbau Westfalen Kolonne", "SUB-GER-02", "ELS Team", Decimal("165.00")),
    ("TÜV Rheinland Bauabnahme-Prüfer", "SUB-TUV-03", "ANS Team", Decimal("140.00")),
)


async def seed_suedwerk_planer_2y(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    kolonnen: Sequence[Kolonne],
    auftraege: Sequence[Auftrag],
    today: date,
) -> Dict[str, int]:
    """Erzeugt Planer-2.0-Stammdaten, Ressourcen, PlanSerien (2025–2026) & Einsätze."""
    kol_by_name = {k.name: k for k in kolonnen}
    admin = next((e for e in employees if e.rolle == "admin"), employees[0])
    disponent = next((e for e in employees if e.rolle == "disponent"), admin)
    stamping = [e for e in employees if e.erfasst_eigene_zeit]
    kunden_auftraege = [a for a in auftraege if a.typ == "kunde"] or list(auftraege)

    # 1. Plan-Qualifikationen
    pquals: Dict[str, PlanQualifikation] = {}
    for code, bez, beschr in _PLAN_QUALS:
        pq = PlanQualifikation(
            id=_det_uuid(f"pqual-{code}"),
            tenant_id=tenant.id,
            code=code,
            bezeichnung=bez,
            beschreibung=beschr,
            ist_aktiv=True,
        )
        db.add(pq)
        pquals[code] = pq

    # 2. Legacy Maschine + Ressource (alle 4 Typen)
    legacy_maschinen: List[Maschine] = []
    res_mitarbeiter: List[Ressource] = []
    res_fahrzeuge: List[Ressource] = []
    res_maschinen: List[Ressource] = []
    res_externe: List[Ressource] = []

    for emp in stamping:
        r = Ressource(
            id=_det_uuid(f"res-ma-{emp.id}"),
            tenant_id=tenant.id,
            typ="mitarbeiter",
            mitarbeiter_id=emp.id,
            kolonne_id=emp.kolonne_id,
            arbeitstage="mo,di,mi,do,fr,sa" if emp.abteilung in ("24/7 Anlagenservice", "Montage & Hallenbau") else "mo,di,mi,do,fr",
            tages_soll_stunden=Decimal("8.00"),
            ist_aktiv=True,
        )
        db.add(r)
        res_mitarbeiter.append(r)

    satz_count = 0
    for name, kennz, kat, kol_name, rate in _FAHRZEUGE:
        kol = kol_by_name.get(kol_name)
        r = Ressource(
            id=_det_uuid(f"res-fzg-{kennz}"),
            tenant_id=tenant.id,
            typ="fahrzeug",
            mitarbeiter_id=None,
            name=name,
            kennzeichen=kennz,
            kategorie=kat,
            kolonne_id=kol.id if kol else None,
            arbeitstage="mo,di,mi,do,fr,sa",
            tages_soll_stunden=Decimal("10.00"),
            ist_aktiv=True,
        )
        db.add(r)
        res_fahrzeuge.append(r)
        db.add(
            RessourceStundensatz(
                id=_det_uuid(f"rsatz-{kennz}-2025"),
                tenant_id=tenant.id, ressource_id=r.id, satz_eur=rate,
                gueltig_von=date(2025, 1, 1), gueltig_bis=date(2025, 12, 31), is_active=True,
            )
        )
        db.add(
            RessourceStundensatz(
                id=_det_uuid(f"rsatz-{kennz}-2026"),
                tenant_id=tenant.id, ressource_id=r.id, satz_eur=(rate + Decimal("3.50")),
                gueltig_von=date(2026, 1, 1), gueltig_bis=None, is_active=True,
            )
        )
        satz_count += 2

    for name, kennz, pq_code, kol_name, rate in _MASCHINEN:
        kol = kol_by_name.get(kol_name)
        m_leg = Maschine(
            id=_det_uuid(f"masch-{kennz}"),
            tenant_id=tenant.id,
            name=name,
            nummer=kennz,
            standort="Betriebshof / Baustelle NRW",
            is_active=True,
        )
        db.add(m_leg)
        legacy_maschinen.append(m_leg)

        r = Ressource(
            id=_det_uuid(f"res-masch-{kennz}"),
            tenant_id=tenant.id,
            typ="maschine",
            mitarbeiter_id=None,
            name=name,
            kennzeichen=kennz,
            kolonne_id=kol.id if kol else None,
            benoetigte_qualifikation_id=pquals[pq_code].id,
            arbeitstage="mo,di,mi,do,fr",
            tages_soll_stunden=Decimal("10.00"),
            ist_aktiv=True,
        )
        db.add(r)
        res_maschinen.append(r)
        db.add(
            RessourceStundensatz(
                id=_det_uuid(f"rsatz-{kennz}-2025"),
                tenant_id=tenant.id, ressource_id=r.id, satz_eur=rate,
                gueltig_von=date(2025, 1, 1), gueltig_bis=None, is_active=True,
            )
        )
        satz_count += 1

    for name, kennz, kol_name, rate in _EXTERNE:
        kol = kol_by_name.get(kol_name)
        r = Ressource(
            id=_det_uuid(f"res-ext-{kennz}"),
            tenant_id=tenant.id,
            typ="extern",
            mitarbeiter_id=None,
            name=name,
            kennzeichen=kennz,
            kolonne_id=kol.id if kol else None,
            arbeitstage="mo,di,mi,do,fr",
            tages_soll_stunden=Decimal("8.00"),
            ist_aktiv=True,
        )
        db.add(r)
        res_externe.append(r)
        db.add(
            RessourceStundensatz(
                id=_det_uuid(f"rsatz-{kennz}"),
                tenant_id=tenant.id, ressource_id=r.id, satz_eur=rate,
                gueltig_von=date(2025, 1, 1), gueltig_bis=None, is_active=True,
            )
        )
        satz_count += 1

    await db.flush()

    # 3. Qualifikationen auf Mitarbeiter-Ressourcen & Sperrzeiten (TÜV/Wartung)
    rq_count = 0
    for idx, r_ma in enumerate(res_mitarbeiter[:24]):
        pq = list(pquals.values())[idx % len(pquals)]
        db.add(
            RessourceQualifikation(
                id=_det_uuid(f"rq-{r_ma.id}-{pq.code}"),
                tenant_id=tenant.id,
                ressource_id=r_ma.id,
                qualifikation_id=pq.id,
                ausgestellt_am=date(2024, 6, 1),
                gueltig_bis=today + timedelta(days=25) if idx % 6 == 0 else date(2027, 12, 31),
                is_active=True,
            )
        )
        rq_count += 1

    sperr_specs = (
        (res_maschinen[0], "tuev_uvv", date(2025, 6, 16), date(2025, 6, 18), "Jährliche UVV-Kranprüfung 2025"),
        (res_maschinen[0], "tuev_uvv", date(2026, 6, 15), date(2026, 6, 17), "Jährliche UVV-Kranprüfung 2026"),
        (res_maschinen[2], "wartung", date(2026, 3, 20), date(2026, 3, 22), "CNC-Spindelwartung & Geometrie"),
        (res_fahrzeuge[4], "tuev_uvv", date(2026, 9, 7), date(2026, 9, 8), "HU/AU & SP-Prüfung Kran-LKW"),
        (res_mitarbeiter[2], "abwesenheit", date(2026, 7, 6), date(2026, 7, 17), None),
    )
    for res_obj, typ, von, bis, bez in sperr_specs:
        db.add(
            RessourceSperrzeit(
                id=_det_uuid(f"sperr-{res_obj.id}-{von.isoformat()}"),
                tenant_id=tenant.id,
                ressource_id=res_obj.id,
                typ=typ,
                von=von,
                bis=bis,
                bezeichnung=bez,
                is_active=True,
            )
        )

    # 4. PlanEinstellung & PlanungsAnsicht
    db.add(
        PlanEinstellung(
            id=_det_uuid("peinst-tenant"),
            tenant_id=tenant.id,
            kolonne_id=None,
            sichtbarkeits_horizont_tage=90,
            updated_by=disponent.id,
        )
    )
    for kol_name, hor in (("MHB Team", 120), ("ANS Team", 60)):
        kol = kol_by_name.get(kol_name)
        if kol:
            db.add(
                PlanEinstellung(
                    id=_det_uuid(f"peinst-{kol.id}"),
                    tenant_id=tenant.id,
                    kolonne_id=kol.id,
                    sichtbarkeits_horizont_tage=hor,
                    updated_by=disponent.id,
                )
            )
    db.add(
        PlanungsAnsicht(
            id=_det_uuid("pansicht-leitstand"),
            tenant_id=tenant.id,
            user_id=disponent.id,
            name="Großbaustellen & Kran-Disposition",
            konfig={"zoom": "woche", "gruppen": ["MHB Team", "MHB Team 2", "ANS Team"], "nur_aktive": True},
        )
    )

    # 5. PlanSerie (Serientermine & Projektphasen mit Meilensteinen 2025–2026) + PlanEintrag
    serie_defs = (
        ("Wöchentliche Stahlbau-Montage Logistikhalle Nord", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR", date(2025, 1, 20), 510, "auslassen", kunden_auftraege[0], kol_by_name.get("MHB Team"), [res_mitarbeiter[0].id, res_mitarbeiter[1].id, res_fahrzeuge[0].id, res_maschinen[0].id]),
        ("24/7 Anlagenservice Turnus-Inspektion", "FREQ=WEEKLY;BYDAY=MO,WE,FR", date(2025, 2, 3), 480, "verschieben", kunden_auftraege[min(1, len(kunden_auftraege)-1)], kol_by_name.get("ANS Team"), [res_mitarbeiter[22].id, res_fahrzeuge[2].id]),
        ("PV-Dachmontage & Stringprüfung Niederrhein", "FREQ=WEEKLY;BYDAY=MO,TU,TH", date(2025, 4, 7), 480, "auslassen", kunden_auftraege[min(2, len(kunden_auftraege)-1)], kol_by_name.get("ELS Team"), [res_mitarbeiter[36].id, res_fahrzeuge[3].id, res_maschinen[4].id]),
        ("Monatliche Kran- & Sicherheitsbegehung", "FREQ=MONTHLY;BYMONTHDAY=15", date(2025, 1, 15), 240, "verschieben", kunden_auftraege[0], kol_by_name.get("FUL Team"), [res_fahrzeuge[4].id, res_externe[2].id]),
        ("Projektphase 2026: Rechenzentrum Kühltrasse & Abnahme", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR", date(2026, 1, 12), 510, "auslassen", kunden_auftraege[min(5, len(kunden_auftraege)-1)], kol_by_name.get("ANS Team 2"), [res_mitarbeiter[26].id, res_fahrzeuge[2].id]),
    )

    serien: List[PlanSerie] = []
    eintraege_count = 0
    per_count = 0
    for idx_s, (titel, rrule_s, start_d, dauer_m, f_regel, auftr, kol, r_ids) in enumerate(serie_defs):
        s_dt = datetime.combine(start_d, time(7, 30), tzinfo=_BERLIN_TZ)
        ps = PlanSerie(
            id=_det_uuid(f"pserie-{idx_s}"),
            tenant_id=tenant.id,
            titel=titel,
            rrule=rrule_s,
            start=s_dt,
            dauer_minuten=dauer_m,
            feiertags_regel=f_regel,
            include_saturdays=False,
            include_sundays=False,
            include_holidays=False,
            auftrag_id=auftr.id,
            kolonne_id=kol.id if kol else None,
            beschreibung=f"Serientermin Planer 2.0 ({titel})",
            ressourcen_ids=[str(rid) for rid in r_ids],
            ist_aktiv=True,
            generiert_bis=datetime(2026, 12, 31, 18, 0, tzinfo=_BERLIN_TZ),
        )
        db.add(ps)
        serien.append(ps)

        # Je Serie 10 verteilte PlanEintraege 2025–2026
        for step in range(10):
            occ_day = start_d + timedelta(days=step * 42)
            while occ_day.weekday() >= 5:
                occ_day += timedelta(days=1)
            if occ_day > date(2026, 12, 31):
                break
            occ_start = datetime.combine(occ_day, time(7, 30), tzinfo=_BERLIN_TZ)
            occ_end = occ_start + timedelta(minutes=dauer_m)
            status_val = "abgeschlossen" if occ_day < today - timedelta(days=14) else ("bestaetigt" if occ_day <= today + timedelta(days=21) else "freigegeben")
            pe = PlanEintrag(
                id=_det_uuid(f"pe-{idx_s}-{step}"),
                tenant_id=tenant.id,
                serie_id=ps.id,
                serie_start=occ_start,
                titel=f"{titel} (KW {occ_day.isocalendar().week})",
                start=occ_start,
                ende=occ_end,
                status=status_val,
                auftrag_id=auftr.id,
                kolonne_id=kol.id if kol else None,
                created_by=disponent.id,
            )
            db.add(pe)
            eintraege_count += 1
            for rid in r_ids:
                db.add(PlanEintragRessource(eintrag_id=pe.id, ressource_id=rid))
                per_count += 1

    # Projektphasen & Meilensteine als eigenständige PlanEintraege 2025–2026
    meilensteine = (
        ("Phase 1: Baustelleneinrichtung & Fundament Hallenbau Nord", date(2025, 2, 10), "abgeschlossen", [res_mitarbeiter[0].id, res_maschinen[1].id, res_fahrzeuge[4].id]),
        ("Meilenstein: Richtfest Stahlbau Logistikhalle Nord", date(2025, 8, 22), "abgeschlossen", [res_mitarbeiter[0].id, res_maschinen[0].id, res_externe[0].id]),
        ("Phase 2: Wechselrichter & Trafostation Solarpark", date(2025, 11, 14), "abgeschlossen", [res_mitarbeiter[36].id, res_fahrzeuge[3].id]),
        ("Phase 3: Rechenzentrum Notstrom-Umschaltprobe", date(2026, 4, 24), "abgeschlossen", [res_mitarbeiter[22].id, res_fahrzeuge[2].id, res_externe[2].id]),
        ("Meilenstein: Kranhub Dachbinder Werk Ost", today + timedelta(days=3), "bestaetigt", [res_mitarbeiter[1].id, res_maschinen[0].id, res_fahrzeuge[0].id]),
        ("Meilenstein: VOB-Schlussabnahme Solarpark & Carport", today + timedelta(days=14), "vorgemerkt", [res_mitarbeiter[36].id, res_externe[2].id]),
    )
    for idx_m, (m_titel, m_tag, m_status, m_rids) in enumerate(meilensteine):
        if m_tag > date(2026, 12, 31):
            m_tag = date(2026, 12, 28)
        m_start = datetime.combine(m_tag, time(8, 0), tzinfo=_BERLIN_TZ)
        pe_m = PlanEintrag(
            id=_det_uuid(f"pe-milestone-{idx_m}"),
            tenant_id=tenant.id,
            serie_id=None,
            serie_start=None,
            titel=m_titel,
            start=m_start,
            ende=m_start + timedelta(hours=8),
            status=m_status,
            auftrag_id=kunden_auftraege[idx_m % len(kunden_auftraege)].id,
            kolonne_id=kolonnen[idx_m % len(kolonnen)].id if kolonnen else None,
            notiz="Projektphase / Meilenstein SüdWerk 2025–2026",
            created_by=disponent.id,
        )
        db.add(pe_m)
        eintraege_count += 1
        for rid in m_rids:
            db.add(PlanEintragRessource(eintrag_id=pe_m.id, ressource_id=rid))
            per_count += 1

    # 6. Einsätze (Mitarbeiter- UND Ressourcen-geführt!) über 2025–2026
    einsatz_count = 0
    all_asset_res = res_fahrzeuge + res_maschinen + res_externe
    einsatz_dates: List[date] = []
    for yr in (2025, 2026):
        for month in range(1, 13):
            einsatz_dates.append(date(yr, month, 12))
            einsatz_dates.append(date(yr, month, 24))
    for off in range(-2, 6):
        d = today + timedelta(days=off)
        if d.weekday() < 5 and date(2025, 1, 1) <= d <= date(2026, 12, 31):
            einsatz_dates.append(d)

    for idx_e, e_tag in enumerate(sorted(set(einsatz_dates))):
        while e_tag.weekday() >= 5:
            e_tag += timedelta(days=1)
        if e_tag > date(2026, 12, 31):
            continue
        auftrag = kunden_auftraege[idx_e % len(kunden_auftraege)]
        # 2 Mitarbeiter-Einsätze je Stichtag
        for sub_m in range(2):
            emp = stamping[(idx_e * 3 + sub_m) % len(stamping)]
            slot_val = ("tag", "frueh", "spaet", "nacht")[(idx_e + sub_m) % 4]
            s_t = time(6, 0) if slot_val == "frueh" else (time(14, 0) if slot_val == "spaet" else (time(22, 0) if slot_val == "nacht" else time(7, 30)))
            e_t = time(14, 30) if slot_val == "frueh" else (time(22, 0) if slot_val == "spaet" else (time(23, 59) if slot_val == "nacht" else time(16, 15)))
            db.add(
                Einsatz(
                    id=_det_uuid(f"einsatz-ma-{idx_e}-{sub_m}"),
                    tenant_id=tenant.id,
                    mitarbeiter_id=emp.id,
                    ressource_id=None,
                    auftrag_id=auftrag.id,
                    kolonne_id=emp.kolonne_id,
                    maschine_id=legacy_maschinen[idx_e % len(legacy_maschinen)].id if sub_m == 0 else None,
                    datum=e_tag,
                    slot=slot_val,
                    start_zeit=s_t,
                    end_zeit=e_t,
                    status="bestaetigt" if e_tag <= today else "geplant",
                    notiz=f"Einsatz {emp.abteilung or 'Montage'} — {auftrag.nummer}",
                    is_storniert=False,
                )
            )
            einsatz_count += 1

        # 2 Ressourcen-geführte Einsätze je Stichtag (Fahrzeuge, Maschinen, Externe)
        for sub_r in range(2):
            r_obj = all_asset_res[(idx_e + sub_r) % len(all_asset_res)]
            db.add(
                Einsatz(
                    id=_det_uuid(f"einsatz-res-{idx_e}-{sub_r}"),
                    tenant_id=tenant.id,
                    mitarbeiter_id=None,
                    ressource_id=r_obj.id,
                    auftrag_id=auftrag.id,
                    kolonne_id=r_obj.kolonne_id,
                    datum=e_tag,
                    slot="tag",
                    start_zeit=time(7, 30),
                    end_zeit=time(16, 0),
                    status="bestaetigt" if e_tag <= today else "geplant",
                    notiz=f"Ressourcen-Einsatz {r_obj.name} ({r_obj.typ})",
                    is_storniert=False,
                )
            )
            einsatz_count += 1

    # 7. MaschinenZeiteintraege (abgeschlossene historische Laufzeiten 2025–2026)
    mzeit_count = 0
    for idx_mz in range(18):
        m_day = date(2025, 2, 5) + timedelta(days=idx_mz * 35)
        if m_day >= today:
            continue
        r_masch = res_maschinen[idx_mz % len(res_maschinen)]
        op_emp = stamping[(idx_mz * 4) % len(stamping)]
        m_start = datetime.combine(m_day, time(8, 0), tzinfo=_BERLIN_TZ)
        db.add(
            MaschinenZeiteintrag(
                id=_det_uuid(f"mzeit-{idx_mz}"),
                tenant_id=tenant.id,
                ressource_id=r_masch.id,
                auftrag_id=kunden_auftraege[idx_mz % len(kunden_auftraege)].id,
                mitarbeiter_id=op_emp.id,
                start=m_start,
                ende=m_start + timedelta(hours=6, minutes=30),
                pause_minuten=30,
                notiz=f"Maschineneinsatz {r_masch.name} — Baustellenbetrieb",
                storniert=False,
            )
        )
        mzeit_count += 1

    await db.flush()
    return {
        "plan_qualifikationen": len(pquals),
        "ressourcen_gesamt": len(res_mitarbeiter) + len(res_fahrzeuge) + len(res_maschinen) + len(res_externe),
        "ressourcen_fahrzeuge": len(res_fahrzeuge),
        "ressourcen_maschinen": len(res_maschinen),
        "ressourcen_externe": len(res_externe),
        "ressource_qualifikationen": rq_count,
        "ressource_stundensaetze": satz_count,
        "ressource_sperrzeiten": len(sperr_specs),
        "plan_serien": len(serien),
        "plan_eintraege": eintraege_count,
        "plan_eintrag_ressourcen": per_count,
        "einsaetze": einsatz_count,
        "maschinen_zeiteintraege": mzeit_count,
    }
