"""Import-Dokument der BMF-Pauschalen-Registry (Wave 10B).

Ein Tabellenstand als JSON: Kennung, Gueltigkeit, Stand der Quelle und die
Saetze (Inland optional, Auslandspauschalen mit 24h/8h-VMA und Uebernachtung).
"""
import re
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

_LAND_CODE = re.compile(r"^[A-Z]{2}(-[A-Z0-9]{1,8})?$")
_KENNUNG = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")
_BETRAG = re.compile(r"^\d{1,4}(\.\d{1,2})?$")
# Namensraum der mitgelieferten Staende: ein Import darunter verdraengte den Standard
STANDARD_KENNUNG_PREFIX = "bmf-standard-"


class PauschaleDokument(BaseModel):
    """Ein Satz des Import-Dokuments; Betraege in EUR mit hoechstens zwei Nachkommastellen."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    code: str = Field(pattern=_LAND_CODE.pattern)
    land: str = Field(min_length=1, max_length=80)
    stadt: Optional[str] = Field(default=None, max_length=80)
    vma_24h_eur: Decimal
    vma_8h_eur: Decimal
    uebernachtung_eur: Decimal
    waehrung: Literal["EUR"] = "EUR"

    @field_validator("vma_24h_eur", "vma_8h_eur", "uebernachtung_eur", mode="before")
    @classmethod
    def _betrag(cls, wert: Any) -> Decimal:
        if isinstance(wert, bool) or not isinstance(wert, (int, float, str, Decimal)):
            raise ValueError("Betrag als Zahl angeben")
        text = str(wert).strip().replace(",", ".")
        if not _BETRAG.fullmatch(text):
            raise ValueError("Betrag mit höchstens zwei Nachkommastellen angeben")
        return Decimal(text).quantize(Decimal("0.01"))

    @model_validator(mode="after")
    def _vma_reihenfolge(self) -> "PauschaleDokument":
        if self.vma_8h_eur > self.vma_24h_eur:
            raise ValueError("vma_8h_eur darf nicht größer sein als vma_24h_eur")
        return self


class BmfDokument(BaseModel):
    """Tabellenstand mit Gueltigkeit, Stand der Quelle und Saetzen."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    kennung: str = Field(pattern=_KENNUNG.pattern)
    gueltig_ab: date
    stand_datum: date
    quelle_hinweis: str = Field(min_length=3, max_length=200)
    quelle_url: Optional[str] = Field(default=None, max_length=500)
    pauschalen: List[PauschaleDokument] = Field(min_length=1, max_length=400)

    @field_validator("kennung")
    @classmethod
    def _kennung_frei(cls, wert: str) -> str:
        if wert.startswith(STANDARD_KENNUNG_PREFIX):
            raise ValueError(
                f'Kennungen ab "{STANDARD_KENNUNG_PREFIX}" sind den mitgelieferten Ständen vorbehalten'
            )
        return wert

    @field_validator("quelle_url")
    @classmethod
    def _url(cls, wert: Optional[str]) -> Optional[str]:
        if wert is not None and not re.match(r"^https?://", wert):
            raise ValueError("quelle_url muss mit http:// oder https:// beginnen")
        return wert

    @model_validator(mode="after")
    def _plausibel(self) -> "BmfDokument":
        if not 2000 <= self.gueltig_ab.year <= 2100 or not 1990 <= self.stand_datum.year <= 2100:
            raise ValueError("gueltig_ab und stand_datum liegen außerhalb 1990–2100")
        codes = [satz.code for satz in self.pauschalen]
        doppelte = sorted({code for code in codes if codes.count(code) > 1})
        if doppelte:
            raise ValueError(f"Doppelter Ländercode: {', '.join(doppelte)}")
        return self


class BmfSyncRequest(BaseModel):
    """POST /vma/sync: 'url' ruft die serverseitig konfigurierte Quelle ab,
    'dokument' nimmt das JSON im gleichnamigen Feld."""

    model_config = ConfigDict(extra="forbid")

    quelle: Literal["url", "dokument"]
    dokument: Optional[Dict[str, Any]] = None

    @model_validator(mode="after")
    def _dokument_passt_zur_quelle(self) -> "BmfSyncRequest":
        if self.quelle == "dokument" and not self.dokument:
            raise ValueError("dokument ist bei quelle='dokument' erforderlich")
        if self.quelle == "url" and self.dokument is not None:
            raise ValueError("dokument gibt es nur bei quelle='dokument'")
        return self


class BmfBestaetigenRequest(BaseModel):
    """POST /vma/aktualitaet/bestaetigen: Der Admin hat den Stand `kennung` für `jahr` geprüft."""

    model_config = ConfigDict(extra="forbid")

    jahr: int = Field(ge=2000, le=2100)
    kennung: str = Field(pattern=_KENNUNG.pattern)


def formatiere_dokumentfehler(fehler: ValidationError) -> str:
    """Lesbare Zusammenmeldung fuer den 422-Detail (ohne die uebermittelten Werte)."""

    def ort(einzel: Dict[str, Any]) -> str:
        return ".".join(str(teil) for teil in einzel["loc"]) or "dokument"

    return "; ".join(
        f"{ort(einzel)}: {einzel['msg'].removeprefix('Value error, ')}" for einzel in fehler.errors()
    )[:800]
