"""Demo-Seed SüdWerk: Vollständiger Schichtplan (Definitionen, Zyklen, Gruppen, Zuordnungen)."""
from __future__ import annotations

from datetime import date, time, timedelta
from typing import Dict, List, Sequence, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.kolonne import Kolonne
from app.models.mitarbeiter import Mitarbeiter
from app.models.schichtplan import (
    SchichtDefinition,
    SchichtGruppe,
    SchichtZuordnung,
    SchichtZyklus,
)
from app.models.tenant import Tenant
from app.services.schichtzyklus_engine import validiere_und_vorschau

from demo_seed_suedwerk.plan_2y import _det_uuid

_SCHICHT_DEFS: Tuple[Tuple[str, str, str, time, time, int, int, int, int, bool], ...] = (
    ("F", "Frühschicht (06:00–14:15)", "frueh", time(6, 0), time(14, 15), 15, 0, 30, 3, False),
    ("S", "Spätschicht (14:00–22:15)", "spaet", time(14, 0), time(22, 15), 15, 0, 30, 2, False),
    ("N", "Nachtschicht (§3b EStG)", "nacht", time(22, 0), time(6, 15), 15, 15, 30, 2, True),
    ("WE", "Wochenend-/Bereitschaftsdienst", "wochenende", time(8, 0), time(16, 0), 10, 0, 30, 1, False),
)

_ZYKLUS_SPECS: Tuple[Tuple[str, str, date], ...] = (
    ("Vollkonti 4-Schicht (ANS)", "5F-2FREI-5S-2FREI-5N-2FREI", date(2025, 1, 1)),
    ("2-Schicht Montage & Solar (MHB/ELS)", "5F-2FREI-5S-2FREI", date(2025, 1, 1)),
    ("Werkstatt Früh + Samstag-Wartung (WVF)", "5F-1WE-1FREI-5S-2FREI", date(2025, 1, 1)),
)

_KOLONNE_GRUPPEN: Tuple[Tuple[str, str, str, int], ...] = (
    ("MHB Team", "Montage & Hallenbau — Schichtgruppe A", "2-Schicht Montage & Solar (MHB/ELS)", 0),
    ("MHB Team 2", "Montage & Hallenbau — Schichtgruppe B", "2-Schicht Montage & Solar (MHB/ELS)", 7),
    ("ANS Team", "24/7 Anlagenservice — Vollkonti Gruppe 1", "Vollkonti 4-Schicht (ANS)", 0),
    ("ANS Team 2", "24/7 Anlagenservice — Vollkonti Gruppe 2", "Vollkonti 4-Schicht (ANS)", 7),
    ("ELS Team", "Elektro & Solar — Montagetrupp 1", "2-Schicht Montage & Solar (MHB/ELS)", 0),
    ("ELS Team 2", "Elektro & Solar — Montagetrupp 2", "2-Schicht Montage & Solar (MHB/ELS)", 7),
    ("WVF Team", "Werkstatt & Vorfertigung — CNC/Stahl", "Werkstatt Früh + Samstag-Wartung (WVF)", 0),
)


