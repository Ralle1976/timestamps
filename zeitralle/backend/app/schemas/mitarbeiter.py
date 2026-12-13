"""
TimeStamps Backend - Mitarbeiter Schemas
Pydantic schemas for Employee/User management
"""
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Optional, List
from uuid import UUID

from .common import BaseSchema, TimestampSchema, TenantSchema, PaginatedResponse
from app.models.rollen import MitarbeiterRolle  # noqa: F401 (re-export)


# =============================================================================
# BASE SCHEMAS
# =============================================================================


# =============================================================================
# BASE SCHEMAS
# =============================================================================

class MitarbeiterBase(BaseSchema):
    """Base Mitarbeiter schema with common fields"""
    email: EmailStr = Field(..., description="Employee email address")
    name: str = Field(..., min_length=1, max_length=200, description="Full name")
    vorname: Optional[str] = Field(None, max_length=100, description="First name")
    nachname: Optional[str] = Field(None, max_length=100, description="Last name")
    personalnummer: Optional[str] = Field(None, max_length=50, description="Personnel number")
    telefon: Optional[str] = Field(None, max_length=50, description="Phone number")
    rolle: MitarbeiterRolle = Field(MitarbeiterRolle.MITARBEITER, description="Employee role")
    kolonne_id: Optional[UUID] = Field(None, description="Default team ID")
    is_active: bool = Field(True, description="Is employee active")


class MitarbeiterCreate(MitarbeiterBase):
    """Schema for creating a new Mitarbeiter"""
    tenant_id: UUID = Field(..., description="Tenant ID")
    auth_user_id: Optional[UUID] = Field(None, description="Optional legacy external Auth User ID")


class MitarbeiterUpdate(BaseSchema):
    """Schema for updating a Mitarbeiter"""
    email: Optional[EmailStr] = None
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    vorname: Optional[str] = Field(None, max_length=100)
    nachname: Optional[str] = Field(None, max_length=100)
    personalnummer: Optional[str] = Field(None, max_length=50)
    telefon: Optional[str] = Field(None, max_length=50)
    rolle: Optional[MitarbeiterRolle] = None
    kolonne_id: Optional[UUID] = None
    is_active: Optional[bool] = None


class MitarbeiterResponse(MitarbeiterBase, TenantSchema, TimestampSchema):
    """Schema for Mitarbeiter response"""
    id: UUID
    auth_user_id: Optional[UUID] = None

    # Optional: Include related kolonne info
    kolonne_name: Optional[str] = Field(None, description="Team name if assigned")

    model_config = ConfigDict(from_attributes=True)


class MitarbeiterList(BaseModel):
    """Schema for list of Mitarbeiter"""
    mitarbeiter: List[MitarbeiterResponse]
    total: int

    model_config = ConfigDict(from_attributes=True)


# Alias for paginated response
MitarbeiterPaginated = PaginatedResponse[MitarbeiterResponse]
