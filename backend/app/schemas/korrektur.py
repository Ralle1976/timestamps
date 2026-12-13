"""Pydantic-Schemas fuer den Nachkorrektur-Workflow (MS3).

Der Original-Stempel ist unveraenderlich. Ein Antrag beschreibt genau EINE
Aenderung (timestamp, typ oder notiz) plus Pflichtbegruendung. Die Bewertung
(ArbZG-Auswirkung) liefert der Server, damit die Sachbearbeiter-Inbox nicht
auf Client-Logik angewiesen ist.
"""
from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

KorrekturFeld = Literal["timestamp", "typ", "notiz"]
KorrekturStatus = Literal[
    "offen", "rueckfrage", "gegenvorschlag", "freigegeben", "abgelehnt", "zurueckgezogen"
]


def _sanitize_text(value: Optional[str]) -> Optional[str]:
    """HTML entfernen, trimmen - gleiche Regel wie in den uebrigen Schemas."""
    import re

    if value is None:
        return value
    value = re.sub(r"<[^>]+>", "", value)
    return value.strip()


class KorrekturCreateRequest(BaseModel):
    """Antrag des Mitarbeiters auf Aenderung eines eigenen Eintrags."""

    zeiteintrag_id: UUID
    feld: KorrekturFeld
    # timestamp: ISO-8601 mit Zeitzone; typ: kommen/gehen/...; notiz: Text
    neuer_wert: Any
    grund: str = Field(..., min_length=5, max_length=1000)

    @field_validator("grund")
    @classmethod
    def sanitize_grund(cls, v: str) -> str:
        return _sanitize_text(v) or ""

    @model_validator(mode="after")
    def validate_neuer_wert(self) -> "KorrekturCreateRequest":
        if self.feld == "notiz":
            if not isinstance(self.neuer_wert, str):
                raise ValueError("neuer_wert muss bei feld='notiz' ein Text sein")
            text = _sanitize_text(self.neuer_wert) or ""
            if len(text) > 500:
                raise ValueError("Notiz darf maximal 500 Zeichen haben")
            self.neuer_wert = text
        elif self.feld == "typ":
            erlaubt = {"kommen", "gehen", "pause_start", "pause_ende", "dienstgang"}
            if self.neuer_wert not in erlaubt:
                raise ValueError(f"neuer_wert muss einer von {sorted(erlaubt)} sein")
        elif self.feld == "timestamp":
            if not isinstance(self.neuer_wert, str):
                raise ValueError(
                    "neuer_wert muss bei feld='timestamp' ein ISO-8601-String sein"
                )
            try:
                datetime.fromisoformat(self.neuer_wert.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError("neuer_wert ist kein gueltiger ISO-8601-Zeitstempel") from exc
        return self


class KorrekturEntscheidungRequest(BaseModel):
    """Freigabe oder Ablehnung durch den Sachbearbeiter."""

    notiz: Optional[str] = Field(None, max_length=1000)

    @field_validator("notiz")
    @classmethod
    def sanitize_notiz(cls, v: Optional[str]) -> Optional[str]:
        return _sanitize_text(v)


class KorrekturAblehnungRequest(BaseModel):
    """Ablehnung: Begruendung ist Pflicht (der Mitarbeiter muss sie verstehen)."""

    begruendung: str = Field(..., min_length=5, max_length=1000)

    @field_validator("begruendung")
    @classmethod
    def sanitize_begruendung(cls, v: str) -> str:
        return _sanitize_text(v) or ""


class KorrekturRueckfrageRequest(BaseModel):
    """Rueckfrage des Sachbearbeiters an den Mitarbeiter."""

    frage: str = Field(..., min_length=5, max_length=1000)

    @field_validator("frage")
    @classmethod
    def sanitize_frage(cls, v: str) -> str:
        return _sanitize_text(v) or ""


class KorrekturAntwortRequest(BaseModel):
    """Antwort des Mitarbeiters auf eine Rueckfrage."""

    antwort: str = Field(..., min_length=2, max_length=1000)

    @field_validator("antwort")
    @classmethod
    def sanitize_antwort(cls, v: str) -> str:
        return _sanitize_text(v) or ""


class KorrekturGegenvorschlagRequest(BaseModel):
    """Gegenvorschlag des Sachbearbeiters ohne stilles Ueberschreiben."""

    vorgeschlagener_wert: Any
    grund: str = Field(..., min_length=5, max_length=1000)

    @field_validator("grund")
    @classmethod
    def sanitize_grund(cls, v: str) -> str:
        cleaned = _sanitize_text(v) or ""
        if len(cleaned) < 5:
            raise ValueError("Begruendung muss mindestens 5 Zeichen enthalten")
        return cleaned


class KorrekturGegenvorschlagAnnehmenRequest(BaseModel):
    """Annahme eines Gegenvorschlags durch den Mitarbeiter."""

    notiz: Optional[str] = Field(None, max_length=1000)

    @field_validator("notiz")
    @classmethod
    def sanitize_notiz(cls, v: Optional[str]) -> Optional[str]:
        return _sanitize_text(v)


class KorrekturGegenvorschlagAblehnenRequest(BaseModel):
    """Ablehnung eines Gegenvorschlags durch den Mitarbeiter."""

    grund: str = Field(..., min_length=5, max_length=1000)

    @field_validator("grund")
    @classmethod
    def sanitize_grund(cls, v: str) -> str:
        cleaned = _sanitize_text(v) or ""
        if len(cleaned) < 5:
            raise ValueError("Begruendung muss mindestens 5 Zeichen enthalten")
        return cleaned


class KorrekturZeiteintragKurz(BaseModel):
    """Der betroffene Eintrag, wie er aktuell in der DB steht."""

    id: Optional[UUID]
    typ: Optional[str]
    timestamp: Optional[datetime]
    timestamp_gerundet: Optional[datetime]
    notiz: Optional[str]
    is_storniert: bool
    herkunft: Optional[str]
    event_timezone: Optional[str] = None


class ArbZGWert(BaseModel):
    """Tagesbewertung vor/nach der Korrektur (Europe/Berlin)."""

    netto_stunden: float
    pausen_minuten: int
    max_ueberschreitung: bool
    pausen_pflicht_minuten: int
    pausen_fehlbetrag_minuten: int


class ArbZGWirkung(BaseModel):
    """Auswirkung der Korrektur auf ArbZG §3/§4/§5."""

    schweregrad: Literal["ok", "hinweis", "verstoss"]
    # Bewertung des Zustands VOR der Korrektur (Transparenz: behebt der
    # Antrag einen Verstoss oder erzeugt er einen?)
    vorher_schweregrad: Literal["ok", "hinweis", "verstoss"] = "ok"
    # Lokaler Kalendertag, auf den sich die Bewertung bezieht
    tag: Optional[date] = None
    vorher: Optional[ArbZGWert]
    nachher: Optional[ArbZGWert]
    regeln: List[str] = Field(default_factory=list)
    hinweise: List[str] = Field(default_factory=list)


class KorrekturAntragResponse(BaseModel):
    """Vollstaendiger Antrag inkl. Diff und ArbZG-Auswirkung."""

    id: UUID
    zeiteintrag_id: Optional[UUID]
    user_id: Optional[UUID]
    user_name: Optional[str]
    feld: str
    alt_wert: Dict[str, Any]
    neu_wert: Dict[str, Any]
    grund: str
    status: str
    rueckfrage: Optional[str]
    antwort: Optional[str]
    entscheidung_notiz: Optional[str]
    entschieden_von: Optional[UUID]
    entschieden_von_name: Optional[str]
    entschieden_am: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    diff: List[Dict[str, Any]] = Field(default_factory=list)
    arbzg: Optional[ArbZGWirkung] = None
    zeiteintrag: Optional[KorrekturZeiteintragKurz] = None
    korrigierter_eintrag_id: Optional[UUID] = None
    gegenvorschlag_wert: Optional[Dict[str, Any]] = None
    gegenvorschlag_grund: Optional[str] = None
    gegenvorschlag_von: Optional[UUID] = None
    gegenvorschlag_am: Optional[datetime] = None
    gegenvorschlag_von_name: Optional[str] = None


class KorrekturAntragListe(BaseModel):
    """Antwort von GET /korrekturen (eigene) und GET /korrekturen/inbox."""

    items: List[KorrekturAntragResponse]
    gesamt: int
    offen: int
    rueckfrage: int
