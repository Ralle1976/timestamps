"""
TimeStamps Backend - Arbeitszeitkonto/Ist-Abgleich Schemas

Pydantic-Schemas für die arbeitszeitkonto-Router-Endpunkte
(Tagesabruf, Monatsabgleich, Recalc).
"""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .common import BaseSchema


class ArbeitstagResponse(BaseSchema):
    """Ein Tagesaggregat des Ist-Abgleichs (D1)."""
    id: UUID
    tenant_id: UUID
    user_id: UUID
    tag: date
    schicht_start: Optional[datetime]
    schicht_ende: Optional[datetime]
    weitere_schichten: Optional[List[Dict[str, Any]]]
    pausen: Optional[List[Dict[str, Any]]]
    brutto_sek: int
    pausen_sek: int
    netto_sek: int
    netto_gerundet_sek: int
    rundung_typ: str
    soll_stunden: Decimal
    saldierung_typ: str
    quelle: str
    anomalien: Optional[List[str]]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MonatsAbgleichResponse(BaseSchema):
    """Soll/Ist/Saldo eines Monats aus den arbeitstag-Zeilen."""
    monat: date
    user_id: UUID
    soll_stunden: Decimal
    ist_stunden: Decimal
    saldo_stunden: Decimal = Field(
        ..., description="ist_stunden - soll_stunden (Überstunden positiv)"
    )
    urlaub_stunden: Decimal
    krank_stunden: Decimal
    tage: int


class RecalcRequest(BaseSchema):
    """Ist-Abgleich-Recalc für einen Benutzer-Zeitraum (Admin)."""
    user_id: UUID = Field(..., description="mitarbeiter.id des Betroffenen")
    von: date
    bis: date
    grund: str = Field(
        ..., min_length=3, max_length=500,
        description="Pflicht-Begründung (GoBD-Nachvollziehbarkeit)",
    )

    @model_validator(mode="after")
    def zeitraum_gueltig(self) -> "RecalcRequest":
        if self.von > self.bis:
            raise ValueError("von muss vor oder gleich bis sein")
        return self


class RecalcResponse(BaseModel):
    """Zusammenfassung des ausgeführten Recalc inkl. ArbZG-Erweiterungs-Check."""
    von: date
    bis: date
    tage: int
    monate: List[date]
    # ArbZG §3 Abs. 2 / §6 / §9 / §11 auf arbeitstag-Basis (WARN/HINWEIS,
    # nie blockierend); leer, wenn der Check nicht ausführbar war.
    warnungen: List[str] = Field(default_factory=list)
    hinweise: List[str] = Field(default_factory=list)
