"""
TimeStamps Backend - Branchen-Presets (MS 13)

Catalog of the industry presets and their module matrix, union with the
tenant's overrides (tenant_settings.module_flags) and read/write access to
those settings.

Presets only steer the visible complexity of the UI - they are no security
boundary: the routes of a hidden module stay reachable. The one exception is
the live stamp (POST /zeiterfassung/clockin), see app.core.stempel_gate.
"""
from datetime import datetime, timezone
from typing import Dict, Iterable, Mapping, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import TenantSettings
from app.repositories.audit_repo import AuditRepo
from app.repositories.tenant_settings_repo import TenantSettingsRepo
from app.schemas.branchen import (
    BranchenEinstellungen,
    BranchenPflichtregel,
    ModulBeschreibung,
    PresetKatalogEintrag,
    PresetKatalogResponse,
)
from app.utils.schichtpaarung import aware

ENTITAET = "tenant_settings"
STANDARD_PRESET = "bau_handwerk"

# Module flags in the order of the contract matrix.
MODULE_FLAGS = (
    "kolonnen",
    "maschinen",
    "gaeb",
    "schichtplan",
    "stempeluhr",
    "stundenzettel",
    "kiosk",
    "zertifikate",
    "auftragsbuchung",
)

# (id, label, description)
MODULE = (
    ("kolonnen", "Kolonnen", "Stammkolonnen und deren Einsatz planen und buchen."),
    ("maschinen", "Maschinen", "Maschineneinsatz (vorbereitet, noch ohne eigenen Bereich)."),
    ("gaeb", "GAEB", "GAEB-Kennzeichnung auf den Leistungspositionen der Aufträge."),
    ("schichtplan", "Schichtplan", "Schichtmodelle, Zyklen und Schichtzuordnungen."),
    ("stempeluhr", "Stempeluhr", "Live-Zeiterfassung über Kommen/Gehen und Pausen."),
    ("stundenzettel", "Stundenzettel", "Wochenbogen Auftrag × Tag für Büro- und Vertrauensarbeitszeit."),
    ("kiosk", "Kiosk", "Gemeinsames Terminal zum Stempeln mit PIN oder Badge."),
    ("zertifikate", "Zertifikate", "Nachweise der Mitarbeiter mit Ablaufdatum."),
    ("auftragsbuchung", "Auftragsbuchung", "Buchung von Stunden und Leistungen direkt auf Aufträge."),
)

# (id, name, description, enabled flags): the contract matrix, the standard
# preset first.
_PRESETS_ROH = (
    (
        "bau_handwerk",
        "Bau & Handwerk",
        "Kolonnen, Maschinen, GAEB und Schichtplan: der volle Umfang für Baustellen "
        "und Handwerksbetriebe.",
        ("kolonnen", "maschinen", "gaeb", "schichtplan", "stempeluhr", "zertifikate", "auftragsbuchung"),
    ),
    (
        "buero_agentur",
        "Büro & Agentur",
        "Stundenzettel und Auftragsbuchung ohne Stempeluhr - für Büro- und Agenturteams.",
        ("stundenzettel", "auftragsbuchung"),
    ),
    (
        "einzelbetrieb",
        "Einzelbetrieb",
        "Stempeluhr und Stundenzettel in einer Person, ohne Kolonnen und Schichtplan.",
        ("stempeluhr", "stundenzettel", "zertifikate", "auftragsbuchung"),
    ),
    (
        "industrie_schicht",
        "Industrie & Schichtbetrieb",
        "Schichtplan und Kiosk-Terminal für Schichtbetriebe, ohne Stundenzettel.",
        ("kolonnen", "maschinen", "schichtplan", "stempeluhr", "kiosk", "zertifikate", "auftragsbuchung"),
    ),
    (
        "gastro_pflege",
        "Gastro & Pflege",
        "Schichtplan und Kiosk-Terminal für Gastronomie und Pflege, ohne Auftragsbuchung.",
        ("kolonnen", "schichtplan", "stempeluhr", "kiosk", "zertifikate"),
    ),
)


