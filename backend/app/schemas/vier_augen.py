"""
TimeStamps Backend - Vier-Augen-Freigaben (MS 4)
Pydantic schemas for /api/v1/vier-augen

Ablauf: anfordern -> entscheiden (nur eine zweite Person kann freigeben;
DB-CHECK check_vier_augen_fremd erzwingt freigegeben_von != angefordert_von)
-> ausfuehren.
"""
from datetime import datetime
from enum import Enum
from typing import Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.vier_augen import VIER_AUGEN_AKTIONEN, VIER_AUGEN_STATUS


class VierAugenAktion(str, Enum):
    sammel_storno = "sammel_storno"
    export_wiedereroeffnung = "export_wiedereroeffnung"
    satz_aenderung = "satz_aenderung"
    dsgvo_anonymisierung = "dsgvo_anonymisierung"
    mfa_reset = "mfa_reset"  # MS 7: Pflicht-2FA-Reset (4-Augen)


class VierAugenStatus(str, Enum):
    offen = "offen"
    freigegeben = "freigegeben"
    abgelehnt = "abgelehnt"
    abgelaufen = "abgelaufen"


class FreigabeAnfordern(BaseModel):
    aktion: VierAugenAktion
    ziel_referenz: Dict[str, object] = Field(
        description="Ziel der Aktion, z.B. {'zeitraum_von': ..., 'mitarbeiter_id': ...}"
    )
    payload: Optional[Dict[str, object]] = Field(
        default=None,
        description="Aktionsspezifische Daten fuer die Ausfuehrung",
    )
    grund: str = Field(min_length=1, max_length=1000, description="Nachweis fuer GoBD")

    @field_validator("grund")
    @classmethod
    def _grund_nicht_leer(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("grund darf nicht nur Leerzeichen enthalten")
        return value


class FreigabeEntscheidung(BaseModel):
    """Zweite Person entscheidet: freigegeben oder abgelehnt."""
    entscheidung: Literal["freigegeben", "abgelehnt"]
    ablehnungsgrund: Optional[str] = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _ablehnung_braucht_grund(self):
        if self.entscheidung == "abgelehnt" and not (self.ablehnungsgrund or "").strip():
            raise ValueError("ablehnungsgrund ist bei einer Ablehnung Pflicht")
        if self.entscheidung == "freigegeben" and self.ablehnungsgrund:
            raise ValueError("ablehnungsgrund gehoert nicht zu einer Freigabe")
        return self


class FreigabeResponse(BaseModel):
    id: UUID
    aktion: VierAugenAktion
    ziel_referenz: Dict[str, object]
    payload: Optional[Dict[str, object]] = None
    grund: str
    angefordert_von: Optional[UUID] = None
    freigegeben_von: Optional[UUID] = None
    antragsteller_name: Optional[str] = None
    freigeber_name: Optional[str] = None
    status: VierAugenStatus
    ablehnungsgrund: Optional[str] = None
    ausfuehrung_ergbnis: Optional[str] = None
    angefordert_am: datetime
    entschieden_am: Optional[datetime] = None
    ablauf_am: datetime


class FreigabeListeResponse(BaseModel):
    """Offene und beendete Anforderung des Mandanten."""
    anforderungen: List[FreigabeResponse] = Field(default_factory=list)


class FreigabeAusfuehrungResponse(BaseModel):
    """Ergebnis der ausgefuehrten Aktion (nach Freigabe durch die 2. Person)."""
    freigabe: FreigabeResponse
    ergebnis: Dict[str, object] = Field(
        description="Fachliche Ausgabe, z.B. Anzahl gestornoser Eintraege"
    )
