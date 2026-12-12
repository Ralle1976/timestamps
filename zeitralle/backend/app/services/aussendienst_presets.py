"""TimeStamps Backend - Branchen-Presets Aussendienst Pro (MS 14).

Code-Map (keine DB-Tabelle): Ein Preset setzt nur das Modul-Flag vor -
alles Weitere bleibt Mandanten-Einstellung (handwerk / reinigung /
wartung / buero). Neues Preset = Eintrag hier plus Eintrag in der Hilfe.
"""
from typing import Dict, List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.audit_repo import AuditRepo
from app.repositories.tenant_settings_repo import TenantSettingsRepo
from app.schemas.aussendienst import (
    AussendienstSettingsResponse,
    BranchenPresetInfo,
)
from app.services.aussendienst_service import AussendienstError, ist_aktiv

_ENTITAET = "tenant_settings"

BRANCHEN_PRESETS: Dict[str, BranchenPresetInfo] = {
    "handwerk": BranchenPresetInfo(
        key="handwerk",
        name="Handwerk / Bau",
        beschreibung=(
            "Monteure im Aussendienst: Fahrtzeit, Kilometer, VMA, Ausloese "
            "und digitaler Kunden-Regiebericht auf der Baustelle."
        ),
        aussendienst_pro_aktiv=True,
    ),
    "reinigung": BranchenPresetInfo(
        key="reinigung",
        name="Gebaeudereinigung",
        beschreibung=(
            "Objekt-Teams: Fahrt-/Ausloese-Daten je Objekt-Buchung und "
            "Regiebericht mit Material-/Foto-Notiz fuer den Kunden."
        ),
        aussendienst_pro_aktiv=True,
    ),
    "wartung": BranchenPresetInfo(
        key="wartung",
        name="Technischer Service / Wartung",
        beschreibung=(
            "Techniker: Anfahrt abrechnen, Material notieren und die "
            "Arbeit direkt beim Kunden digital abnehmen lassen."
        ),
        aussendienst_pro_aktiv=True,
    ),
    "buero": BranchenPresetInfo(
        key="buero",
        name="Buero / Verwaltung",
        beschreibung="Kein Aussendienst - das Modul bleibt deaktiviert.",
        aussendienst_pro_aktiv=False,
    ),
}


def _presets() -> List[BranchenPresetInfo]:
    return list(BRANCHEN_PRESETS.values())


async def lese_aussendienst_settings(
    db: AsyncSession, tenant_id: UUID
) -> AussendienstSettingsResponse:
    return AussendienstSettingsResponse(
        aussendienst_pro_aktiv=await ist_aktiv(db, tenant_id),
        presets=_presets(),
    )


async def setze_aussendienst_flag(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    user_id: UUID,
    aktiv: bool,
    ip_adresse: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> AussendienstSettingsResponse:
    """Flag setzen (der Router committet); Audit in derselben Transaktion."""
    row = await TenantSettingsRepo(db).get_or_create(tenant_id=tenant_id)
    alt = row.aussendienst_pro_aktiv
    row.aussendienst_pro_aktiv = aktiv
    await db.flush()
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=user_id,
        aktion="aussendienst_flag_update",
        entitaet_typ=_ENTITAET,
        entitaet_id=row.id,
        alt_wert={"aussendienst_pro_aktiv": bool(alt)},
        neuer_wert={"aussendienst_pro_aktiv": aktiv},
        ip_adresse=ip_adresse,
        user_agent=user_agent,
    )
    return AussendienstSettingsResponse(
        aussendienst_pro_aktiv=aktiv, presets=_presets()
    )


async def wende_preset_an(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    user_id: UUID,
    key: str,
    ip_adresse: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> AussendienstSettingsResponse:
    preset = BRANCHEN_PRESETS.get(key)
    if preset is None:
        raise AussendienstError(
            f"Unbekanntes Branchen-Preset: {key}", status_code=404
        )
    return await setze_aussendienst_flag(
        db,
        tenant_id=tenant_id,
        user_id=user_id,
        aktiv=preset.aussendienst_pro_aktiv,
        ip_adresse=ip_adresse,
        user_agent=user_agent,
    )
