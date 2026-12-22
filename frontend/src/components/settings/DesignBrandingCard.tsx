/**
 * DesignBrandingCard — Mandantenweites Design & Kunden-Branding
 *
 * Ermöglicht Administratoren die Wahl aus 5 kuratierten Farbschema-Vorlagen,
 * einer optionalen eigenen Marken-Akzentfarbe (mit Live-WCAG-AA-Kontrastprüfung
 * >= 4.5:1) sowie einem optionalen Firmennamen im Header — mit sofortiger
 * Live-Vorschau, Hell/Dunkel-Umschalter und Vorschau-Verwerfen.
 */

import React, { useEffect, useMemo, useState } from 'react';
import toast from 'react-hot-toast';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Eye,
  Palette,
  RotateCcw,
  Save,
} from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle } from '../common';
import { ColorModeSwitch } from './ColorModeSwitch';
import { UiVariantSelector } from './UiVariantSelector';
import { useI18n } from '../../i18n';
import { getErrorMessage } from '../../services';
import {
  contrastRatio,
  deriveAccentScale,
  isSameBranding,
  normalizeHex,
  resolveSurfaces,
  THEME_PRESET_LIST,
  THEME_PRESETS,
  DEFAULT_THEME_PRESET,
  DEFAULT_UI_VARIANT,
  useTenantTheme,
} from '../../theme';
import type { BrandingSettingsRequest, ThemePresetKey, UiVariantKey } from '../../types';

const WCAG_AA_MIN = 4.5;

