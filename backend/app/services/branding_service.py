"""TimeStamps Backend - Mandanten-Branding & UI-Theme-Presets.

Verwaltet die 5 vordefinierten Branchen-Farbwelten sowie optionale
mandantenspezifische Akzentfarben (mit WCAG-AA-Kontrastprüfung 4,5:1 auf Weiß)
und individuelle Markennamen. Änderungen werden atomar mit AuditLog protokolliert.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import TenantSettings
from app.repositories.audit_repo import AuditRepo
from app.repositories.tenant_settings_repo import TenantSettingsRepo
from app.schemas.settings import (
    BrandingPresetInfo,
    BrandingSettingsPutRequest,
    BrandingSettingsResponse,
    BrandingVariantInfo,
    ThemePreset,
    UiVariant,
)

ENTITAET = "tenant_settings"
DEFAULT_THEME_PRESET = ThemePreset.BUERO_SMARAGD
DEFAULT_ACCENT_LIGHT = "#047857"
DEFAULT_UI_VARIANT = UiVariant.SAAS_MODERN
DEFAULT_BRAND_NAME = "TimeStamps"
MIN_CONTRAST_AA = 4.5
_HEX_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")


class BrandingSettingsInvalid(ValueError):
    """Ungültige Branding-Eingabe (Hex-Format, Kontrast < 4,5:1 oder Markenname)."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def normalize_hex(raw: Optional[str]) -> Optional[str]:
    """Bereinigt und validiert einen 6-stelligen Hex-Farbwert (#RRGGBB)."""
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    if not _HEX_PATTERN.match(cleaned):
        raise BrandingSettingsInvalid(
            f"Ungültiger Farbwert: Bitte einen 6-stelligen Hex-Code im Format #RRGGBB angeben (z. B. {DEFAULT_ACCENT_LIGHT})."
        )
    return cleaned.upper()


def normalize_brand_name(raw: Optional[str]) -> Optional[str]:
    """Bereinigt den optionalen Markennamen und weist Steuerzeichen / Überlänge ab."""
    if raw is None:
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise BrandingSettingsInvalid("Der Markenname darf keine Steuerzeichen enthalten.")
    cleaned = raw.strip()
    if not cleaned:
        return None
    if len(cleaned) > 64:
        raise BrandingSettingsInvalid("Der Markenname darf höchstens 64 Zeichen lang sein.")
    return cleaned


def _relative_luminance(hex_color: str) -> float:
    normalized = normalize_hex(hex_color)
    if normalized is None:
        raise BrandingSettingsInvalid("Für die Kontrastberechnung wird ein gültiger Hex-Farbwert benötigt.")
    digits = normalized[1:]
    linear: List[float] = []
    for idx in (0, 2, 4):
        srgb = int(digits[idx:idx + 2], 16) / 255.0
        if srgb <= 0.04045:
            linear.append(srgb / 12.92)
        else:
            linear.append(((srgb + 0.055) / 1.055) ** 2.4)
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(hex_a: str, hex_b: str) -> float:
    """Berechnet das WCAG-2.1-Kontrastverhältnis (1.0 bis 21.0) zweier Hex-Farben."""
    lum_a = _relative_luminance(hex_a)
    lum_b = _relative_luminance(hex_b)
    lighter = max(lum_a, lum_b)
    darker = min(lum_a, lum_b)
    return (lighter + 0.05) / (darker + 0.05)


def _preset_info(
    *,
    key: ThemePreset,
    label: str,
    accent_light: str,
    accent_dark: str,
    canvas_light: str,
    canvas_dark: str,
) -> BrandingPresetInfo:
    return BrandingPresetInfo(
        key=key,
        label=label,
        accent_light=accent_light,
        accent_dark=accent_dark,
        canvas_light=canvas_light,
        canvas_dark=canvas_dark,
        contrast_on_white=round(contrast_ratio(accent_light, "#FFFFFF"), 2),
    )


