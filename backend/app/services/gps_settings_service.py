"""TimeStamps Backend - Mandanten-GPS-Konfiguration & Audit-Protokollierung."""
from __future__ import annotations

from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import TenantSettings
from app.repositories.audit_repo import AuditRepo
from app.repositories.tenant_settings_repo import TenantSettingsRepo
from app.schemas.gps import GpsSettingsPutRequest, GpsSettingsResponse

ENTITAET = "tenant_settings"


def _settings_snapshot(row: Optional[TenantSettings]) -> dict:
    if row is None:
        return {
            "gps_addon_aktiv": False,
            "gps_modus": "optional",
            "gps_default_radius_green_m": 100,
            "gps_default_radius_yellow_m": 300,
            "gps_max_accuracy_m": 150,
            "gps_retention_days": 90,
            "gps_sichtbar_admin": True,
            "gps_sichtbar_zentral_hr": True,
            "gps_sichtbar_abteilungsleiter": True,
            "gps_sichtbar_mitarbeiter_eigene": True,
        }
    return {
        "gps_addon_aktiv": bool(row.gps_addon_aktiv),
        "gps_modus": row.gps_modus,
        "gps_default_radius_green_m": int(row.gps_default_radius_green_m),
        "gps_default_radius_yellow_m": int(row.gps_default_radius_yellow_m),
        "gps_max_accuracy_m": int(row.gps_max_accuracy_m),
        "gps_retention_days": int(row.gps_retention_days),
        "gps_sichtbar_admin": bool(row.gps_sichtbar_admin),
        "gps_sichtbar_zentral_hr": bool(row.gps_sichtbar_zentral_hr),
        "gps_sichtbar_abteilungsleiter": bool(row.gps_sichtbar_abteilungsleiter),
        "gps_sichtbar_mitarbeiter_eigene": bool(row.gps_sichtbar_mitarbeiter_eigene),
    }


def to_gps_settings_response(row: Optional[TenantSettings]) -> GpsSettingsResponse:
    snap = _settings_snapshot(row)
    return GpsSettingsResponse(
        **snap,
        updated_at=row.updated_at if row is not None else None,
    )


class GpsSettingsService:
    """Reads and atomically updates tenant GPS add-on settings + audit log."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = TenantSettingsRepo(session)
        self.audit = AuditRepo(session)

    async def view(self, tenant_id: UUID) -> GpsSettingsResponse:
        row = await self.repo.get(tenant_id=tenant_id)
        return to_gps_settings_response(row)

    async def save(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        data: GpsSettingsPutRequest,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> GpsSettingsResponse:
        row = await self.repo.get_or_create(tenant_id=tenant_id)
        alt_wert = _settings_snapshot(row)

        row.gps_addon_aktiv = data.gps_addon_aktiv
        row.gps_modus = data.gps_modus
        row.gps_default_radius_green_m = data.gps_default_radius_green_m
        row.gps_default_radius_yellow_m = data.gps_default_radius_yellow_m
        row.gps_max_accuracy_m = data.gps_max_accuracy_m
        row.gps_retention_days = data.gps_retention_days
        row.gps_sichtbar_admin = data.gps_sichtbar_admin
        row.gps_sichtbar_zentral_hr = data.gps_sichtbar_zentral_hr
        row.gps_sichtbar_abteilungsleiter = data.gps_sichtbar_abteilungsleiter
        row.gps_sichtbar_mitarbeiter_eigene = data.gps_sichtbar_mitarbeiter_eigene

        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="gps_settings_update",
            entitaet_typ=ENTITAET,
            entitaet_id=row.id,
            alt_wert=alt_wert,
            neuer_wert=_settings_snapshot(row),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return to_gps_settings_response(row)