export const DesignBrandingCard: React.FC = () => {
  const { t } = useI18n();
  const {
    branding,
    activeBranding,
    colorMode,
    setColorMode,
    previewBranding,
    resetPreview,
    saveBranding,
    isPreviewing,
    isSaving,
  } = useTenantTheme();

  const [hexInput, setHexInput] = useState<string>(activeBranding.brand_accent_hex ?? '');
  const [brandNameInput, setBrandNameInput] = useState<string>(
    activeBranding.brand_name_override ?? ''
  );

  useEffect(() => {
    if (!isPreviewing) {
      setHexInput(branding.brand_accent_hex ?? '');
      setBrandNameInput(branding.brand_name_override ?? '');
    }
  }, [branding.brand_accent_hex, branding.brand_name_override, isPreviewing]);

  const tr = (key: string, fallback: string, vars?: Record<string, string | number>): string => {
    const resolved = t(key, vars);
    if (!resolved || resolved === key) {
      if (!vars) return fallback;
      return fallback.replace(/\{\{(\w+)\}\}/g, (_, k) =>
        k in vars ? String(vars[k]) : `{{${k}}}`
      );
    }
    return resolved;
  };

  const selectedPreset = THEME_PRESETS[activeBranding.theme_preset] ?? THEME_PRESETS[DEFAULT_THEME_PRESET];

  const trimmedHex = hexInput.trim();
  const normalizedTypedHex = useMemo(() => normalizeHex(trimmedHex), [trimmedHex]);
  const hasMalformedHex = trimmedHex.length > 0 && normalizedTypedHex === null;

  const effectiveLightAccent =
    normalizedTypedHex ??
    normalizeHex(activeBranding.brand_accent_hex) ??
    selectedPreset.light.accent;

  const lightContrast = useMemo(
    () => contrastRatio(effectiveLightAccent, '#FFFFFF'),
    [effectiveLightAccent]
  );

  const darkAccentPreview = useMemo(() => {
    if (normalizedTypedHex || activeBranding.brand_accent_hex) {
      return deriveAccentScale(effectiveLightAccent, true).accent;
    }
    return selectedPreset.dark.accent;
  }, [normalizedTypedHex, activeBranding.brand_accent_hex, effectiveLightAccent, selectedPreset.dark.accent]);

  const darkContrast = useMemo(
    () => contrastRatio(darkAccentPreview, selectedPreset.dark.surface),
    [darkAccentPreview, selectedPreset.dark.surface]
  );

  const wcagPasses = !hasMalformedHex && lightContrast >= WCAG_AA_MIN;
  const hasUnsavedChanges = isPreviewing || !isSameBranding(activeBranding, branding);
  const canSave = wcagPasses && !isSaving;

  const emitPreview = (next: BrandingSettingsRequest) => {
    previewBranding(next);
  };

  const handleSelectPreset = (presetKey: ThemePresetKey) => {
    setHexInput('');
    emitPreview({
      theme_preset: presetKey,
      brand_accent_hex: null,
      brand_name_override: activeBranding.brand_name_override,
      ui_variant: activeBranding.ui_variant ?? DEFAULT_UI_VARIANT,
    });
  };

  const handleSelectVariant = (variantKey: UiVariantKey) => {
    emitPreview({
      theme_preset: activeBranding.theme_preset,
      brand_accent_hex: normalizedTypedHex ?? activeBranding.brand_accent_hex,
      brand_name_override: activeBranding.brand_name_override,
      ui_variant: variantKey,
    });
  };

  const handleColorPickerChange = (rawHex: string) => {
    const normalized = normalizeHex(rawHex);
    setHexInput(normalized ?? rawHex.toUpperCase());
    emitPreview({
      theme_preset: activeBranding.theme_preset,
      brand_accent_hex: normalized,
      brand_name_override: activeBranding.brand_name_override,
      ui_variant: activeBranding.ui_variant ?? DEFAULT_UI_VARIANT,
    });
  };

  const handleHexTextChange = (rawVal: string) => {
    setHexInput(rawVal);
    const trimmed = rawVal.trim();
    if (!trimmed) {
      emitPreview({
        theme_preset: activeBranding.theme_preset,
        brand_accent_hex: null,
        brand_name_override: activeBranding.brand_name_override,
        ui_variant: activeBranding.ui_variant ?? DEFAULT_UI_VARIANT,
      });
      return;
    }
    const normalized = normalizeHex(trimmed);
    if (normalized) {
      emitPreview({
        theme_preset: activeBranding.theme_preset,
        brand_accent_hex: normalized,
        brand_name_override: activeBranding.brand_name_override,
        ui_variant: activeBranding.ui_variant ?? DEFAULT_UI_VARIANT,
      });
    }
  };

  const handleResetAccent = () => {
    setHexInput('');
    emitPreview({
      theme_preset: activeBranding.theme_preset,
      brand_accent_hex: null,
      brand_name_override: activeBranding.brand_name_override,
      ui_variant: activeBranding.ui_variant ?? DEFAULT_UI_VARIANT,
    });
  };

  const handleBrandNameChange = (value: string) => {
    const sliced = value.slice(0, 64);
    setBrandNameInput(sliced);
    emitPreview({
      theme_preset: activeBranding.theme_preset,
      brand_accent_hex: activeBranding.brand_accent_hex,
      brand_name_override: sliced.trim() ? sliced.trim() : null,
      ui_variant: activeBranding.ui_variant ?? DEFAULT_UI_VARIANT,
    });
  };

  const handleResetPreview = () => {
    resetPreview();
    setHexInput(branding.brand_accent_hex ?? '');
    setBrandNameInput(branding.brand_name_override ?? '');
  };

  const handleSave = async () => {
    if (!canSave) return;
    try {
      const saved = await saveBranding({
        theme_preset: activeBranding.theme_preset,
        brand_accent_hex: normalizedTypedHex ?? activeBranding.brand_accent_hex ?? null,
        brand_name_override: brandNameInput.trim() || null,
        ui_variant: activeBranding.ui_variant ?? DEFAULT_UI_VARIANT,
      });
      setBrandNameInput(saved.brand_name_override ?? '');
      toast.success(tr('theme.savedToast', 'Design & Branding mandantenweit gespeichert.'));
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  // Graphite always renders dark, so the same switch picks the depth there. Those
  // labels are not translated yet: like the variant names, graphite is an opt-in prototype.
  const graphite = activeBranding.ui_variant === 'brushed_graphite';
  const lightLabel = graphite ? 'Satin (heller)' : tr('theme.lightMode', 'Hell (Tageslicht)');
  const darkLabel = graphite ? 'Graphit (tiefer)' : tr('theme.darkMode', 'Dunkel (Nachtschicht)');

  return (
    <Card variant="bordered" data-testid="design-branding-card">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Palette className="h-5 w-5 text-primary-600" aria-hidden="true" />
            <CardTitle>{tr('theme.cardTitle', 'Design & Kunden-Branding')}</CardTitle>
          </div>
          {hasUnsavedChanges && (
            <span
              data-testid="theme-preview-active-badge"
              className="inline-flex items-center gap-1.5 rounded-md border border-warning-600/40 bg-warning-50 px-2.5 py-1 text-xs font-semibold text-warning-600"
            >
              <Eye className="h-3.5 w-3.5" aria-hidden="true" />
              {tr('theme.previewActiveBadge', 'Live-Vorschau aktiv (noch nicht gespeichert)')}
            </span>
          )}
        </div>
        <p className="mt-1.5 text-sm text-ink-muted">
          {tr(
            'theme.cardSubtitle',
            'Wählen Sie ein vorkonfiguriertes Farbschema, eigene Akzentfarbe und optionalen Firmennamen im Header — sofortige Live-Vorschau und mandantenweite Speicherung.'
          )}
        </p>
      </CardHeader>

      <CardContent className="space-y-6">
        {/* Light / Dark Mode Quick Preview Toggle */}
        <ColorModeSwitch
          colorMode={colorMode}
          onChange={setColorMode}
          label={graphite ? 'Tiefe' : tr('theme.colorModeLabel', 'Darstellungsmodus')}
          lightLabel={lightLabel}
          darkLabel={darkLabel}
          hint={
            graphite
              ? 'Die Fläche bleibt dunkel — gewählt wird nur die Tiefe.'
              : colorMode === 'dark'
                ? darkLabel
                : lightLabel
          }
        />

        {/* 5-Preset Visual Grid */}
        <div className="space-y-2.5">
          <p className="text-sm font-semibold text-ink">
            {tr('theme.presetLabel', 'Farbschema-Vorlage')}
          </p>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {THEME_PRESET_LIST.map((preset) => {
              const isSelected = activeBranding.theme_preset === preset.key;
              // Swatches show the surface the page shows: graphite brings its own base
              const { base, palette } = resolveSurfaces(
                activeBranding.ui_variant ?? DEFAULT_UI_VARIANT,
                preset.key,
                colorMode
              );
              const presetName = tr(`theme.presets.${preset.key}.name`, preset.label);
              const presetDesc = tr(`theme.presets.${preset.key}.desc`, preset.description);

              return (
                <button
                  key={preset.key}
                  type="button"
                  data-testid={`theme-preset-${preset.key}`}
                  aria-pressed={isSelected}
                  onClick={() => handleSelectPreset(preset.key)}
                  className={`flex min-h-[72px] w-full flex-col justify-between gap-2 rounded-lg p-3.5 text-left transition-colors duration-150 ${
                    isSelected
                      ? 'border-2 border-primary-600 bg-primary-50'
                      : 'border border-ink-border bg-surface hover:border-ink-strong'
                  }`}
                >
                  <div className="flex w-full items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span
                        className="inline-flex items-center gap-1"
                        aria-hidden="true"
                        data-preset-swatch
                      >
                        <span
                          className="h-4 w-4 rounded border border-ink-strong"
                          style={{ backgroundColor: base.canvas }}
                        />
                        <span
                          className="h-4 w-4 rounded border border-ink-strong"
                          style={{ backgroundColor: base.surface }}
                        />
                        <span
                          className="h-4 w-4 rounded border border-ink-strong"
                          style={{ backgroundColor: palette.accent }}
                        />
                      </span>
                      <span className="text-sm font-semibold text-ink">{presetName}</span>
                    </div>
                    {isSelected && (
                      <span className="inline-flex items-center gap-1 rounded border border-primary-600/30 bg-surface px-1.5 py-0.5 text-[11px] font-semibold text-primary-ink">
                        <Check className="h-3 w-3" aria-hidden="true" />
                        Aktiv
                      </span>
                    )}
                  </div>
                  <p className="text-xs leading-relaxed text-ink-muted">{presetDesc}</p>
                </button>
              );
            })}
          </div>
        </div>

        {/* 5 optische UI-Stil-Varianten (Form, Dichte, Kontrast) inkl. Brushed Graphite (Opt-in) */}
        <UiVariantSelector
          value={activeBranding.ui_variant ?? DEFAULT_UI_VARIANT}
          colorMode={colorMode}
          onSelect={handleSelectVariant}
        />

        {/* Custom Accent Hex + Live WCAG AA Contrast Badge */}
        <div className="space-y-3 rounded-lg border border-ink-border bg-surface-sunken p-4">
          <div>
            <label htmlFor="theme-accent-hex-input" className="block text-sm font-semibold text-ink">
              {tr('theme.customAccentLabel', 'Eigene Akzentfarbe')}
            </label>
            <p className="mt-0.5 text-xs text-ink-muted">
              {tr(
                'theme.customAccentHint',
                'Hex-Farbwert (z. B. {{example}}) — überschreibt die Primärfarbe der gewählten Vorlage.',
                { example: selectedPreset.light.accent }
              )}
            </p>
            {(colorMode === 'dark' || graphite) && (
              <p className="mt-1 text-xs text-ink-muted" data-testid="theme-custom-accent-dark-note">
                Dark-Mode-Hinweis: Hex-Wert und Farbwähler definieren den Light-Basis-Ton; die
                dunkle Nachtschicht-Variante ({darkAccentPreview}) wird automatisch
                kontrastgeprüft abgeleitet.
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <input
              type="color"
              aria-label={tr('theme.customAccentLabel', 'Eigene Akzentfarbe')}
              data-testid="theme-accent-color-picker"
              value={effectiveLightAccent}
              onChange={(e) => handleColorPickerChange(e.target.value)}
              className="h-[44px] w-14 cursor-pointer rounded-md border border-ink-strong bg-surface p-1"
            />
            <input
              id="theme-accent-hex-input"
              data-testid="theme-accent-hex-input"
              type="text"
              value={hexInput}
              onChange={(e) => handleHexTextChange(e.target.value)}
              placeholder={selectedPreset.light.accent}
              maxLength={7}
              spellCheck={false}
              autoComplete="off"
              className="min-h-[44px] w-36 rounded-md border border-ink-strong bg-surface px-3 py-2 font-mono text-sm uppercase text-ink"
            />
            <Button
              type="button"
              variant="secondary"
              size="sm"
              data-testid="theme-reset-accent-btn"
              disabled={!activeBranding.brand_accent_hex && !trimmedHex}
              onClick={handleResetAccent}
            >
              {tr('theme.resetAccentButton', 'Akzent zurücksetzen')}
            </Button>
          </div>

          {/* WCAG AA Contrast Status */}
          <div
            role="status"
            data-testid="theme-contrast-badge"
            className={`flex flex-wrap items-center justify-between gap-2 rounded-md border px-3 py-2 text-xs font-medium ${
              wcagPasses
                ? 'border-success-600/30 bg-success-50 text-success-600'
                : 'border-danger-600/40 bg-danger-50 text-danger-600'
            }`}
          >
            <span className="inline-flex items-center gap-1.5">
              {wcagPasses ? (
                <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              ) : (
                <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
              )}
              {hasMalformedHex ? (
                <span>Ungültiger Hex-Farbwert (erwartet #RRGGBB, z. B. {selectedPreset.light.accent})</span>
              ) : (
                <span>
                  <strong className="tabular-nums">WCAG AA {lightContrast.toFixed(2)}:1</strong>
                  {' — '}
                  {wcagPasses
                    ? tr('theme.contrastPass', 'WCAG-Kontrast erfüllt (gut lesbar)')
                    : tr(
                        'theme.contrastFail',
                        'Geringer Kontrast — bitte dunkleren oder helleren Farbton wählen'
                      )}
                </span>
              )}
            </span>
            {!hasMalformedHex && (
              <span className="tabular-nums text-ink-muted">
                Dark: {darkContrast.toFixed(2)}:1
              </span>
            )}
          </div>
        </div>

        {/* Brand Name Override */}
        <div className="space-y-1.5">
          <label htmlFor="theme-brand-name-input" className="block text-sm font-semibold text-ink">
            {tr('theme.brandNameLabel', 'Firmenname im Header (optional)')}
          </label>
          <input
            id="theme-brand-name-input"
            data-testid="theme-brand-name-input"
            type="text"
            maxLength={64}
            value={brandNameInput}
            onChange={(e) => handleBrandNameChange(e.target.value)}
            placeholder={tr('theme.brandNamePlaceholder', 'TimeStamps')}
            className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
          />
        </div>

        {/* Action Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-ink-border pt-4">
          <div className="text-xs text-ink-muted">
            {hasUnsavedChanges ? (
              <span className="font-medium text-warning-600">
                Vorschau aktiv — Änderungen gelten nach dem Speichern für den gesamten Mandanten.
              </span>
            ) : (
              <span>Gespeichertes Design gilt für alle Mitarbeitenden dieses Mandanten.</span>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="secondary"
              data-testid="theme-reset-preview-btn"
              disabled={!hasUnsavedChanges || isSaving}
              onClick={handleResetPreview}
            >
              <RotateCcw className="me-1.5 h-4 w-4" aria-hidden="true" />
              {tr('theme.resetPreviewButton', 'Vorschau verwerfen')}
            </Button>
            <Button
              type="button"
              variant="primary"
              data-testid="theme-save-btn"
              isLoading={isSaving}
              disabled={!canSave}
              onClick={() => void handleSave()}
            >
              <Save className="me-1.5 h-4 w-4" aria-hidden="true" />
              {isSaving
                ? tr('theme.savingButton', 'Speichere Design…')
                : tr('theme.saveButton', 'Design mandantenweit speichern')}
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
};