THEME_PRESETS: Dict[str, BrandingPresetInfo] = {
    ThemePreset.BAU_ORANGE.value: _preset_info(
        key=ThemePreset.BAU_ORANGE,
        label="Bau & Handwerk (Orange)",
        accent_light="#C2410C",
        accent_dark="#FB923C",
        canvas_light="#F7F5F0",
        canvas_dark="#14161A",
    ),
    ThemePreset.INDUSTRIE_BLAU.value: _preset_info(
        key=ThemePreset.INDUSTRIE_BLAU,
        label="Industrie & Technik (Blau)",
        accent_light="#1D4ED8",
        accent_dark="#60A5FA",
        canvas_light="#F4F7FA",
        canvas_dark="#11151C",
    ),
    ThemePreset.BUERO_SMARAGD.value: _preset_info(
        key=ThemePreset.BUERO_SMARAGD,
        label="Büro & Dienstleistung (Smaragd)",
        accent_light="#047857",
        accent_dark="#34D399",
        canvas_light="#F4F8F6",
        canvas_dark="#101715",
    ),
    ThemePreset.OBSIDIAN_GOLD.value: _preset_info(
        key=ThemePreset.OBSIDIAN_GOLD,
        label="Management & Architektur (Obsidian Gold)",
        accent_light="#92600A",
        accent_dark="#EAB308",
        canvas_light="#F9F7F2",
        canvas_dark="#111215",
    ),
    ThemePreset.ALPIN_GRAPHIT.value: _preset_info(
        key=ThemePreset.ALPIN_GRAPHIT,
        label="Alpin Graphit (Monochrom)",
        accent_light="#334155",
        accent_dark="#94A3B8",
        canvas_light="#F6F7F9",
        canvas_dark="#121417",
    ),
}


def _presets_list() -> List[BrandingPresetInfo]:
    return list(THEME_PRESETS.values())


UI_VARIANTS: Dict[str, BrandingVariantInfo] = {
    UiVariant.WERKBANK_KLAR.value: BrandingVariantInfo(
        key=UiVariant.WERKBANK_KLAR,
        label="Werkbank Klar (Standard)",
        description="Klare Kanten (8px), ausgewogene Touch-Flächen und ruhige Papier-Oberfläche.",
        radius_px=8,
        density="standard",
    ),
    UiVariant.SAAS_MODERN.value: BrandingVariantInfo(
        key=UiVariant.SAAS_MODERN,
        label="Modernes SaaS-Studio",
        description="Abgerundete Karten (14px), sanfte Tiefe und luftige Abstände für Büro & Agentur.",
        radius_px=14,
        density="luftig",
    ),
    UiVariant.LEITSTAND_KOMPAKT.value: BrandingVariantInfo(
        key=UiVariant.LEITSTAND_KOMPAKT,
        label="Leitstand Kompakt",
        description="Schmale Zeilen, kantige 4px-Boxen und maximale Übersicht für Disposition & Lohn.",
        radius_px=4,
        density="kompakt",
    ),
    UiVariant.KONTRAST_BARRIEREFREI.value: BrandingVariantInfo(
        key=UiVariant.KONTRAST_BARRIEREFREI,
        label="Kontrast Plus (Baustelle)",
        description="Verstärkte 2px-Rahmen, markante Fokus-Ringe und hohe Lesbarkeit im Sonnenlicht.",
        radius_px=6,
        density="barrierefrei",
    ),
    UiVariant.BRUSHED_GRAPHITE.value: BrandingVariantInfo(
        key=UiVariant.BRUSHED_GRAPHITE,
        label="Brushed Graphite (Studio, Opt-in)",
        description=(
            "Dunkler Graphit-Grund mit Chrom-Lichtkanten und Terrakotta/Cyan-Statusakzenten; "
            "die Akzentfarbe des Farbschemas bleibt erhalten."
        ),
        radius_px=8,
        density="studio",
    ),
}


def _variants_list() -> List[BrandingVariantInfo]:
    return list(UI_VARIANTS.values())


def _branding_snapshot(row: Optional[TenantSettings]) -> dict:
    if row is None:
        return {
            "theme_preset": DEFAULT_THEME_PRESET.value,
            "brand_accent_hex": None,
            "brand_name_override": None,
            "ui_variant": DEFAULT_UI_VARIANT.value,
        }
    preset_raw = getattr(row, "theme_preset", None) or DEFAULT_THEME_PRESET.value
    if preset_raw not in THEME_PRESETS:
        preset_raw = DEFAULT_THEME_PRESET.value
    variant_raw = getattr(row, "ui_variant", None) or DEFAULT_UI_VARIANT.value
    if variant_raw not in UI_VARIANTS:
        variant_raw = DEFAULT_UI_VARIANT.value
    accent_raw = getattr(row, "brand_accent_hex", None)
    name_raw = getattr(row, "brand_name_override", None)
    return {
        "theme_preset": preset_raw,
        "brand_accent_hex": accent_raw or None,
        "brand_name_override": name_raw or None,
        "ui_variant": variant_raw,
    }


