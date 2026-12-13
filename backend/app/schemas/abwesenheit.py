"""
TimeStamps Backend - Abwesenheit Schemas (MS 12)

Pydantic-Schemas für den mandant-pflegbaren Abwesenheitskatalog und
Betriebsferien. Eigenes Schema-File (app/models/schemas.py ist >400
Zeilen); Konventionen wie app/schemas/arbeitszeitkalender.py.
"""
from datetime import datetime, date
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from .common import BaseSchema, TimestampSchema, TenantSchema

Kategorie = Literal["urlaub", "krank", "bildung", "schutz", "ausgleich", "sonstiges"]


# =============================================================================
# ABWESENHEITSKATALOG
# =============================================================================

class AbwesenheitsartResponse(TimestampSchema, TenantSchema):
    """Katalog-Eintrag: Antragstyp mit Workflow-Flags und Rechtshinweis"""
    id: UUID
    code: str
    bezeichnung: str
    kategorie: Kategorie
    genehmigung_noetig: bool
    aktiv: bool
    max_tage_jahr: Optional[int]
    bezahlt: bool
    farbe: Optional[str]
    hinweis: Optional[str]


class AbwesenheitsartCreateRequest(BaseSchema):
    """Neuen Katalog-Eintrag anlegen (Admin)"""
    code: str = Field(
        ...,
        pattern=r"^[a-z][a-z0-9_]{1,39}$",
        description="Stable code carried by antrag.typ (urlaub, krank, ...)",
    )
    bezeichnung: str = Field(..., min_length=2, max_length=200)
    kategorie: Kategorie
    genehmigung_noetig: bool = True
    max_tage_jahr: Optional[int] = Field(None, ge=1, le=366)
    bezahlt: bool = True
    farbe: Optional[str] = Field(None, max_length=20)
    hinweis: Optional[str] = Field(None, max_length=500)


class AbwesenheitsartUpdateRequest(BaseSchema):
    """Katalog-Eintrag ändern (Admin); code ist stabil und bleibt"""
    bezeichnung: Optional[str] = Field(None, min_length=2, max_length=200)
    kategorie: Optional[Kategorie] = None
    genehmigung_noetig: Optional[bool] = None
    aktiv: Optional[bool] = None
    max_tage_jahr: Optional[int] = Field(None, ge=1, le=366)
    bezahlt: Optional[bool] = None
    farbe: Optional[str] = Field(None, max_length=20)
    hinweis: Optional[str] = Field(None, max_length=500)


# =============================================================================
# BETRIEBSFERIEN
# =============================================================================

class BetriebsferienCreateRequest(BaseSchema):
    """Betriebsferien anlegen (Admin); Überlappung → 409"""
    von_datum: date
    bis_datum: date
    bezeichnung: str = Field("Betriebsferien", min_length=2, max_length=200)


class BetriebsferienResponse(BaseModel):
    """Betriebsferien eines Tenants"""
    id: UUID
    tenant_id: UUID
    von_datum: date
    bis_datum: date
    bezeichnung: str
    jahr: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class JahresKatalogResponse(BaseModel):
    """GET-Response: Katalog + Betriebsferien eines Jahres"""
    katalog: List[AbwesenheitsartResponse]
    betriebsferien: List[BetriebsferienResponse]
