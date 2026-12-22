"""
TimeStamps Backend - Arbeitszeitkonto/Ist-Abgleich Schemas

Pydantic-Schemas für die arbeitszeitkonto-Router-Endpunkte
(Tagesabruf, Monatsabgleich, Recalc).
"""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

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


class KontoBewegungResponse(BaseSchema):
    """GoBD-Ledger-Buchung auf Ueberstunden- oder Urlaubskonto."""

    id: UUID
    tenant_id: UUID
    user_id: UUID
    konto_typ: Literal["ueberstunden", "urlaub"]
    vorgangsart: Literal["auszahlung", "korrektur", "uebertrag", "verfall", "storno"]
    betrag: Decimal
    periode_jahr: int
    periode_monat: Optional[int] = None
    gueltig_am: date
    grund: str
    storniert_bewegung_id: Optional[UUID] = None
    lohn_export_batch_id: Optional[UUID] = None
    actor_user_id: Optional[UUID] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


def runde_auf_ledger(betrag: Decimal) -> Decimal:
    """Betrag in der Genauigkeit, in der der Ledger ihn speichert (zwei Dezimalen)."""
    try:
        return betrag.quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise ValueError("betrag ist zu groß für das Konto") from exc


def pruefe_bewegung_vorzeichen(vorgangsart: str, betrag: Decimal) -> None:
    """Erzwingt das fachlich gueltige Vorzeichen je Vorgangsart."""
    if vorgangsart == "auszahlung" and betrag >= 0:
        raise ValueError("Auszahlung muss negativ sein (z. B. -8,00 statt +8,00)")
    if vorgangsart == "verfall" and betrag >= 0:
        raise ValueError("Verfall muss negativ sein (z. B. -2,00 statt +2,00)")
    if vorgangsart == "uebertrag" and betrag <= 0:
        raise ValueError("Übertrag muss positiv sein (z. B. +2,00 statt -2,00)")


class ArbeitszeitkontoBewegungCreateRequest(BaseSchema):
    """Ueberstunden-Auszahlung (-) oder -Korrektur (+/- Stunden != 0)."""

    user_id: UUID
    vorgangsart: Literal["auszahlung", "korrektur"]
    betrag: Decimal
    gueltig_am: date
    periode_jahr: Optional[int] = Field(None, ge=2000, le=2100)
    periode_monat: Optional[int] = Field(None, ge=1, le=12)
    grund: str = Field(..., min_length=3, max_length=500)

    @field_validator("betrag")
    @classmethod
    def _betrag_nonzero(cls, v: Decimal) -> Decimal:
        # geprueft wird der gespeicherte Wert: 0,004 waere im Ledger eine Nullbuchung
        if runde_auf_ledger(v) == 0:
            raise ValueError("betrag darf nicht 0 sein")
        return v

    @model_validator(mode="after")
    def _vorzeichen_gueltig(self) -> "ArbeitszeitkontoBewegungCreateRequest":
        pruefe_bewegung_vorzeichen(self.vorgangsart, self.betrag)
        return self

    @field_validator("grund")
    @classmethod
    def _clean_grund(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("grund muss mindestens 3 Zeichen haben")
        return cleaned


class KontoBewegungStornoRequest(BaseSchema):
    """Pflichtbegruendung fuer Gegenbuchung (GoBD-Storno)."""

    grund: str = Field(..., min_length=3, max_length=500)

    @field_validator("grund")
    @classmethod
    def _clean_grund(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("grund muss mindestens 3 Zeichen haben")
        return cleaned


class ArbeitszeitkontoMonatSummary(BaseSchema):
    monat: date
    soll_stunden: Decimal
    ist_stunden: Decimal
    saldo_stunden: Decimal
    urlaub_stunden: Decimal
    krank_stunden: Decimal


class ArbeitszeitkontoUebersichtResponse(BaseSchema):
    """Kumulativer Ueberstunden-Stand inkl. Ledger-Bewegungen."""

    user_id: UUID
    jahr: Optional[int] = None
    soll_stunden_gesamt: Decimal
    ist_stunden_gesamt: Decimal
    erarbeitet_saldo_stunden: Decimal
    bewegungen_summe_stunden: Decimal
    aktueller_saldo_stunden: Decimal
    monate: List[ArbeitszeitkontoMonatSummary] = Field(default_factory=list)
    bewegungen: List[KontoBewegungResponse] = Field(default_factory=list)