def _flag_matrix(aktiv: Iterable[str]) -> Dict[str, bool]:
    return {flag: flag in aktiv for flag in MODULE_FLAGS}


# Gesetzliche Mindestregeln (Klasse L): gelten in JEDER Branche und koennen
# durch kein Branchen-Preset abgeschaltet oder unterschritten werden (D-R5).
_LEGAL_PFLICHTREGELN = (
    BranchenPflichtregel(
        id="R-02",
        klasse="L",
        titel="Ruhezeit mind. 11 Stunden",
        beschreibung="Zwischen zwei Schichten liegen zwingend mindestens 11 Stunden ununterbrochene Ruhezeit.",
        stufe="block",
        rechtsgrundlage="ArbZG §5",
    ),
    BranchenPflichtregel(
        id="R-03",
        klasse="L",
        titel="Höchstarbeitszeit max. 10 Stunden/Tag",
        beschreibung="Tägliche Netto-Arbeitszeit wird serverseitig gegen die gesetzliche Grenze geprüft.",
        stufe="block",
        rechtsgrundlage="ArbZG §3",
    ),
    BranchenPflichtregel(
        id="R-04",
        klasse="L",
        titel="Gesetzliche Pausen (30 / 45 Min.)",
        beschreibung="Ab > 6 Stunden mindestens 30 Minuten, ab > 9 Stunden mindestens 45 Minuten Pause.",
        stufe="block",
        rechtsgrundlage="ArbZG §4",
    ),
    BranchenPflichtregel(
        id="R-05",
        klasse="L",
        titel="Nachtfenster getrennt (ArbZG vs. §3b EStG)",
        beschreibung="Arbeitsrechtliche Nachtzeit (23–06 Uhr) und steuerliche Zuschlagsbasis (20–04 Uhr) werden sauber getrennt.",
        stufe="block",
        rechtsgrundlage="ArbZG §2, §3b EStG",
    ),
)

_BRANCHEN_REGELN_KATALOG = {
    "R-01": BranchenPflichtregel(
        id="R-01",
        klasse="B",
        titel="Aktiver Schichtzyklus je Gruppe",
        beschreibung="Jede aktive Schichtgruppe besitzt ein geprüftes Run-Length-Muster (F/S/N/WE/FREI).",
        stufe="block",
    ),
    "R-08": BranchenPflichtregel(
        id="R-08",
        klasse="B",
        titel="Fahrzeit & Baustellenwechsel trennen",
        beschreibung="Anfahrt/Fahrtzeiten werden getrennt von produktiven Auftragsstunden ausgewiesen.",
        stufe="warnung",
    ),
    "R-09-stempel": BranchenPflichtregel(
        id="R-09",
        klasse="B",
        titel="Live-Stempeluhr als Standardmodus",
        beschreibung="Arbeitsbeginn, Pausen und Feierabend werden sekundengenau mit Server-Zeitstempel erfasst.",
        stufe="hinweis",
    ),
    "R-09-zettel": BranchenPflichtregel(
        id="R-09",
        klasse="B",
        titel="Projekt-Stundenzettel (Wochenbogen)",
        beschreibung="Büro- und Agenturteams erfassen Projektstunden wochenweise ohne Stoppuhr-Zwang.",
        stufe="hinweis",
    ),
    "R-10": BranchenPflichtregel(
        id="R-10",
        klasse="B",
        titel="Bezahlte Kurzpausen dokumentieren",
        beschreibung="Schichtbezogene Kurzpausen (z. B. Übergabe/Hygiene) werden transparent in der Definition geführt.",
        stufe="hinweis",
    ),
    "R-12": BranchenPflichtregel(
        id="R-12",
        klasse="B",
        titel="Kolonnen- & Auftragszuordnung",
        beschreibung="Feldbuchungen können direkt auf Stammkolonne und Kundenauftrag kontiert werden.",
        stufe="warnung",
    ),
    "R-13": BranchenPflichtregel(
        id="R-13",
        klasse="B",
        titel="§3b-Zuschläge vor Lohn-Export prüfen",
        beschreibung="Nacht-, Sonntags- und Feiertagszuschläge werden minutengenau für die Lohnübergabe ausgewiesen.",
        stufe="block",
        rechtsgrundlage="§3b EStG",
    ),
}

