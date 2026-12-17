"""Demo-Seed SüdWerk: 6 Arbeitszeitmodelle & Zuweisung an alle 105 Mitarbeiter."""
from __future__ import annotations

from datetime import date
from typing import Dict, List, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell
from app.services.zeitmodell_service import pruefe_konfiguration

from demo_seed_suedwerk.plan_2y import _det_uuid

_MODELL_DEFS: Tuple[Tuple[str, str, str, Dict[str, object]], ...] = (
    (
        "schicht_2",
        "2-Schicht Montage & Elektro (40h)",
        "woche",
        {
            "soll_wochenstunden": 40.0,
            "arbeitstage": ["mo", "di", "mi", "do", "fr"],
        },
    ),
    (
        "schicht_4",
        "Vollkonti 24/7 Anlagenservice (40h)",
        "woche",
        {
            "soll_wochenstunden": 40.0,
            "arbeitstage": ["mo", "di", "mi", "do", "fr", "sa", "so"],
        },
    ),
    (
        "baukasten",
        "Saison-Bauzeitmodell Sommer 42h / Winter 36h",
        "saison",
        {
            "sommer_wochenstunden": 42.0,
            "winter_wochenstunden": 36.0,
            "sommer_von": "04-01",
            "sommer_bis": "10-31",
            "arbeitstage": ["mo", "di", "mi", "do", "fr"],
        },
    ),
    (
        "gleitzeit",
        "Gleitzeit Logistik & Fuhrpark (40h)",
        "gleitzeit",
        {
            "soll_wochenstunden": 40.0,
            "arbeitstage": ["mo", "di", "mi", "do", "fr"],
            "kernzeit_von": "09:00",
            "kernzeit_bis": "15:00",
            "rahmenzeit_von": "06:30",
            "rahmenzeit_bis": "20:00",
        },
    ),
    (
        "homeoffice_hybrid",
        "Hybrid Verwaltung & Leitung (38,5h)",
        "gleitzeit",
        {
            "soll_wochenstunden": 38.5,
            "arbeitstage": ["mo", "di", "mi", "do", "fr"],
            "kernzeit_von": "09:30",
            "kernzeit_bis": "14:30",
            "rahmenzeit_von": "07:00",
            "rahmenzeit_bis": "19:30",
        },
    ),
    (
        "azubi_teilzeit",
        "Ausbildung & Teilzeit (38h)",
        "woche",
        {
            "soll_wochenstunden": 38.0,
            "arbeitstage": ["mo", "di", "mi", "do", "fr"],
        },
    ),
)

_ABTEILUNG_ZU_CODE: Dict[str, str] = {
    "Montage & Hallenbau": "schicht_2",
    "24/7 Anlagenservice": "schicht_4",
    "Elektro & Solar": "schicht_2",
    "Werkstatt & Vorfertigung": "baukasten",
    "Fuhrpark & Logistik": "gleitzeit",
    "Büro/Dispo/Leitung": "homeoffice_hybrid",
}


async def seed_zeitmodelle(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
) -> Tuple[List[Zeitmodell], Dict[str, int]]:
    """Erzeugt 6 geprüfte Zeitmodelle + MitarbeiterZeitmodell-Verknüpfung für alle MA."""
    admin = next((e for e in employees if e.rolle == "admin"), employees[0] if employees else None)
    modelle_by_code: Dict[str, Zeitmodell] = {}

    for code, name, typ, konfig in _MODELL_DEFS:
        errs = pruefe_konfiguration(typ, konfig)
        if errs:
            raise ValueError(f"Ungültige Zeitmodell-Konfiguration {code}: {errs}")
        zm = Zeitmodell(
            id=_det_uuid(f"zm-{code}"),
            tenant_id=tenant.id,
            name=name,
            typ=typ,
            konfiguration=dict(konfig),
            is_active=True,
            version=1,
            effective_from=date(2025, 1, 1),
            regelwerk={
                "code": code,
                "ampelkonto": {"gruen_bis": 30, "gelb_bis": 60, "rot_ab": 60},
            },
        )
        db.add(zm)
        modelle_by_code[code] = zm

    await db.flush()

    zuordnungen = 0
    for emp in employees:
        if emp.employment_type in ("APPRENTICE", "MINIJOB"):
            code = "azubi_teilzeit"
        else:
            code = _ABTEILUNG_ZU_CODE.get(emp.abteilung or "", "schicht_2")
        zm = modelle_by_code[code]
        db.add(
            MitarbeiterZeitmodell(
                id=_det_uuid(f"mzm-{emp.id}-{code}"),
                tenant_id=tenant.id,
                mitarbeiter_id=emp.id,
                zeitmodell_id=zm.id,
                gueltig_von=date(2025, 1, 1),
                grund=f"Abteilungsmodell {emp.abteilung or code}",
                angelegt_von=admin.id if admin else None,
            )
        )
        zuordnungen += 1

    await db.flush()
    return list(modelle_by_code.values()), {
        "zeitmodelle": len(modelle_by_code),
        "mitarbeiter_zeitmodelle": zuordnungen,
    }
