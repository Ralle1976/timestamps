"""
TimeStamps Backend - Schemas fuer Auftrags-Inbound (MS 5)
"""
import re
from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

_SLUG = re.compile(r"^[a-zA-Z0-9\-_.]+$")
_NUMMER = re.compile(r"^[a-zA-Z0-9\-_]+$")

Status = Literal["aktiv", "pausiert", "abgeschlossen", "archiviert"]


class SyncAuftragEintrag(BaseModel):
    """Ein Auftrag aus dem Herkunftssystem."""

    extern_id: str = Field(..., min_length=1, max_length=120)
    name: str = Field(..., min_length=1, max_length=500)
    nummer: Optional[str] = Field(None, max_length=100)
    beschreibung: Optional[str] = Field(None, max_length=2000)
    kunde: Optional[str] = Field(None, max_length=500)
    adresse: Optional[str] = Field(None, max_length=500)
    start_datum: Optional[date] = None
    ende_datum: Optional[date] = None
    status: Optional[Status] = None

    @field_validator("name", "kunde", "adresse", "beschreibung")
    @classmethod
    def _ohne_html(cls, wert: Optional[str]) -> Optional[str]:
        if wert is None:
            return wert
        return re.sub(r"<[^>]+>", "", wert).strip()

    @field_validator("nummer")
    @classmethod
    def _nummer_format(cls, wert: Optional[str]) -> Optional[str]:
        if wert is None:
            return wert
        if not _NUMMER.match(wert):
            raise ValueError(
                "Nummer darf nur Buchstaben, Zahlen, Bindestrich und Unterstrich enthalten"
            )
        return wert


class OrderSyncRequest(BaseModel):
    """Webhook-/Pull-Payload; `extern_quelle` trennt die Herkunftssysteme."""

    extern_quelle: str = Field(..., min_length=1, max_length=50)
    auftraege: List[SyncAuftragEintrag] = Field(..., min_length=1, max_length=500)

    @field_validator("extern_quelle")
    @classmethod
    def _quelle_format(cls, wert: str) -> str:
        if not _SLUG.match(wert):
            raise ValueError(
                "extern_quelle darf nur Buchstaben, Zahlen, '-', '_' und '.' enthalten"
            )
        return wert


class OrderSyncErgebnis(BaseModel):
    referenz: str
    status: Literal["angelegt", "aktualisiert", "unveraendert", "fehler"]
    auftrag_id: Optional[str] = None
    aenderungen: List[str] = Field(default_factory=list)
    fehler: Optional[str] = None


class OrderSyncResponse(BaseModel):
    api_version: str = "v1"
    extern_quelle: str
    anzahl: dict
    ergebnisse: List[OrderSyncErgebnis]


class ImportZeileVorschau(BaseModel):
    zeilennummer: int
    name: str
    nummer: str
    kunde: str
    adresse: str
    start_datum: Optional[str] = None
    ende_datum: Optional[str] = None
    status: str
    aktion: Literal["anlegen", "aktualisieren", "fehler"]
    hinweis: Optional[str] = None
    fehler: List[str] = Field(default_factory=list)


class ImportVorschau(BaseModel):
    api_version: str = "v1"
    dateiname: str
    zeilen: List[ImportZeileVorschau]
    anzahl: dict


class ImportErgebnis(BaseModel):
    api_version: str = "v1"
    angelegt: int
    aktualisiert: int
    fehler: int
