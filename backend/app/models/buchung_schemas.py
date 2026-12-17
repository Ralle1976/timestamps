"""
TimeStamps Backend - Buchungs-Schemas (MS 2, Schicht B)
Request/Response-Schemas fuer Leistungs-CRUD und Auftrags-/Leistungsbuchung.
"""
from datetime import datetime
import re
from typing import List, Literal, Optional
import uuid

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.gps import GpsPlatform, GpsSourceHint, GpsStatus

Kategorie4Quadrant = Literal[
    "produktiv_bezahlt",
    "produktiv_unbezahlt",
    "unproduktiv_bezahlt",
    "unproduktiv_unbezahlt",
]


def compute_kategorie(ist_produktiv: bool, ist_bezahlt: bool) -> Kategorie4Quadrant:
    """Berechnet die 4-Quadranten-Kategorie aus Produktivitaet und Verguetung."""
    p = "produktiv" if ist_produktiv else "unproduktiv"
    b = "bezahlt" if ist_bezahlt else "unbezahlt"
    return f"{p}_{b}"  # type: ignore[return-value]


# =============================================================================
# LEISTUNGEN (Katalog je Auftrag)
# =============================================================================


class LeistungCreateRequest(BaseModel):
    """Request schema for creating a Leistung on an Auftrag."""

    name: str = Field(..., min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=50)
    beschreibung: Optional[str] = Field(None, max_length=1000)
    einheit: str = Field("h", pattern="^(h|stk|m|m2|pauschal)$")
    stundensatz: Optional[float] = Field(None, ge=0)
    ist_produktiv: bool = True
    ist_bezahlt: bool = True
    ist_standard: bool = False

    @field_validator("name", "code", "beschreibung")
    @classmethod
    def sanitize_text(cls, v: Optional[str]) -> Optional[str]:
        """Strip markup like the other request schemas."""
        if v is None:
            return v
        v = re.sub(r"<[^>]+>", "", v)
        return v.strip() if v is not None else v


