"""
TimeStamps Backend - Aussendienst Pro (MS 14)
Pydantic schemas for /api/v1/aussendienst and /api/v1/settings/aussendienst
"""
import base64
import binascii
from datetime import datetime
from decimal import Decimal
import re
from typing import Any, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.aussendienst import VMA_TYPEN
from app.models.regiebericht import REGIEBERICHT_STATUS


def _sanitize_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = re.sub(r"<[^>]+>", "", value).strip()
    return cleaned or None

# Signatur als PNG data-URL: Prefix, PNG-Magie und Groesse werden strikt
# geprueft - hier landen sonst beliebige Binärdaten in der DB/PDF.
_PNG_DATA_URL_PREFIX = "data:image/png;base64,"
_PNG_MAGIE = b"\x89PNG\r\n\x1a\n"
_MAX_SIGNATUR_BYTES = 200_000


class AussendienstStatusResponse(BaseModel):
    """Fuer alle Rollen (Frontend-Gating): Modul aktiv? + VMA-Saetze."""

    aktiv: bool
    vma_8h_eur: str
    vma_24h_eur: str


class VorschlagResponse(BaseModel):
    """VMA-Vorschlag aus der Buchungsdauer (R 9.11 LStR)."""

    dauer_minuten: int
    vma_typ: str
    vma_eur: str


class DreimonatsfristResponse(BaseModel):
    """Status der steuerlichen 3-Monats-Frist (§ 9 Abs. 4a Satz 6 EStG)."""

    auftrag_id: UUID
    user_id: UUID
    aktiv: bool
    stichtag: str
    beginn_datum: Optional[str] = None
    frist_ende: Optional[str] = None
    tage_seit_beginn: int
    einsatz_tage_anzahl: int
    verbleibende_tage: Optional[int] = None
    ueberschritten: bool
    warnstufe: str
    rechtsgrundlage: str
    hinweis: str


