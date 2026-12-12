"""
TimeStamps Backend - Auftrag Schemas
Pydantic schemas for Project/Job management
"""
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List
from datetime import datetime, date
from decimal import Decimal
from uuid import UUID
from enum import Enum

from .common import BaseSchema, TimestampSchema, TenantSchema, PaginatedResponse


# =============================================================================
# ENUMS
# =============================================================================

class AuftragStatus(str, Enum):
    """Project status"""
    AKTIV = "aktiv"
    PAUSIERT = "pausiert"
    ABGESCHLOSSEN = "abgeschlossen"
    ARCHIVIERT = "archiviert"


# =============================================================================
# BASE SCHEMAS
# =============================================================================

class AuftragBase(BaseSchema):
    """Base Auftrag schema with common fields"""
    name: str = Field(..., min_length=1, max_length=200, description="Project name")
    nummer: Optional[str] = Field(None, max_length=100, description="Project number")
    beschreibung: Optional[str] = Field(None, description="Project description")
    kunde: Optional[str] = Field(None, max_length=200, description="Client name")
    adresse: Optional[str] = Field(None, description="Project address")
    start_datum: Optional[date] = Field(None, description="Project start date")
    ende_datum: Optional[date] = Field(None, description="Project end date")
    status: AuftragStatus = Field(AuftragStatus.AKTIV, description="Project status")
    budget_stunden: Optional[Decimal] = Field(None, ge=0, description="Budgeted hours")
    is_active: bool = Field(True, description="Is project active")


class AuftragCreate(AuftragBase):
    """Schema for creating a new Auftrag"""
    tenant_id: UUID = Field(..., description="Tenant ID")


class AuftragUpdate(BaseSchema):
    """Schema for updating an Auftrag"""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    nummer: Optional[str] = Field(None, max_length=100)
    beschreibung: Optional[str] = None
    kunde: Optional[str] = Field(None, max_length=200)
    adresse: Optional[str] = None
    start_datum: Optional[date] = None
    ende_datum: Optional[date] = None
    status: Optional[AuftragStatus] = None
    budget_stunden: Optional[Decimal] = Field(None, ge=0)
    is_active: Optional[bool] = None


class AuftragResponse(AuftragBase, TenantSchema, TimestampSchema):
    """Schema for Auftrag response"""
    id: UUID

    # Optional: Include statistics
    gesamt_stunden: Optional[Decimal] = Field(None, description="Total hours logged")
    verbleibende_stunden: Optional[Decimal] = Field(None, description="Remaining hours")

    model_config = ConfigDict(from_attributes=True)


class AuftragWithStats(AuftragResponse):
    """Extended schema with detailed statistics"""
    mitarbeiter_count: int = Field(0, description="Number of employees working on project")
    letzte_aktivitaet: Optional[datetime] = Field(None, description="Last activity timestamp")


class AuftragList(BaseModel):
    """Schema for list of Aufträge"""
    auftraege: List[AuftragResponse]
    total: int

    model_config = ConfigDict(from_attributes=True)


# Alias for paginated response
AuftragPaginated = PaginatedResponse[AuftragResponse]
