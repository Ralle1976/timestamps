"""
TimeStamps Backend - Arbeitszeitkalender Schemas
Pydantic schemas for the tenant-wide soll work-time calendar
(eigenes Schema-File: app/models/schemas.py ist >400 Zeilen)
"""
from datetime import datetime, date
from decimal import Decimal
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .common import BaseSchema, TimestampSchema, TenantSchema

Wochentag = Literal["mo", "di", "mi", "do", "fr", "sa", "so"]


# =============================================================================
# CALENDAR (PUT / GET)
# =============================================================================

class ArbeitszeitkalenderPutRequest(BaseSchema):
    """Kalender setzen/aktualisieren (Admin, Upsert)"""
    arbeitstage: List[Wochentag] = Field(
        ...,
        min_length=1,
        description="Working days, e.g. ['mo','di','mi','do','fr']",
    )
    soll_wochenstunden: Decimal = Field(
        ...,
        gt=0,
        le=60,
        description="Target hours per week (> 0, <= 60)",
    )
    gueltig_ab: Optional[date] = Field(
        None,
        description="Validity start; defaults to today",
    )

    @field_validator("arbeitstage")
    @classmethod
    def keine_doppelten_tage(cls, v: List[str]) -> List[str]:
        if len(set(v)) != len(v):
            raise ValueError("arbeitstage darf jeden Wochentag höchstens einmal enthalten")
        return v


class ArbeitszeitkalenderResponse(TimestampSchema, TenantSchema):
    """Aktiver Kalender eines Tenants (tages_soll abgeleitet)"""
    id: UUID
    arbeitstage: List[str]
    soll_wochenstunden: Decimal
    tages_soll: Decimal
    gueltig_ab: date

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# HOLIDAYS (POST / DELETE)
# =============================================================================

class FeiertagCreateRequest(BaseSchema):
    """Feiertag anlegen (Admin)"""
    datum: date
    bezeichnung: Optional[str] = Field(None, max_length=200)


class FeiertagResponse(BaseSchema):
    """Feiertag eines Tenants"""
    id: UUID
    tenant_id: UUID
    datum: date
    bezeichnung: Optional[str]
    halber_tag: bool = False
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# FEIERTAGSVORSCHLAG + IMPORT (DACH-KALENDER)
# =============================================================================

class FeiertagVorschlagResponse(BaseModel):
    """Ein Vorschlags-Eintrag aus dem DACH-Feiertagskalender"""
    datum: date
    bezeichnung: str
    halber_tag: bool = False


class FeiertagsImportRequest(BaseSchema):
    """Feiertage einer Region für ein Jahr in den Tenant importieren"""
    region: str = Field(..., min_length=2, max_length=10)
    jahr: int = Field(..., ge=2000, le=2100)


class FeiertagsImportResponse(BaseSchema):
    """Ergebnis des Bulk-Imports (idempotent: nur fehlende Daten angelegt)"""
    region: str
    jahr: int
    importiert: int
    gesamt: int


# =============================================================================
# COMBINED READ
# =============================================================================

class KalenderMitFeiertagenResponse(BaseModel):
    """GET-Response: aktiver Kalender + Feiertagsliste des Tenants"""
    kalender: ArbeitszeitkalenderResponse
    feiertage: List[FeiertagResponse]

    model_config = ConfigDict(from_attributes=True)