class LeistungUpdateRequest(BaseModel):
    """Request schema for updating a Leistung (partial)."""

    name: Optional[str] = Field(None, min_length=1, max_length=200)
    code: Optional[str] = Field(None, max_length=50)
    beschreibung: Optional[str] = Field(None, max_length=1000)
    einheit: Optional[str] = Field(None, pattern="^(h|stk|m|m2|pauschal)$")
    stundensatz: Optional[float] = Field(None, ge=0)
    ist_produktiv: Optional[bool] = None
    ist_bezahlt: Optional[bool] = None
    ist_standard: Optional[bool] = None

    @field_validator("name", "code", "beschreibung")
    @classmethod
    def sanitize_text(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = re.sub(r"<[^>]+>", "", v).strip()
        return v


class LeistungResponse(BaseModel):
    """Response schema for a Leistung."""

    id: uuid.UUID
    auftrag_id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    code: Optional[str]
    beschreibung: Optional[str]
    einheit: str
    stundensatz: Optional[float]
    ist_produktiv: bool = True
    ist_bezahlt: bool = True
    kategorie: Kategorie4Quadrant = "produktiv_bezahlt"
    ist_standard: bool
    is_active: bool
    created_at: datetime

    class Config:
        orm_mode = True


# =============================================================================
# ZEITBUCHUNGEN (Schicht B)
# =============================================================================

BUCHUNGSMODI = ("einzelbuchung", "kolonne", "multikolonne")


class ZeitbuchungStartRequest(BaseModel):
    """Start einer Auftrags-/Leistungsbuchung (Schicht B).

    ohne auftrag_id laeuft die Buchung auf den internen Sammelauftrag.
    modus 'kolonne'/'multikolonne' braucht kolonne_id; mitglieder_ids
    waehlt individuell ab (nicht genannte Mitglieder werden nicht gebucht).
    """

    auftrag_id: Optional[uuid.UUID] = None
    auftrag_leistung_id: Optional[uuid.UUID] = None
    modus: str = Field("einzelbuchung", pattern="^(einzelbuchung|kolonne|multikolonne)$")
    kolonne_id: Optional[uuid.UUID] = None
    mitglieder_ids: Optional[List[uuid.UUID]] = None
    start: Optional[datetime] = None
    notiz: Optional[str] = Field(None, max_length=1000)
    intern_notiz: Optional[str] = Field(None, max_length=1000)
    kunden_leistungsbeschreibung: Optional[str] = Field(None, max_length=1000)
    sichtbarkeit: Literal["intern", "kundenrelevant"] = "intern"
    ist_produktiv: Optional[bool] = None
    ist_bezahlt: Optional[bool] = None
    unproduktiv_grund: Optional[str] = Field(None, max_length=500)
    gps_lat: Optional[float] = Field(None, ge=-90, le=90)
    gps_lng: Optional[float] = Field(None, ge=-180, le=180)
    gps_accuracy_m: Optional[float] = Field(None, ge=0, le=500000)
    gps_status: Optional[GpsStatus] = None
    gps_source_hint: Optional[GpsSourceHint] = None
    gps_platform: Optional[GpsPlatform] = Field(
        None,
        validation_alias=AliasChoices("gps_platform", "location_platform"),
    )
    gps_consent: Optional[bool] = False
    gps_zweck: Optional[str] = Field(None, max_length=200)

    @model_validator(mode="after")
    def validate_start_gps_consent(self) -> "ZeitbuchungStartRequest":
        if (self.gps_lat is not None) != (self.gps_lng is not None):
            raise ValueError("gps_lat und gps_lng muessen gemeinsam uebermittelt werden")
        if self.gps_lat is not None or self.gps_lng is not None:
            if not self.gps_consent:
                raise ValueError("GPS consent required for location tracking")
            if not (self.gps_zweck and self.gps_zweck.strip()):
                raise ValueError("GPS purpose (zweck) required for location tracking")
        return self

    @field_validator("sichtbarkeit", mode="before")
    @classmethod
    def normalize_sichtbarkeit(cls, v):
        if isinstance(v, str) and v.strip().lower() == "kunde":
            return "kundenrelevant"
        return v

    @field_validator("notiz", "intern_notiz", "kunden_leistungsbeschreibung")
    @classmethod
    def sanitize_text(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = re.sub(r"<[^>]+>", "", v).strip()
        return v

    @field_validator("unproduktiv_grund")
    @classmethod
    def sanitize_unproduktiv_grund(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = re.sub(r"<[^>]+>", "", v).strip()
        return cleaned or None


class ZeitbuchungBeendenRequest(BaseModel):
    """Offene Buchung beenden (end_zeit = now)."""

    end: Optional[datetime] = None
    gps_lat: Optional[float] = Field(None, ge=-90, le=90)
    gps_lng: Optional[float] = Field(None, ge=-180, le=180)
    gps_accuracy_m: Optional[float] = Field(None, ge=0, le=500000)
    gps_status: Optional[GpsStatus] = None
    gps_source_hint: Optional[GpsSourceHint] = None
    gps_platform: Optional[GpsPlatform] = Field(
        None,
        validation_alias=AliasChoices("gps_platform", "location_platform"),
    )
    gps_consent: Optional[bool] = False
    gps_zweck: Optional[str] = Field(None, max_length=200)

    @model_validator(mode="after")
    def validate_end_gps_consent(self) -> "ZeitbuchungBeendenRequest":
        if (self.gps_lat is not None) != (self.gps_lng is not None):
            raise ValueError("gps_lat und gps_lng muessen gemeinsam uebermittelt werden")
        if self.gps_lat is not None or self.gps_lng is not None:
            if not self.gps_consent:
                raise ValueError("GPS consent required for location tracking")
            if not (self.gps_zweck and self.gps_zweck.strip()):
                raise ValueError("GPS purpose (zweck) required for location tracking")
        return self


class ZeitbuchungUmstempelnRequest(ZeitbuchungStartRequest):
    """Atomares Auftragswechsel-/Umstempel-Request (beendet laufende Buchung + startet neue).

    auftrag_id ohne Default macht leeres {} ungueltig (422) — explizites null
    wechselt auf den internen Sammelauftrag.
    """

    auftrag_id: Optional[uuid.UUID]


class ZeitbuchungNotizUpdate(BaseModel):
    """Notiz einer Buchung korrigieren (§ 5.4 Zwei-Ebenen-Notiz)."""

    model_config = ConfigDict(
        json_schema_extra={
            "anyOf": [
                {"required": ["notiz"]},
                {"required": ["intern_notiz"]},
                {"required": ["kunden_leistungsbeschreibung"]},
            ]
        }
    )

    notiz: Optional[str] = Field(None, min_length=1, max_length=1000)
    intern_notiz: Optional[str] = Field(None, max_length=1000)
    kunden_leistungsbeschreibung: Optional[str] = Field(None, max_length=1000)

    @field_validator("notiz", "intern_notiz", "kunden_leistungsbeschreibung")
    @classmethod
    def sanitize_text(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = re.sub(r"<[^>]+>", "", v).strip()
        return v

    @model_validator(mode="after")
    def require_any_note(self) -> "ZeitbuchungNotizUpdate":
        if (
            not (self.notiz or "").strip()
            and self.intern_notiz is None
            and self.kunden_leistungsbeschreibung is None
        ):
            raise ValueError("Mindestens eine Notiz muss angegeben werden")
        return self


class ZeitbuchungStornoRequest(BaseModel):
    """Storno statt Delete (GoBD) — Grund ist Pflicht (min. 5 Zeichen)."""

    grund: str = Field(..., min_length=5, max_length=1000)


class ZeitbuchungResponse(BaseModel):
    """Response schema for a Zeitbuchung (Schicht B)."""

    id: uuid.UUID
    tenant_id: uuid.UUID
    user_id: uuid.UUID
    auftrag_id: uuid.UUID
    auftrag_leistung_id: Optional[uuid.UUID]
    zeiteintrag_id: Optional[uuid.UUID]
    kolonne_id: Optional[uuid.UUID]
    start_zeit: datetime
    end_zeit: Optional[datetime]
    notiz: Optional[str]
    intern_notiz: Optional[str] = None
    kunden_leistungsbeschreibung: Optional[str] = None
    ist_produktiv: bool = True
    ist_bezahlt: bool = True
    kategorie: Kategorie4Quadrant = "produktiv_bezahlt"
    unproduktiv_grund: Optional[str] = None
    is_storniert: bool
    created_at: datetime
    # lesende Anreicherung (keine Pflicht im ORM)
    auftrag_name: Optional[str] = None
    leistung_name: Optional[str] = None
    start_gps_lat: Optional[float] = None
    start_gps_lng: Optional[float] = None
    start_gps_accuracy_m: Optional[float] = None
    start_gps_status: Optional[str] = None
    start_gps_source_hint: Optional[str] = None
    start_gps_platform: Optional[str] = None
    start_gps_zone_status: Optional[str] = None
    start_distance_to_target_m: Optional[float] = None
    start_matched_standort_id: Optional[uuid.UUID] = None
    end_gps_lat: Optional[float] = None
    end_gps_lng: Optional[float] = None
    end_gps_accuracy_m: Optional[float] = None
    end_gps_status: Optional[str] = None
    end_gps_source_hint: Optional[str] = None
    end_gps_platform: Optional[str] = None
    end_gps_zone_status: Optional[str] = None
    end_distance_to_target_m: Optional[float] = None
    end_matched_standort_id: Optional[uuid.UUID] = None
    gps_redacted: bool = False

    class Config:
        orm_mode = True