_PRESET_BRANCHEN_REGELN: Dict[str, tuple[str, ...]] = {
    "bau_handwerk": ("R-09-stempel", "R-08", "R-12"),
    "buero_agentur": ("R-09-zettel",),
    "einzelbetrieb": ("R-09-stempel",),
    "industrie_schicht": ("R-09-stempel", "R-01", "R-12", "R-13"),
    "gastro_pflege": ("R-09-stempel", "R-01", "R-10", "R-13"),
}


def pflichtregeln_fuer_preset(preset: str) -> list[BranchenPflichtregel]:
    """Liefert alle wirksamen Pflichtregeln (Klasse L immer + Klasse B des Presets)."""
    extra_ids = _PRESET_BRANCHEN_REGELN.get(preset, _PRESET_BRANCHEN_REGELN[STANDARD_PRESET])
    return list(_LEGAL_PFLICHTREGELN) + [_BRANCHEN_REGELN_KATALOG[rid] for rid in extra_ids]


PRESETS: Dict[str, Dict[str, object]] = {
    preset_id: {
        "id": preset_id,
        "name": name,
        "beschreibung": beschreibung,
        "flags": _flag_matrix(aktiv),
        "pflichtregeln": pflichtregeln_fuer_preset(preset_id),
    }
    for preset_id, name, beschreibung, aktiv in _PRESETS_ROH
}
PRESET_IDS = tuple(PRESETS)


