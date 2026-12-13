"""
TimeStamps Backend - Auftrags-Leistungen Schemas (MS 6)

API-Schemas fuer den GAEB-Import in auftrag_leistungen.
"""
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AuftragLeistungResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pos_nummer: Optional[str] = None
    art: str
    kurztext: Optional[str] = None
    langtext: Optional[str] = None
    menge: Optional[float] = None
    einheit: Optional[str] = None
    einzelpreis: Optional[float] = None
    gesamtpreis_netto: Optional[float] = None
    quelle: str
    gaeb_phase: Optional[str] = None
    import_lauf_id: Optional[UUID] = None


class GaebImportErgebnis(BaseModel):
    """Rueckmeldung eines GAEB-Import-Laufs (Replace-Semantik)."""

    auftrag_id: UUID
    quelle: str
    gaeb_phase: str
    import_lauf_id: UUID
    importierte_positionen: int
    importierte_titel: int
    warnings: List[str] = Field(default_factory=list)
    geleert_altbestand: int
