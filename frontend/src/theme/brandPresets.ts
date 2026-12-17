/**
 * Tenant Branding Color Presets (5 Branchen-Farbwelten).
 *
 * Split from presets.ts (file-size governance); re-exported via theme/presets.ts.
 */

import type { BrandingPaletteTokens, BrandingPresetMeta, ThemePresetKey } from '../types';

export interface BrandingPaletteWithText extends BrandingPaletteTokens {
  accentText: string;
}

export interface BrandingPresetWithText extends BrandingPresetMeta {
  light: BrandingPaletteWithText;
  dark: BrandingPaletteWithText;
}

export const THEME_PRESETS: Record<ThemePresetKey, BrandingPresetWithText> = {
  bau_orange: {
    key: 'bau_orange',
    label: 'Bau-Orange',
    description: 'Kräftiges Sicherheitsorange für Baustelle, Handwerk & Außendienst',
    light: {
      canvas: '#F7F5F0',
      surface: '#FFFFFF',
      surfaceSunken: '#EFEBE3',
      border: '#D8D2C6',
      borderStrong: '#8A8375',
      text: '#1C1B18',
      textMuted: '#5E5A50',
      accent: '#C2410C',
      accentHover: '#9A3412',
      accentSubtle: '#FDF0E7',
      accentText: '#AB390B',
    },
    dark: {
      canvas: '#14161A',
      surface: '#1B1E23',
      surfaceSunken: '#101216',
      border: '#2E333A',
      borderStrong: '#6B7484',
      text: '#ECEBE6',
      textMuted: '#A8A69E',
      accent: '#FB923C',
      accentHover: '#F97316',
      accentSubtle: '#2A1B12',
      accentText: '#FB9D50',
    },
  },
  industrie_blau: {
    key: 'industrie_blau',
    label: 'Industrie-Blau',
    description: 'Technisches Kobaltblau für Produktion, Logistik & Werkstätten',
    light: {
      canvas: '#F4F7FA',
      surface: '#FFFFFF',
      surfaceSunken: '#E8EEF5',
      border: '#CBD5E1',
      borderStrong: '#64748B',
      text: '#0F172A',
      textMuted: '#475569',
      accent: '#1D4ED8',
      accentHover: '#1E40AF',
      accentSubtle: '#EFF6FF',
      accentText: '#1D4ED8',
    },
    dark: {
      canvas: '#151619',
      surface: '#1D1F24',
      surfaceSunken: '#0F1012',
      border: '#2F333D',
      borderStrong: '#6E7787',
      text: '#ECECE8',
      textMuted: '#A6ACB8',
      accent: '#60A5FA',
      accentHover: '#3B82F6',
      accentSubtle: '#1A2436',
      accentText: '#7DB5FB',
    },
  },
  buero_smaragd: {
    key: 'buero_smaragd',
    label: 'Büro-Smaragd',
    description: 'Ruhiges Smaragdgrün für Verwaltung, Dienstleistung & Kanzleien',
    light: {
      canvas: '#F4F8F6',
      surface: '#FFFFFF',
      surfaceSunken: '#E6EFEA',
      border: '#C7DBD0',
      borderStrong: '#6B8577',
      text: '#111C17',
      textMuted: '#445B50',
      accent: '#047857',
      accentHover: '#065F46',
      accentSubtle: '#ECFDF5',
      accentText: '#03664A',
    },
    dark: {
      canvas: '#111513',
      surface: '#171D1A',
      surfaceSunken: '#0B0E0D',
      border: '#27352F',
      borderStrong: '#637A70',
      text: '#EBF0EE',
      textMuted: '#9FB0A8',
      accent: '#2EC492',
      accentHover: '#22A87B',
      accentSubtle: '#13261F',
      accentText: '#43CA9D',
    },
  },
  obsidian_gold: {
    key: 'obsidian_gold',
    label: 'Obsidian-Gold',
    description: 'Kontraststarkes Bernstein-Gold auf tiefem Schiefer für Nachtschicht & Leitstand',
    light: {
      canvas: '#F9F7F2',
      surface: '#FFFFFF',
      surfaceSunken: '#EFEBE0',
      border: '#DCD5C4',
      borderStrong: '#827A66',
      text: '#1A1813',
      textMuted: '#5C5546',
      accent: '#92600A',
      accentHover: '#784E06',
      accentSubtle: '#FEF7E6',
      accentText: '#895A09',
    },
    dark: {
      canvas: '#141311',
      surface: '#1D1B18',
      surfaceSunken: '#0E0D0B',
      border: '#343028',
      borderStrong: '#7A7365',
      text: '#EFECE4',
      textMuted: '#AFA89B',
      accent: '#EAB308',
      accentHover: '#CA8A04',
      accentSubtle: '#2C230D',
      accentText: '#EAB308',
    },
  },
  alpin_graphit: {
    key: 'alpin_graphit',
    label: 'Alpin-Graphit',
    description: 'Neutrales Schiefer-Graphit für maximale Sachlichkeit und Barrierefreiheit',
    light: {
      canvas: '#F6F7F9',
      surface: '#FFFFFF',
      surfaceSunken: '#EAEDF2',
      border: '#D1D5DB',
      borderStrong: '#6B7280',
      text: '#111827',
      textMuted: '#4B5563',
      accent: '#334155',
      accentHover: '#1E293B',
      accentSubtle: '#F1F5F9',
      accentText: '#334155',
    },
    dark: {
      canvas: '#161617',
      surface: '#1F1F21',
      surfaceSunken: '#101011',
      border: '#333438',
      borderStrong: '#757780',
      text: '#ECECEB',
      textMuted: '#A8AAB0',
      accent: '#A1A8B3',
      accentHover: '#D1D5DB',
      accentSubtle: '#232428',
      accentText: '#AEB4BE',
    },
  },
};

export const THEME_PRESET_LIST: BrandingPresetWithText[] = [
  THEME_PRESETS.bau_orange,
  THEME_PRESETS.industrie_blau,
  THEME_PRESETS.buero_smaragd,
  THEME_PRESETS.obsidian_gold,
  THEME_PRESETS.alpin_graphit,
];
