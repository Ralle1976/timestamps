"""
TimeStamps Backend - Kolonne Schemas
Pydantic schemas for Team management
"""
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List
from uuid import UUID

from .common import BaseSchema, TimestampSchema, TenantSchema, PaginatedResponse


# =============================================================================
# BASE SCHEMAS
# =============================================================================

class KolonneBase(BaseSchema):
    """Base Kolonne schema with common fields"""
    name: str = Field(..., min_length=1, max_length=200, description="Team name")
    beschreibung: Optional[str] = Field(None, description="Team description")
    kolonnenführer_id: Optional[UUID] = Field(None, description="Team leader ID")
    is_active: bool = Field(True, description="Is team active")


class KolonneCreate(KolonneBase):
    """Schema for creating a new Kolonne"""
    tenant_id: UUID = Field(..., description="Tenant ID")


class KolonneUpdate(BaseSchema):
    """Schema for updating a Kolonne"""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    beschreibung: Optional[str] = None
    kolonnenführer_id: Optional[UUID] = None
    is_active: Optional[bool] = None


class KolonneResponse(KolonneBase, TenantSchema, TimestampSchema):
    """Schema for Kolonne response"""
    id: UUID

    # Optional: Include related data
    kolonnenführer_name: Optional[str] = Field(None, description="Team leader name")
    mitarbeiter_count: Optional[int] = Field(None, description="Number of team members")

    model_config = ConfigDict(from_attributes=True)


class KolonneWithMembers(KolonneResponse):
    """Extended schema with full member list"""
    mitarbeiter: List[dict] = Field(default_factory=list, description="List of team members")


class KolonneList(BaseModel):
    """Schema for list of Kolonnen"""
    kolonnen: List[KolonneResponse]
    total: int

    model_config = ConfigDict(from_attributes=True)


# Alias for paginated response
KolonnePaginated = PaginatedResponse[KolonneResponse]