class AussendienstBuchungPutRequest(BaseModel):
    """Upsert der Aussendienst-Felder zur Auftragsbuchung (Schicht B).

    Absent/None = Feld bleibt unveraendert. ``vma_eur`` wird immer
    serverseitig fixiert - ein Client-Betrag existiert nicht im Vertrag.
    """

    fahrtzeit_minuten: Optional[int] = Field(default=None, ge=0, le=1440)
    fahrtzeit_bezahlt: Optional[bool] = None
    kilometer: Optional[Decimal] = Field(default=None, ge=0, le=Decimal("9999999.9"))
    vma_typ: Optional[str] = None
    vorschlag: bool = Field(default=False, description="VMA-Typ aus der Buchungsdauer ableiten")
    ausloese_eur: Optional[Decimal] = Field(default=None, ge=0, le=Decimal("999999.99"))
    material_notiz: Optional[str] = Field(default=None, max_length=5000)
    uebernachtung: Optional[bool] = None
    uebernachtung_pauschale_eur: Optional[Decimal] = Field(default=None, ge=0, le=Decimal("9999.99"))
    uebernachtung_ort: Optional[str] = Field(default=None, max_length=200)

    @field_validator("uebernachtung_ort")
    @classmethod
    def _clean_ort(cls, value: Optional[str]) -> Optional[str]:
        return _sanitize_text(value)

    @field_validator("vma_typ")
    @classmethod
    def _vma_typ_ok(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and value not in VMA_TYPEN:
            raise ValueError(f"vma_typ muss einer der Werte {list(VMA_TYPEN)} sein")
        return value


class AussendienstBuchungResponse(BaseModel):
    zeitbuchung_id: UUID
    auftrag_id: Optional[UUID] = None
    fahrtzeit_minuten: Optional[int] = None
    fahrtzeit_bezahlt: Optional[bool] = None
    kilometer: Optional[str] = None
    vma_typ: str
    vma_eur: Optional[str] = None
    ausloese_eur: Optional[str] = None
    material_notiz: Optional[str] = None
    uebernachtung: bool = False
    uebernachtung_pauschale_eur: Optional[str] = None
    uebernachtung_ort: Optional[str] = None
    updated_at: Optional[datetime] = None


class BranchenPresetInfo(BaseModel):
    key: str
    name: str
    beschreibung: str
    aussendienst_pro_aktiv: bool


class AussendienstSettingsResponse(BaseModel):
    aussendienst_pro_aktiv: bool
    presets: List[BranchenPresetInfo] = []


class AussendienstSettingsPutRequest(BaseModel):
    aussendienst_pro_aktiv: bool


class RegiePosition(BaseModel):
    """Regie-Position im Dokument-Snapshot (nach Signatur fix)."""

    beschreibung: str = Field(min_length=1, max_length=500)
    menge: Optional[Decimal] = Field(default=None, ge=0, le=Decimal("999999.999"))
    einheit: Optional[str] = Field(default=None, max_length=20)
    einzelpreis: Optional[Decimal] = Field(default=None, ge=0, le=Decimal("999999.99"))


class RegieberichtCreateRequest(BaseModel):
    auftrag_id: UUID
    zeitbuchung_id: Optional[UUID] = None
    titel: str = Field(min_length=1, max_length=200)
    positionen: Optional[List[RegiePosition]] = Field(default=None, max_length=100)
    material_notiz: Optional[str] = Field(default=None, max_length=5000)
    kunden_notiz: Optional[str] = Field(default=None, max_length=5000)
    ist_produktiv: bool = True
    uebernachtung: bool = False
    kilometer: Optional[Decimal] = Field(default=None, ge=0, le=Decimal("9999999.9"))


class RegieberichtUpdateRequest(BaseModel):
    """Nur im Status 'offen' aenderbar (danach: Storno + Neuanlage)."""

    titel: Optional[str] = Field(default=None, min_length=1, max_length=200)
    positionen: Optional[List[RegiePosition]] = Field(default=None, max_length=100)
    material_notiz: Optional[str] = Field(default=None, max_length=5000)
    kunden_notiz: Optional[str] = Field(default=None, max_length=5000)
    ist_produktiv: Optional[bool] = None
    uebernachtung: Optional[bool] = None
    kilometer: Optional[Decimal] = Field(default=None, ge=0, le=Decimal("9999999.9"))


class RegieberichtSignaturRequest(BaseModel):
    """Signatur (PNG data-URL) + Unterzeichner. Der Zeitpunkt ist
    serverseitig und geht mit dem Namen in den SHA-256-Nachweis-Hash."""

    unterschrift_png: str
    unterzeichner_name: str = Field(min_length=2, max_length=200)

    @field_validator("unterschrift_png")
    @classmethod
    def _ist_png_data_url(cls, value: str) -> str:
        if not value.startswith(_PNG_DATA_URL_PREFIX):
            raise ValueError(
                "unterschrift_png muss eine PNG data-URL sein "
                "(data:image/png;base64,...)"
            )
        roh = value[len(_PNG_DATA_URL_PREFIX):]
        if not roh:
            raise ValueError("Signatur-Daten fehlen")
        try:
            bytes_roh = base64.b64decode(roh, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("Signatur ist kein gueltiges base64") from exc
        if not bytes_roh.startswith(_PNG_MAGIE):
            raise ValueError("Signatur-Bytes sind kein PNG")
        if len(bytes_roh) > _MAX_SIGNATUR_BYTES:
            raise ValueError("Signatur ist zu gross (max. 200 KB)")
        return value


class RegieberichtResponse(BaseModel):
    id: UUID
    auftrag_id: UUID
    zeitbuchung_id: Optional[UUID] = None
    bericht_nummer: str
    titel: Optional[str] = None
    positionen: Optional[List[dict[str, Any]]] = None
    material_notiz: Optional[str] = None
    kunden_notiz: Optional[str] = None
    ist_produktiv: bool = True
    uebernachtung: bool = False
    kilometer: Optional[Decimal] = None
    status: str
    unterschrift_vorhanden: bool = False
    unterzeichner_name: Optional[str] = None
    unterschrift_zeitpunkt: Optional[datetime] = None
    pdf_vorhanden: bool = False
    pdf_erzeugt_am: Optional[datetime] = None
    storno_grund: Optional[str] = None
    storniert_am: Optional[datetime] = None
    created_at: Optional[datetime] = None


def regiebericht_response(bericht) -> RegieberichtResponse:
    """Response aus dem ORM-Objekt; Signatur-/PDF-Bytes bleiben draussen
    (nur Vorhandensein) - der PDF-Download liefert die Bytes."""
    return RegieberichtResponse(
        id=bericht.id,
        auftrag_id=bericht.auftrag_id,
        zeitbuchung_id=bericht.zeitbuchung_id,
        bericht_nummer=bericht.bericht_nummer,
        titel=bericht.titel,
        positionen=bericht.positionen,
        material_notiz=bericht.material_notiz,
        kunden_notiz=getattr(bericht, "kunden_notiz", None),
        ist_produktiv=bool(getattr(bericht, "ist_produktiv", True)),
        uebernachtung=bool(getattr(bericht, "uebernachtung", False)),
        kilometer=getattr(bericht, "kilometer", None),
        status=bericht.status,
        unterschrift_vorhanden=bericht.unterschrift_png is not None,
        unterzeichner_name=bericht.unterzeichner_name,
        unterschrift_zeitpunkt=bericht.unterschrift_zeitpunkt,
        pdf_vorhanden=bericht.pdf_bytes is not None,
        pdf_erzeugt_am=bericht.pdf_erzeugt_am,
        storno_grund=bericht.storno_grund,
        storniert_am=bericht.storniert_am,
        created_at=bericht.created_at,
    )
