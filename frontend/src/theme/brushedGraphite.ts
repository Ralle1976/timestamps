/**
 * Brushed Graphite / Satin Chrome — 5th optical UI variant (opt-in prototype).
 *
 * The variant always renders on a dark graphite base; Hell/Dunkel only switches
 * the depth (Satin = lifted, Graphite = deep). The accent of the selected color
 * preset is kept. Material rules live in brushedGraphite.css.
 */
import type { UiVariantMeta } from '../types';

export const BRUSHED_GRAPHITE: UiVariantMeta = {
  key: 'brushed_graphite',
  label: 'Brushed Graphite (Satin-Chrom)',
  description:
    'Neutraler Titanium-Graphit-Grund mit feinen Haarlinien, Satin-Flächen und Chrom-Lichtkanten.',
  badge: 'Studio · Opt-in',
  radiusLabel: '8px Präzise',
  densityLabel: 'Ausgewogen',
};

export interface GraphiteBase {
  canvas: string;
  surface: string;
  surfaceSunken: string;
  border: string;
  borderStrong: string;
  text: string;
  textMuted: string;
}

/** Hell: lifted titanium satin surfaces. */
export const GRAPHITE_SATIN: GraphiteBase = {
  canvas: '#131519',
  surface: '#1B1E24',
  surfaceSunken: '#0D0E12',
  border: '#2E333D',
  borderStrong: '#7E8696',
  text: '#F1F3F6',
  textMuted: '#ABB2BF',
};

/** Dunkel: deep anodized graphite base. */
export const GRAPHITE_DEEP: GraphiteBase = {
  canvas: '#0A0B0E',
  surface: '#121418',
  surfaceSunken: '#060709',
  border: '#262A32',
  borderStrong: '#767E8E',
  text: '#F1F3F6',
  textMuted: '#ABB2BF',
};

export interface SignalTokens {
  success: string;
  successSubtle: string;
  warning: string;
  warningSubtle: string;
  danger: string;
  dangerSubtle: string;
  info: string;
  infoSubtle: string;
  violet: string;
  violetSubtle: string;
}

/** Harmonized neutral-graphite status accents (>= 6.0:1 on satin/deep and subtle fills). */
export const GRAPHITE_SIGNALS: SignalTokens = {
  success: '#4ADE80',
  successSubtle: '#102419',
  warning: '#FBBF24',
  warningSubtle: '#261D0B',
  danger: '#F87171',
  dangerSubtle: '#2A1214',
  info: '#60A5FA',
  infoSubtle: '#101F33',
  violet: '#C4B5FD',
  violetSubtle: '#1F1830',
};