async def seed_suedwerk_schichtplan(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    kolonnen: Sequence[Kolonne],
    today: date,
) -> Dict[str, int]:
    """Erzeugt SchichtDefinition, SchichtZyklus, SchichtGruppe (kolonne_id) & SchichtZuordnung 2025–2026."""
    admin = next((e for e in employees if e.rolle == "admin"), employees[0])
    kol_by_name = {k.name: k for k in kolonnen}

    defs_by_code: Dict[str, SchichtDefinition] = {}
    for code, name, art, s_t, e_t, ueb, kb, ku, min_b, wechsel in _SCHICHT_DEFS:
        sd = SchichtDefinition(
            id=_det_uuid(f"sdef-{code}"),
            tenant_id=tenant.id,
            code=code,
            name=name,
            schichtart=art,
            start_zeit=s_t,
            ende_zeit=e_t,
            uebergabe_min=ueb,
            kurzpausen_bezahlt_min=kb,
            kurzpausen_unbezahlt_min=ku,
            mindestbesetzung=min_b,
            ist_wechselschicht=wechsel,
            ist_aktiv=True,
        )
        db.add(sd)
        defs_by_code[code] = sd

    zyklen_by_name: Dict[str, SchichtZyklus] = {}
    for name, muster, start_d in _ZYKLUS_SPECS:
        info = validiere_und_vorschau(
            muster=muster,
            zyklus_startdatum=start_d,
            vorschau_tage=7,
            definitionen_je_code=defs_by_code,
        )
        sz = SchichtZyklus(
            id=_det_uuid(f"szyk-{name}"),
            tenant_id=tenant.id,
            name=name,
            muster=info["normalisiert"],
            zyklus_laenge=int(info["laenge"]),
            zyklus_startdatum=start_d,
            ist_aktiv=True,
        )
        db.add(sz)
        zyklen_by_name[name] = sz

    await db.flush()

    gruppen_count = 0
    for kol_name, grp_name, zyk_name, offset in _KOLONNE_GRUPPEN:
        kol = kol_by_name.get(kol_name)
        zyklus = zyklen_by_name[zyk_name]
        if kol is None:
            continue
        db.add(
            SchichtGruppe(
                id=_det_uuid(f"sgrp-{grp_name}"),
                tenant_id=tenant.id,
                name=grp_name,
                zyklus_id=zyklus.id,
                gruppen_offset=offset,
                kolonne_id=kol.id,
                ist_aktiv=True,
            )
        )
        gruppen_count += 1

    # Konkrete Zuordnungen (Tausch, Manuell, Ausnahme) über 2025–2026
    schicht_ma = [
        e for e in employees
        if e.erfasst_eigene_zeit and e.abteilung in ("Montage & Hallenbau", "24/7 Anlagenservice", "Elektro & Solar", "Werkstatt & Vorfertigung")
    ]
    zuordnungen_count = 0
    seen_keys: set[Tuple[object, date, object]] = set()

    if len(schicht_ma) >= 8:
        anchor_dates: List[date] = []
        for yr in (2025, 2026):
            for month in (1, 3, 5, 7, 9, 11):
                anchor_dates.append(date(yr, month, 10))
                anchor_dates.append(date(yr, month, 18))
        # Aktuelle + kommende Woche rund um today für Live-Schichtplan
        for off in (-3, -1, 1, 2, 4, 7, 10):
            d = today + timedelta(days=off)
            if date(2025, 1, 1) <= d <= date(2026, 12, 31):
                anchor_dates.append(d)

        for idx, tag in enumerate(anchor_dates):
            emp = schicht_ma[idx % len(schicht_ma)]
            partner = schicht_ma[(idx + 3) % len(schicht_ma)]
            typ_cycle = ("manuell", "tausch", "ausnahme")[idx % 3]
            code_cycle = ("F", "S", "N", "WE")[idx % 4]
            sdef = defs_by_code[code_cycle]
            key = (emp.id, tag, sdef.id)
            if key in seen_keys:
                continue
            seen_keys.add(key)

            grund = {
                "manuell": "Sonderbesetzung Großbaustelle / Inbetriebnahme",
                "tausch": f"Schichttausch mit {partner.vorname or ''} {partner.nachname or ''}".strip(),
                "ausnahme": "Ausnahme: verkürzte Übergabe wegen Anreise",
            }[typ_cycle]

            db.add(
                SchichtZuordnung(
                    id=_det_uuid(f"szu-{emp.id}-{tag.isoformat()}-{code_cycle}"),
                    tenant_id=tenant.id,
                    user_id=emp.id,
                    datum=tag,
                    schicht_definition_id=sdef.id,
                    typ=typ_cycle,
                    grund=grund,
                    tausch_partner=partner.id if typ_cycle == "tausch" else None,
                    created_by=admin.id,
                    is_storniert=False,
                )
            )
            zuordnungen_count += 1

    await db.flush()
    return {
        "schicht_definitionen": len(defs_by_code),
        "schicht_zyklen": len(zyklen_by_name),
        "schicht_gruppen": gruppen_count,
        "schicht_zuordnungen": zuordnungen_count,
    }
