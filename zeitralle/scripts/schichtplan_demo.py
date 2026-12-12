#!/usr/bin/env python3
"""Schichtplan-Demodaten fuer seed_demo.py (MS 8): Definitionen, Zyklus, Gruppen, Override."""
from datetime import time, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.kolonne import Kolonne
from app.models.schichtplan import SchichtDefinition, SchichtGruppe, SchichtZuordnung, SchichtZyklus

def _def(tenant_id, code, name, art, start_h, ende_h, besetzung, wechsel=False, qual=None):
    """Kompakte SchichtDefinition-Fabrik fuer Demo-Daten."""
    return SchichtDefinition(
        tenant_id=tenant_id, code=code, name=name, schichtart=art,
        start_zeit=time(start_h, 0), ende_zeit=time(ende_h % 24, 0),
        uebergabe_min=15, kurzpausen_bezahlt_min=15, kurzpausen_unbezahlt_min=0,
        mindestbesetzung=besetzung, pflicht_qualifikation=qual,
        ist_wechselschicht=wechsel,
    )

async def seed_schichtplan_demo(db, *, tenant, kolonnen, employees, today):
    """Schichtplan-Stammdaten + Beispiel-Override (Commit durch seed_demo)."""
    nord, sued = kolonnen
    admin = employees[0]
    lukas = employees[2]
    definitionen = [
        _def(tenant.id, "F", "Fruehschicht", "frueh", 6, 14, besetzung=2),
        _def(tenant.id, "S", "Spaetschicht", "spaet", 14, 22, besetzung=2),
        _def(tenant.id, "N", "Nachtschicht", "nacht", 22, 6, besetzung=2, wechsel=True),
        _def(tenant.id, "WE", "Wochenendschicht", "wochenende", 8, 16, besetzung=1),
    ]
    db.add_all(definitionen)
    await db.flush()
    def_by_code = {d.code: d for d in definitionen}

    zyklus = SchichtZyklus(
        tenant_id=tenant.id, name="Vollkonti 2F-2S-2N-4FREI",
        muster="2F-2S-2N-4FREI", zyklus_laenge=10,
        zyklus_startdatum=today - timedelta(days=3),
    )
    db.add(zyklus)
    await db.flush()

    gruppe_a = SchichtGruppe(
        tenant_id=tenant.id, name="Gruppe A (Nord)", zyklus_id=zyklus.id,
        gruppen_offset=0, kolonne_id=nord.id,
    )
    gruppe_b = SchichtGruppe(
        tenant_id=tenant.id, name="Gruppe B (Sued)", zyklus_id=zyklus.id,
        gruppen_offset=5, kolonne_id=sued.id,
    )
    db.add_all([gruppe_a, gruppe_b])
    await db.flush()
    # Override-Beispiel: Lukas (Gruppe A) bekommt manuell die Spaetschicht
    # an einem FREI-Tag der Gruppe A (Zyklus-Index 6 = erster FREI-Tag).
    db.add(SchichtZuordnung(
        tenant_id=tenant.id, user_id=lukas.id, datum=today + timedelta(days=3),
        schicht_definition_id=def_by_code["S"].id, typ="manuell",
        grund="Demo-Override: Spätschicht auf freiem Tag",
        created_by=admin.id,
    ))