class BranchenUngueltig(ValueError):
    """Domain error of the industry settings; the router maps it to HTTP 422."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def katalog() -> PresetKatalogResponse:
    """Catalog for GET /branchen/presets."""
    module = [
        ModulBeschreibung(id=modul_id, label=label, beschreibung=beschreibung)
        for modul_id, label, beschreibung in MODULE
    ]
    return PresetKatalogResponse(
        presets=[PresetKatalogEintrag(**preset) for preset in PRESETS.values()],
        module=module,
    )


def preset_matrix(preset: str) -> Dict[str, bool]:
    """Flag matrix of a preset. Unknown ids raise: they must never reach the
    DB check constraint."""
    if preset not in PRESETS:
        raise BranchenUngueltig(f"Unbekanntes Branchen-Preset: {preset}.")
    return PRESETS[preset]["flags"]


def ueberschreibungen(module_flags: Optional[Mapping[str, object]]) -> Dict[str, bool]:
    """Only known module flags with a boolean value; NULL/empty = nothing overridden."""
    if not module_flags:
        return {}
    return {
        flag: module_flags[flag]
        for flag in MODULE_FLAGS
        if isinstance(module_flags.get(flag), bool)
    }


def wirksame_flags(
    preset: str, module_flags: Optional[Mapping[str, object]]
) -> Dict[str, bool]:
    """Effective flags: an override wins, every other flag comes from the preset."""
    matrix = PRESETS.get(preset, PRESETS[STANDARD_PRESET])["flags"]
    overrides = ueberschreibungen(module_flags)
    return {flag: overrides.get(flag, matrix[flag]) for flag in MODULE_FLAGS}


def einstellungen_view(row: Optional[TenantSettings]) -> BranchenEinstellungen:
    """Effective settings of a settings row. Without a row (reading never
    creates one) the default preset applies and the choice is still open."""
    # an unflushed row carries no preset yet (column default applies on INSERT)
    preset = (row.branche_preset if row is not None else None) or STANDARD_PRESET
    module_flags = row.module_flags if row is not None else None
    gewaehlt_am = (
        aware(row.preset_gewaehlt_am)
        if row is not None and row.preset_gewaehlt_am
        else None
    )
    return BranchenEinstellungen(
        preset=preset,
        preset_name=str(PRESETS.get(preset, PRESETS[STANDARD_PRESET])["name"]),
        flags=wirksame_flags(preset, module_flags),
        ueberschrieben=ueberschreibungen(module_flags),
        auswahl_offen=gewaehlt_am is None,
        preset_gewaehlt_am=gewaehlt_am,
        pflichtregeln=pflichtregeln_fuer_preset(preset),
    )


def wende_preset_an(row: TenantSettings, preset: str) -> None:
    """Chooses the preset on a settings row (not flushed, not committed): the
    overrides are deleted and the choice is dated, so the onboarding dialog
    closes. Shared by the router and the demo seeder."""
    preset_matrix(preset)
    row.branche_preset = preset
    row.module_flags = None
    row.preset_gewaehlt_am = datetime.now(timezone.utc)


def _stand(row: TenantSettings) -> Dict[str, object]:
    """Audit image of a row: {preset, flags} with the effective flags."""
    return {
        "preset": row.branche_preset,
        "flags": wirksame_flags(row.branche_preset, row.module_flags),
    }


class BranchenService:
    """Reads and sets the industry settings of a tenant. Writes log to the
    audit trail in the caller's transaction; the route commits."""

    def __init__(self, session: AsyncSession):
        self.repo = TenantSettingsRepo(session)
        self.audit = AuditRepo(session)

    async def lesen(self, *, tenant_id: UUID) -> BranchenEinstellungen:
        # On purpose without get_or_create: reading never creates a row.
        return einstellungen_view(await self.repo.get(tenant_id=tenant_id))

    async def setze_preset(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        preset: str,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> BranchenEinstellungen:
        """Chooses the preset: overrides are deleted, preset_gewaehlt_am is set."""
        preset_matrix(preset)
        row = await self.repo.get_or_create(tenant_id=tenant_id)
        alt_wert = _stand(row)
        wende_preset_an(row, preset)
        await self._log(
            row,
            user_id=user_id,
            aktion="branchen_preset_gesetzt",
            alt_wert=alt_wert,
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return einstellungen_view(row)

    async def setze_flags(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        flags: Mapping[str, bool],
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> BranchenEinstellungen:
        """Overrides single module flags (partial). preset_gewaehlt_am is set
        while it was still empty."""
        unbekannt = sorted(set(flags) - set(MODULE_FLAGS))
        if unbekannt:
            raise BranchenUngueltig(f"Unbekanntes Modul in flags: {', '.join(unbekannt)}.")
        row = await self.repo.get_or_create(tenant_id=tenant_id)
        alt_wert = _stand(row)
        # a new dict: an in-place change of the JSONB value would not count as a change
        row.module_flags = {**ueberschreibungen(row.module_flags), **flags} or None
        if row.preset_gewaehlt_am is None:
            row.preset_gewaehlt_am = datetime.now(timezone.utc)
        await self._log(
            row,
            user_id=user_id,
            aktion="branchen_flags_gesetzt",
            alt_wert=alt_wert,
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return einstellungen_view(row)

    async def _log(
        self,
        row: TenantSettings,
        *,
        user_id: UUID,
        aktion: str,
        alt_wert: Dict[str, object],
        ip_adresse: Optional[str],
        user_agent: Optional[str],
    ) -> None:
        await self.audit.log(
            tenant_id=row.tenant_id,
            user_id=user_id,
            aktion=aktion,
            entitaet_typ=ENTITAET,
            entitaet_id=row.id,
            alt_wert=alt_wert,
            neuer_wert=_stand(row),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
