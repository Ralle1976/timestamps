"""TimeStamps Backend - Arbeitsunfall-Schemas (MS 15).

Request/Response-Modelle fuer die Arbeitsunfall-Dokumentation. Health
data (Art. 9 DSGVO) ist hier enthalten - deshalb minimale Felder, keine
Freitext-Extravaganzen und serverseitige Meldepflicht-/Frist-Berechnung
(client-Werte werden nicht akzeptiert).
"""
from datetime import date, datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.arbeitsunfall_regeln import ist_meldepflichtig


class ZeugeEingabe(BaseModel):
    name: str = Field(min_length=2, max_length=200)


class ArbeitsunfallCreateRequest(BaseModel):
    mitarbeiter_id: UUID
    ereignis_zeitpunkt: datetime
    ort: str = Field(min_length=2, max_length=500)
    unfallhergang: str = Field(min_length=10, max_length=5000)
    verletzungsart: str = Field(min_length=2, max_length=500)
    koerperstelle: Optional[str] = Field(default=None, max_length=200)
    toedlich: bool = False
    arbeitsunfaehig_tage: Optional[int] = Field(default=None, ge=0, le=3650)
    erste_hilfe: Optional[str] = Field(default=None, max_length=5000)
    erste_hilfe_durch: Optional[str] = Field(default=None, max_length=200)
    zeugen: Optional[list[ZeugeEingabe]] = Field(default=None, max_length=10)
    kenntnisnahme_am: Optional[date] = None
    auftrag_id: Optional[UUID] = None

    @field_validator("ereignis_zeitpunkt")
    @classmethod
    def _nicht_zukuenftig(cls, value: datetime) -> datetime:
        if value > datetime.now(value.tzinfo or None):
            raise ValueError(
                "Der Unfall-Zeitpunkt darf nicht in der Zukunft liegen"
            )
        return value


class ArbeitsunfallUpdateRequest(BaseModel):
    """Nur im Status 'erfasst' aenderbar (danach: Storno + Neuanlage)."""

    ort: Optional[str] = Field(default=None, min_length=2, max_length=500)
    unfallhergang: Optional[str] = Field(default=None, min_length=10, max_length=5000)
    verletzungsart: Optional[str] = Field(default=None, min_length=2, max_length=500)
    koerperstelle: Optional[str] = Field(default=None, max_length=200)
    toedlich: Optional[bool] = None
    arbeitsunfaehig_tage: Optional[int] = Field(default=None, ge=0, le=3650)
    erste_hilfe: Optional[str] = Field(default=None, max_length=5000)
    erste_hilfe_durch: Optional[str] = Field(default=None, max_length=200)
    zeugen: Optional[list[ZeugeEingabe]] = Field(default=None, max_length=10)
    kenntnisnahme_am: Optional[date] = None
    auftrag_id: Optional[UUID] = None


class ArbeitsunfallMeldungRequest(BaseModel):
    """BG-Meldung: Datum der Meldung (Default heute) + optionales
    Aktenzeichen der BG."""

    gemeldet_am: Optional[date] = None
    bg_aktenzeichen: Optional[str] = Field(default=None, max_length=100)


class ArbeitsunfallResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    unfall_nummer: str
    mitarbeiter_id: Optional[UUID]
    betroffener_name: str
    auftrag_id: Optional[UUID]
    ereignis_zeitpunkt: datetime
    ort: str
    unfallhergang: str
    verletzungsart: str
    koerperstelle: Optional[str]
    toedlich: bool
    arbeitsunfaehig_tage: Optional[int]
    meldepflichtig: bool
    meldefrist_bis: date
    erste_hilfe: Optional[str]
    erste_hilfe_durch: Optional[str]
    zeugen: Optional[list[dict]]
    status: str
    bg_gemeldet_am: Optional[date]
    bg_aktenzeichen: Optional[str]
    created_at: datetime
    updated_at: datetime


def arbeitsunfall_response(unfall) -> ArbeitsunfallResponse:
    """ORM -> Response; meldepflichtig wird serverseitig abgeleitet
    (nie vom Client gefuehrt)."""
    return ArbeitsunfallResponse(
        id=unfall.id,
        unfall_nummer=unfall.unfall_nummer,
        mitarbeiter_id=unfall.mitarbeiter_id,
        betroffener_name=unfall.betroffener_name,
        auftrag_id=unfall.auftrag_id,
        ereignis_zeitpunkt=unfall.ereignis_zeitpunkt,
        ort=unfall.ort,
        unfallhergang=unfall.unfallhergang,
        verletzungsart=unfall.verletzungsart,
        koerperstelle=unfall.koerperstelle,
        toedlich=unfall.toedlich,
        arbeitsunfaehig_tage=unfall.arbeitsunfaehig_tage,
        meldepflichtig=ist_meldepflichtig(unfall),
        meldefrist_bis=unfall.meldefrist_bis,
        erste_hilfe=unfall.erste_hilfe,
        erste_hilfe_durch=unfall.erste_hilfe_durch,
        zeugen=unfall.zeugen,
        status=unfall.status,
        bg_gemeldet_am=unfall.bg_gemeldet_am,
        bg_aktenzeichen=unfall.bg_aktenzeichen,
        created_at=unfall.created_at,
        updated_at=unfall.updated_at,
    )
