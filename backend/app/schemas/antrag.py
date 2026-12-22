"""
TimeStamps Backend - Antrag Schemas
Pydantic schemas for Request management (Urlaub, Krank, etc.)
"""
from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Optional, List
from datetime import datetime, date
from decimal import Decimal
from uuid import UUID
from enum import Enum

from .common import BaseSchema, TimestampSchema, TenantSchema, PaginatedResponse


# =============================================================================
# ENUMS
# =============================================================================

class AntragTyp(str, Enum):
    """Request types"""
    URLAUB = "urlaub"
    KRANK = "krank"
    GLEITZEIT = "gleitzeit"
    SONDERURLAUB = "sonderurlaub"
    UNBEZAHLT = "unbezahlt"


class AntragStatus(str, Enum):
    """Request status"""
    OFFEN = "offen"
    GENEHMIGT = "genehmigt"
    ABGELEHNT = "abgelehnt"
    ZURUECKGEZOGEN = "zurückgezogen"
    STORNIERT = "storniert"


# =============================================================================
# BASE SCHEMAS
# =============================================================================

class AntragBase(BaseSchema):
    """Base Antrag schema with common fields"""
    typ: AntragTyp = Field(..., description="Type of request")
    von_datum: date = Field(..., description="Start date")
    bis_datum: date = Field(..., description="End date")
    grund: Optional[str] = Field(None, max_length=500, description="Reason for request")

    @field_validator('bis_datum')
    @classmethod
    def validate_dates(cls, v, info):
        if 'von_datum' in info.data and v < info.data['von_datum']:
            raise ValueError('bis_datum must be after or equal to von_datum')
        return v


class AntragCreate(AntragBase):
    """Schema for creating a new Antrag"""
    tenant_id: UUID = Field(..., description="Tenant ID")
    user_id: UUID = Field(..., description="Employee ID making the request")


class AntragUpdate(BaseSchema):
    """Schema for updating an Antrag (mainly for status changes)"""
    typ: Optional[AntragTyp] = None
    von_datum: Optional[date] = None
    bis_datum: Optional[date] = None
    grund: Optional[str] = Field(None, max_length=500)
    status: Optional[AntragStatus] = None


class AntragApproval(BaseSchema):
    """Schema for approving/rejecting an Antrag"""
    status: AntragStatus = Field(..., description="New status: genehmigt or abgelehnt")
    ablehnungsgrund: Optional[str] = Field(None, max_length=500, description="Reason for rejection")

    @field_validator('status')
    @classmethod
    def validate_status(cls, v):
        if v not in [AntragStatus.GENEHMIGT, AntragStatus.ABGELEHNT]:
            raise ValueError('status must be genehmigt or abgelehnt')
        return v


# =============================================================================
# RESPONSE SCHEMAS
# =============================================================================

class AntragResponse(AntragBase, TenantSchema, TimestampSchema):
    """Schema for Antrag response"""
    id: UUID
    user_id: UUID
    dauer_stunden: Optional[Decimal] = Field(None, description="Calculated duration in hours")
    status: AntragStatus = Field(AntragStatus.OFFEN, description="Request status")
    genehmigt_von: Optional[UUID] = Field(None, description="ID of approver")
    genehmigt_am: Optional[datetime] = Field(None, description="Approval timestamp")
    ablehnungsgrund: Optional[str] = Field(None, description="Reason for rejection")

    # Optional: Include related data
    user_name: Optional[str] = Field(None, description="Employee name")
    genehmigt_von_name: Optional[str] = Field(None, description="Approver name")

    model_config = ConfigDict(from_attributes=True)


class AntragWithDetails(AntragResponse):
    """Extended schema with full employee details"""
    user_email: Optional[str] = None
    user_telefon: Optional[str] = None
    user_kolonne_name: Optional[str] = None


class AntragApprovalResponse(BaseModel):
    """Schema for approval/rejection response"""
    success: bool = True
    message: str
    antrag: AntragResponse

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# LIST & STATISTICS SCHEMAS
# =============================================================================

class AntragList(BaseModel):
    """Schema for list of Anträge"""
    antraege: List[AntragResponse]
    total: int

    model_config = ConfigDict(from_attributes=True)


class AntragStatistics(BaseModel):
    """Schema for request statistics"""
    total_antraege: int
    offen: int
    genehmigt: int
    abgelehnt: int
    zurueckgezogen: int
    urlaub_tage_genommen: Decimal
    krank_tage: Decimal
    year: int

    model_config = ConfigDict(from_attributes=True)


# Alias for paginated response
AntragPaginated = PaginatedResponse[AntragResponse]
