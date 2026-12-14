"""Kiosk terminal (MS 13): request and response models.

Nothing here ever carries a role, a PIN or a badge in plain text. The only
exception is the one-time response to issuing a badge: the token is shown
exactly once and afterwards only its hash exists.
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, SecretStr

KIOSK_SCHRITTE = ("kommen", "gehen", "pause_start", "pause_ende")


class KioskSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: UUID
    pin: Optional[SecretStr] = None
    badge: Optional[SecretStr] = None


class KioskMitarbeiter(BaseModel):
    id: UUID
    vorname: str
    nachname: str
    hat_foto: bool = False


class KioskSessionResponse(BaseModel):
    token: str
    expires_in: int
    mitarbeiter: KioskMitarbeiter


class KioskOffeneSchicht(BaseModel):
    kommen_am: datetime


class KioskLaufendePause(BaseModel):
    seit: datetime


class KioskLetzterStempel(BaseModel):
    typ: str
    timestamp: datetime
    auftrag_name: Optional[str] = None


class KioskStatusResponse(BaseModel):
    mitarbeiter: KioskMitarbeiter
    offene_schicht: Optional[KioskOffeneSchicht] = None
    laufende_pause: Optional[KioskLaufendePause] = None
    letzter_stempel: Optional[KioskLetzterStempel] = None
    naechster_schritt: str
    # With an open shift and no running pause two steps are legal at once
    # (pause_start and gehen); naechster_schritt names only the first of them.
    erlaubte_schritte: List[str]


class KioskAuftrag(BaseModel):
    id: UUID
    nummer: Optional[str] = None
    name: str


class KioskStempelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    typ: str
    auftrag_id: Optional[UUID] = None


class KioskPauseErgaenzt(BaseModel):
    pause_start: datetime
    pause_ende: datetime
    dauer_minuten: int
    nach_sechs_stunden: bool


class KioskStempelResponse(BaseModel):
    id: UUID
    typ: str
    timestamp: datetime
    timestamp_gerundet: Optional[datetime] = None
    auftrag_id: Optional[UUID] = None
    pause_ergaenzt: Optional[KioskPauseErgaenzt] = None
    # All blocks of a split supplement; pause_ergaenzt is the first of them.
    pausen_ergaenzt: List[KioskPauseErgaenzt] = []
    warnungen: List[str] = []


# --- administration -------------------------------------------------------


class KioskPinSetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pin: SecretStr


class KioskBadgeResponse(BaseModel):
    badge_token: str
    qr_inhalt: str


class KioskZugangZeile(BaseModel):
    mitarbeiter_id: UUID
    vorname: str
    nachname: str
    pin_gesetzt: bool
    badge_ausgestellt_am: Optional[datetime] = None
    is_gesperrt: bool
    letzte_anmeldung: Optional[datetime] = None


class KioskLoginSperreView(BaseModel):
    fehlversuche: int
    gesperrt_bis: Optional[datetime] = None


class KioskVerwaltungResponse(BaseModel):
    zugaenge: List[KioskZugangZeile]
    login_sperre: Optional[KioskLoginSperreView] = None
