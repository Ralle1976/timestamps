"""
TimeStamps Backend - MiLoG-Schemas

Pydantic-Response für den /milog/status-Endpoint (BP-014/015).
"""
from datetime import date
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from pydantic import Field

from .common import BaseSchema


class MiLoGStatusResponse(BaseSchema):
    """Ergebnis der MiLoG-Prüfung für einen Mitarbeiter/Zeitraum."""
    user_id: UUID
    von: date
    bis: date
    stundenlohn: Optional[Decimal] = Field(
        None, description="Effektiver Stundenlohn (EUR/h); NULL = nicht gepflegt"
    )
    mindestlohn: Decimal = Field(
        ..., description="Prüfschwelle (Tenant-Setting, Fallback globaler Default)"
    )
    unterschritten: bool = Field(
        ..., description="stundenlohn < mindestlohn (§2 MiLoG, BP-015)"
    )
    aufzeichnung_vollstaendig: bool = Field(
        ...,
        description="Jeder Stempel-Tag hat ein arbeitstag-Aggregat (§17 Abs. 1 MiLoG)",
    )
    hinweise: List[str] = Field(
        default_factory=list, description="Warnungen/Hinweise der Prüfung"
    )
