"""
TimeStamps Backend - DATEV Schemas (MS 6)
"""
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DatevEinstellungenRequest(BaseModel):
    """client_secret wird nie zurueckgegeben (write-only)."""

    client_id: str = Field(min_length=4, max_length=255)
    client_secret: str = Field(min_length=8, max_length=512)
    customer_id: str = Field(min_length=1, max_length=64)
    umgebung: str = Field(pattern="^(sandbox|produktion)$")
    token_url: Optional[str] = None
    upload_url: Optional[str] = None


class DatevStatusResponse(BaseModel):
    konfiguriert: bool
    umgebung: Optional[str] = None
    client_id: Optional[str] = None
    customer_id: Optional[str] = None
    token_url: Optional[str] = None
    upload_url: Optional[str] = None
    zertifizierung: str = (
        "DATEV-Zertifizierung offen: Live-Uploads erst nach Freigabe "
        "durch DATEV (sandbox Moeglichkeit siehe docs/ms6-*.md)."
    )
