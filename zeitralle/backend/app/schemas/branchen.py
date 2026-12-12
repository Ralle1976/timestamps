"""
TimeStamps Backend - Branchen-Presets Schemas (MS 13)

Catalog (presets with their module matrix, module labels) and the effective
settings of a tenant. Presets only steer the visible complexity of the UI.
"""
from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ModuleFlags(BaseModel):
    """All nine module flags of a preset matrix."""

    kolonnen: bool
    maschinen: bool
    gaeb: bool
    schichtplan: bool
    stempeluhr: bool
    stundenzettel: bool
    kiosk: bool
    zertifikate: bool
    auftragsbuchung: bool


class BranchenPflichtregel(BaseModel):
    """Transparente Regel-Ebene (D-R5): Klasse L = gesetzliches Minimum (immer aktiv),
    Klasse B = branchen-spezifischer Standard."""

    id: str
    klasse: Literal["L", "B"]
    titel: str
    beschreibung: str
    stufe: Literal["hinweis", "warnung", "block"]
    rechtsgrundlage: Optional[str] = None


class PresetKatalogEintrag(BaseModel):
    id: str = Field(description="Preset id, e.g. bau_handwerk")
    name: str
    beschreibung: str
    flags: ModuleFlags
    pflichtregeln: List[BranchenPflichtregel] = Field(default_factory=list)


class ModulBeschreibung(BaseModel):
    id: str = Field(description="Module flag id")
    label: str
    beschreibung: str


class PresetKatalogResponse(BaseModel):
    presets: list[PresetKatalogEintrag]
    module: list[ModulBeschreibung]


class BranchenEinstellungen(BaseModel):
    preset: str = Field(description="Preset id; the default preset applies without a settings row")
    preset_name: str
    flags: ModuleFlags = Field(description="Effective flags: preset matrix joined with the overrides")
    ueberschrieben: Dict[str, bool] = Field(
        description="Only the flags the admin overrode; empty = preset matrix unchanged",
    )
    auswahl_offen: bool = Field(description="true while the admin never chose the preset actively")
    preset_gewaehlt_am: Optional[datetime] = None
    pflichtregeln: List[BranchenPflichtregel] = Field(default_factory=list)


class PresetWaehlenRequest(BaseModel):
    preset: str = Field(description="Preset id, see GET /branchen/presets; unknown ids are rejected (422)")


class ModuleFlagsSetzenRequest(BaseModel):
    flags: Dict[str, bool] = Field(
        description="Module flags to override (partial); unknown keys are rejected (422)",
    )