def _build_response(
    *,
    preset_key: str,
    brand_accent_hex: Optional[str],
    brand_name_override: Optional[str],
    ui_variant_key: str = DEFAULT_UI_VARIANT.value,
) -> BrandingSettingsResponse:
    preset = THEME_PRESETS[preset_key]
    effective_accent = brand_accent_hex or preset.accent_light
    effective_name = brand_name_override or DEFAULT_BRAND_NAME
    return BrandingSettingsResponse(
        theme_preset=ThemePreset(preset_key),
        brand_accent_hex=brand_accent_hex,
        brand_name_override=brand_name_override,
        ui_variant=UiVariant(ui_variant_key if ui_variant_key in UI_VARIANTS else DEFAULT_UI_VARIANT.value),
        effective_accent_hex=effective_accent,
        effective_brand_name=effective_name,
        contrast_on_white=round(contrast_ratio(effective_accent, "#FFFFFF"), 2),
        presets=_presets_list(),
        variants=_variants_list(),
    )


async def lese_branding(db: AsyncSession, tenant_id: UUID) -> BrandingSettingsResponse:
    """Liest das Mandanten-Branding; ohne Zeile greift sauber der Standard (buero_smaragd / saas_modern / TimeStamps)."""
    row = await TenantSettingsRepo(db).get(tenant_id=tenant_id)
    snap = _branding_snapshot(row)
    return _build_response(
        preset_key=snap["theme_preset"],
        brand_accent_hex=snap["brand_accent_hex"],
        brand_name_override=snap["brand_name_override"],
        ui_variant_key=snap["ui_variant"],
    )


async def setze_branding(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    user_id: UUID,
    data: BrandingSettingsPutRequest,
    ip_adresse: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> BrandingSettingsResponse:
    """Validiert und speichert Mandanten-Branding inkl. AuditLog in derselben Transaktion."""
    preset_key = (
        data.theme_preset.value
        if isinstance(data.theme_preset, ThemePreset)
        else str(data.theme_preset)
    )
    if preset_key not in THEME_PRESETS:
        raise BrandingSettingsInvalid(f"Unbekanntes Theme-Preset: {preset_key}")

    variant_raw = getattr(data, "ui_variant", DEFAULT_UI_VARIANT) or DEFAULT_UI_VARIANT
    variant_key = variant_raw.value if isinstance(variant_raw, UiVariant) else str(variant_raw)
    if variant_key not in UI_VARIANTS:
        raise BrandingSettingsInvalid(f"Unbekannte UI-Variante: {variant_key}")

    accent_hex = normalize_hex(data.brand_accent_hex)
    if accent_hex is not None:
        ratio = contrast_ratio(accent_hex, "#FFFFFF")
        if ratio < MIN_CONTRAST_AA:
            raise BrandingSettingsInvalid(
                f"Die Akzentfarbe {accent_hex} erreicht auf Weiß nur einen Kontrast von "
                f"{ratio:.2f}:1. Nach WCAG AA sind mindestens 4,5:1 erforderlich."
            )

    brand_name = normalize_brand_name(data.brand_name_override)

    row = await TenantSettingsRepo(db).get_or_create(tenant_id=tenant_id)
    alt_wert = _branding_snapshot(row)

    row.theme_preset = preset_key
    row.brand_accent_hex = accent_hex
    row.brand_name_override = brand_name
    row.ui_variant = variant_key
    await db.flush()

    neuer_wert = _branding_snapshot(row)
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=user_id,
        aktion="branding_aktualisiert",
        entitaet_typ=ENTITAET,
        entitaet_id=tenant_id,
        alt_wert=alt_wert,
        neuer_wert=neuer_wert,
        ip_adresse=ip_adresse,
        user_agent=user_agent,
    )
    return _build_response(
        preset_key=preset_key,
        brand_accent_hex=accent_hex,
        brand_name_override=brand_name,
        ui_variant_key=variant_key,
    )
