import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { translateKey } from '../core';

const LOCALES = ['de', 'en', 'pl', 'tr', 'el', 'ar'] as const;
const LOCALES_DIR = path.resolve(import.meta.dirname, '../../locales');

type LocaleRecord = Record<string, unknown>;

function flattenLeafKeys(obj: LocaleRecord, prefix = ''): Map<string, string> {
  const result = new Map<string, string>();
  for (const [key, value] of Object.entries(obj)) {
    const fullKey = prefix ? `${prefix}.${key}` : key;
    if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
      for (const [nestedKey, nestedVal] of flattenLeafKeys(value as LocaleRecord, fullKey)) {
        result.set(nestedKey, nestedVal);
      }
    } else {
      result.set(fullKey, typeof value === 'string' ? value : JSON.stringify(value));
    }
  }
  return result;
}

function extractPlaceholders(text: string): string[] {
  const matches = text.match(/\{\{(\w+)\}\}/g) ?? [];
  return [...new Set(matches)].sort();
}

describe('i18n locale parity & TimeStamps branding', () => {
  const rawContents = new Map<string, string>();
  const parsedLocales = new Map<string, LocaleRecord>();

  for (const locale of LOCALES) {
    const filePath = path.join(LOCALES_DIR, `${locale}.json`);
    const raw = fs.readFileSync(filePath, 'utf8');
    rawContents.set(locale, raw);
    parsedLocales.set(locale, JSON.parse(raw) as LocaleRecord);
  }

  it('parses all 6 locale JSON files cleanly as plain objects', () => {
    for (const locale of LOCALES) {
      const data = parsedLocales.get(locale);
      expect(data).toBeDefined();
      expect(typeof data).toBe('object');
      expect(Array.isArray(data)).toBe(false);
    }
  });

  it('contains zero occurrences of legacy product branding', () => {
    const legacyBrandRe = new RegExp('zeit' + 'ralle', 'i');
    for (const locale of LOCALES) {
      const raw = rawContents.get(locale)!;
      expect(raw).not.toMatch(legacyBrandRe);
    }
  });

  it('maintains 100% deep key parity and non-empty string values across all 6 locales', () => {
    const flattened = new Map<string, Map<string, string>>();
    for (const locale of LOCALES) {
      const map = flattenLeafKeys(parsedLocales.get(locale)!);
      flattened.set(locale, map);
      for (const [key, val] of map.entries()) {
        expect(typeof val, `${locale}:${key} must be a non-empty string`).toBe('string');
        expect(val.trim().length, `${locale}:${key} must not be blank`).toBeGreaterThan(0);
      }
    }

    const baseKeys = [...flattened.get('de')!.keys()].sort();
    for (const locale of LOCALES) {
      const keys = [...flattened.get(locale)!.keys()].sort();
      expect(keys, `${locale}.json key set differs from de.json`).toEqual(baseKeys);
    }
  });

  it('preserves interpolation placeholder parity across all 6 locales', () => {
    const flattened = new Map<string, Map<string, string>>();
    for (const locale of LOCALES) {
      flattened.set(locale, flattenLeafKeys(parsedLocales.get(locale)!));
    }
    const baseMap = flattened.get('de')!;

    for (const [key, baseVal] of baseMap.entries()) {
      const expectedVars = extractPlaceholders(baseVal);
      for (const locale of LOCALES) {
        const val = flattened.get(locale)!.get(key)!;
        expect(
          extractPlaceholders(val),
          `Placeholder mismatch in ${locale}.json for "${key}"`
        ).toEqual(expectedVars);
      }
    }
  });

  it('includes all required TimeStamps brand, nav, demo, passkey, and theme keys', () => {
    const requiredKeys = [
      'nav.items.teamTermine',
      'nav.items.teamTermineSub',
      'brand.appName',
      'brand.footerCompliance',
      'brand.lightModeTooltip',
      'brand.darkModeTooltip',
      'demo.sharedBadge',
      'demo.sandboxBadge',
      'demo.comparisonSummary',
      'demo.startSandbox',
      'demo.sandboxActive',
      'demo.resetSandbox',
      'demo.tooltipTitle',
      'demo.tooltipText',
      'passkey.multiDeviceBadge',
      'passkey.multiDeviceHint',
      'passkey.deviceCount',
      'passkey.registerAnother',
      'passkey.placeholder',
      'theme.cardTitle',
      'theme.cardSubtitle',
      'theme.presetLabel',
      'theme.customAccentLabel',
      'theme.customAccentHint',
      'theme.brandNameLabel',
      'theme.brandNamePlaceholder',
      'theme.colorModeLabel',
      'theme.lightMode',
      'theme.darkMode',
      'theme.previewActiveBadge',
      'theme.saveButton',
      'theme.savingButton',
      'theme.resetPreviewButton',
      'theme.resetAccentButton',
      'theme.savedToast',
      'theme.contrastPass',
      'theme.contrastFail',
      'theme.presets.bau_orange.name',
      'theme.presets.bau_orange.desc',
      'theme.presets.industrie_blau.name',
      'theme.presets.industrie_blau.desc',
      'theme.presets.buero_smaragd.name',
      'theme.presets.buero_smaragd.desc',
      'theme.presets.obsidian_gold.name',
      'theme.presets.obsidian_gold.desc',
      'theme.presets.alpin_graphit.name',
      'theme.presets.alpin_graphit.desc',
      'common.shiftBack30',
      'common.shiftForward30',
      'analytics.customReport.title',
      'analytics.customReport.subtitle',
      'audit.forensicTimeline.title',
      'audit.forensicTimeline.subtitle',
      'hilfe.legalCompass.systemEvidence',
      'hilfe.legalCompass.openBoundary',
    ];

    for (const locale of LOCALES) {
      const map = flattenLeafKeys(parsedLocales.get(locale)!);
      for (const reqKey of requiredKeys) {
        expect(map.has(reqKey), `${locale}.json missing required key "${reqKey}"`).toBe(true);
      }
      expect(map.get('brand.appName')).toBe('TimeStamps');
    }
  });

  it('keeps Latin-led Arabic strings RTL-anchored while leaving pure ASCII brands LTR (#276)', () => {
    expect(translateKey('ar', 'nav.items.integrationen').startsWith('\u200F')).toBe(true);
    expect(translateKey('ar', 'gps.analytics.tabLabel').startsWith('\u200F')).toBe(true);
    expect(translateKey('ar', 'common.shiftBack30').startsWith('\u200F')).toBe(false);
    expect(translateKey('ar', 'brand.appName')).toBe('TimeStamps');
  });
});
