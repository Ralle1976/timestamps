"""
TimeStamps Backend - Schemas fuer Lohn-Export & Lohnart-Mapping (MS 5)
"""
from datetime import date
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

ZeitraumTyp = Literal["woche", "monat"]
Modus = Literal["ERSTLAUF", "DELTA"]
Quelle = Literal[
    "normalstunden", "ueberstunden", "nachtstunden", "sonntagsstunden",
    "feiertagsstunden", "urlaub", "krank",
]


class LohnartMappingEintrag(BaseModel):
    """Eine Mandantenregel; ohne Mandantenzeile gilt das DATEV-Standardprofil."""

    quelle: Quelle
    ziel_schluessel: str = Field(..., min_length=1, max_length=20)
    ziel_bezeichnung: str = Field(..., min_length=1, max_length=120)
    kostenstelle: Optional[str] = Field(None, max_length=50)
    gueltig_ab: Optional[date] = None
    gueltig_bis: Optional[date] = None
    aktiv: bool = True


class MappingListe(BaseModel):
    regeln: List[LohnartMappingEintrag] = Field(default_factory=list, max_length=200)


class CustomCsvSpalte(BaseModel):
    kopf: str = Field(..., min_length=1, max_length=80)
    feld: str = Field(..., min_length=1, max_length=40)


class CustomCsvProfil(BaseModel):
    """Frei konfigurierbares CSV-Profil (Template-Builder)."""

    name: str = Field(..., min_length=1, max_length=120)
    encoding: Literal["utf-8-sig", "cp1252"] = "utf-8-sig"
    trennzeichen: Literal[";", ",", "\t", "|"] = ";"
    dezimal: Literal[",", "."] = ","
    datum_format: Literal["%d.%m.%Y", "%Y-%m-%d", "%d%m%Y"] = "%d.%m.%Y"
    kopfzeile: bool = True
    spalten: List[CustomCsvSpalte] = Field(..., min_length=3, max_length=30)

    @field_validator("spalten")
    @classmethod
    def _eindeutig(cls, spalten: List[CustomCsvSpalte]) -> List[CustomCsvSpalte]:
        felder = [spalte.feld for spalte in spalten]
        if len(set(felder)) != len(felder):
            raise ValueError("Jedes Feld darf nur einmal gemappt werden")
        return spalten


class LohnExportRequest(BaseModel):
    profil: str = Field(..., min_length=1, max_length=40)
    zeitraum: ZeitraumTyp = "monat"
    stichtag: Optional[date] = None
    user_id: Optional[UUID] = None
    kolonne_id: Optional[UUID] = None
    modus: Modus = "DELTA"
    mit_abwesenheiten: bool = False
    beraternummer: Optional[str] = Field(None, max_length=20)
    mandantennummer: Optional[str] = Field(None, max_length=20)
    mandant: Optional[str] = Field(None, max_length=120)
    custom_profil: Optional[CustomCsvProfil] = None
    notiz: Optional[str] = Field(None, max_length=500)


class LohnExportAnzahl(BaseModel):
    neu: int
    korrekturen: int
    stornos: int
    unveraendert: int


class LohnExportZeitraum(BaseModel):
    typ: str
    label: str
    von: str
    bis: str


class LohnExportPosition(BaseModel):
    personalnummer: str
    name: str
    lohnart: str
    bezeichnung: str
    wert: str
    kostenstelle: Optional[str] = None
    korrektur_typ: str


class LohnExportVorschau(BaseModel):
    profil: str
    format: str
    zeitraum: LohnExportZeitraum
    modus: str
    lauf_typ: str
    leer: bool
    datei_name: Optional[str] = None
    anzahl: LohnExportAnzahl
    summe_wert: str
    format_fehler: List[str] = Field(default_factory=list)
    hinweise: List[str] = Field(default_factory=list)
    positionen: List[LohnExportPosition] = Field(default_factory=list)
    mitarbeiter: int


class LohnExportLauf(BaseModel):
    leer: bool
    batch_id: Optional[str] = None
    batch_nummer: Optional[int] = None
    datei_name: Optional[str] = None
    pruefsumme_sha256: Optional[str] = None
    anzahl: LohnExportAnzahl
    summe_wert: str
    hinweise: List[str] = Field(default_factory=list)


class ExportBatchKurz(BaseModel):
    id: str
    batch_nummer: int
    profil_code: str
    format_code: str
    zeitraum_von: str
    zeitraum_bis: str
    lauf_typ: str
    status: str
    positionen_anzahl: int
    summe_wert: str
    datei_name: Optional[str] = None
    pruefsumme_sha256: Optional[str] = None
    erstellt_am: str
