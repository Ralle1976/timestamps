"""TimeStamps Backend - Zeitmodell Schemas (MS 7).

CRUD + Zuweisungen + Soll-Prognose fuer /api/v1/zeitmodelle. Konfiguration
ist bewusst ein freies dict: die fachliche Validierung macht
zeitmodell_service.pruefe_konfiguration (antwortet als 400, Liste).
"""
from datetime import date, datetime
from decimal import Decimal
from typing import Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field

ZeitmodellTyp = Literal["woche", "monat", "jahr", "saison", "gleitzeit"]


class ZeitmodellCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    typ: ZeitmodellTyp
    konfiguration: Dict[str, object]
    is_active: bool = True


class ZeitmodellUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    typ: Optional[ZeitmodellTyp] = None
    konfiguration: Optional[Dict[str, object]] = None
    is_active: Optional[bool] = None


class ZeitmodellResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    typ: ZeitmodellTyp
    konfiguration: Dict[str, object]
    is_active: bool


class ZuweisungCreate(BaseModel):
    mitarbeiter_id: UUID
    gueltig_von: date
    gueltig_bis: Optional[date] = None
    grund: Optional[str] = Field(default=None, max_length=500)


class ZuweisungUpdate(BaseModel):
    gueltig_von: Optional[date] = None
    gueltig_bis: Optional[date] = None
    clear_gueltig_bis: bool = False
    grund: Optional[str] = Field(default=None, max_length=500)


class ZuweisungResponse(BaseModel):
    id: UUID
    mitarbeiter_id: UUID
    zeitmodell_id: UUID
    gueltig_von: date
    gueltig_bis: Optional[date]
    grund: Optional[str]


class PrognoseRequest(BaseModel):
    mitarbeiter_id: UUID
    von: date
    bis: date


class PrognoseResponse(BaseModel):
    soll_stunden: Decimal
