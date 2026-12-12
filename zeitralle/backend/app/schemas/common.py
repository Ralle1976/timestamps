"""
TimeStamps Backend - Common Schemas
Shared schemas for pagination, responses, etc.
"""
from pydantic import BaseModel, Field, ConfigDict
from typing import Generic, TypeVar, List, Optional, Any
from datetime import datetime
from uuid import UUID


# =============================================================================
# PAGINATION
# =============================================================================

class PaginationParams(BaseModel):
    """Pagination parameters for list endpoints"""
    skip: int = Field(0, ge=0, description="Number of records to skip")
    limit: int = Field(50, ge=1, le=100, description="Maximum number of records to return")


DataT = TypeVar('DataT')

class PaginatedResponse(BaseModel, Generic[DataT]):
    """Generic paginated response"""
    data: List[DataT]
    total: int = Field(..., description="Total number of records")
    skip: int = Field(..., description="Number of records skipped")
    limit: int = Field(..., description="Maximum number of records returned")

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# STANDARD RESPONSES
# =============================================================================

class SuccessResponse(BaseModel):
    """Standard success response"""
    success: bool = True
    message: str
    data: Optional[Any] = None


class ErrorResponse(BaseModel):
    """Standard error response"""
    success: bool = False
    error: str
    detail: Optional[str] = None
    error_code: Optional[str] = None


# =============================================================================
# BASE SCHEMAS
# =============================================================================

class BaseSchema(BaseModel):
    """Base schema with common fields"""
    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        str_strip_whitespace=True
    )


class TimestampSchema(BaseSchema):
    """Schema with timestamp fields"""
    created_at: datetime
    updated_at: datetime


class TenantSchema(BaseSchema):
    """Schema with tenant_id field"""
    tenant_id: UUID
