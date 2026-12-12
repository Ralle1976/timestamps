"""Schemas fuer GoBD-konformes Klonen von Zeiteintraegen (MS3).

Klonen ist ein Sachbearbeiter-Werkzeug: ein Eintrag wird auf einen
Kollegen (oder auf einen anderen Tag) kopiert, ohne den Original-Eintrag
anzutasten. Der Klon traegt seine Herkunft (herkunft='geklont',
geklont_von_zeiteintrag_id), den Ausloeser (erstellt_von_user_id) und
einen Pflichtgrund. Vor dem Schreiben zeigt eine Vorschau Konflikte.
"""
from datetime import date, datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class KlonRequest(BaseModel):
    """Klonen anfordern — `dry_run` liefert nur die Konflikt-Vorschau."""

    ziel_user_id: Optional[UUID] = None
    ziel_datum: Optional[date] = None
    grund: str = Field(..., min_length=10, max_length=1000)
    dry_run: bool = False

    @field_validator("grund")
    @classmethod
    def sanitize_grund(cls, v: str) -> str:
        import re

        v = re.sub(r"<[^>]+>", "", v)
        return v.strip()


class KlonKonflikt(BaseModel):
    """Ein Konflikt, der gegen das Klonen spricht."""

    schwere: str  # 'blockierend' | 'hinweis'
    code: str
    text: str


class KlonVorschau(BaseModel):
    """Was das Klonen erzeugen wuerde — inklusive Konfliktliste."""

    quelle_id: UUID
    quelle_user_id: UUID
    ziel_user_id: UUID
    ziel_user_name: Optional[str]
    ziel_datum: date
    neuer_timestamp: datetime
    blockiert: bool
    konflikte: List[KlonKonflikt] = Field(default_factory=list)


class KlonResponse(KlonVorschau):
    """Ergebnis nach dem Schreiben (dry_run=false)."""

    entry_id: Optional[UUID] = None
    herkunft: Optional[str] = None
