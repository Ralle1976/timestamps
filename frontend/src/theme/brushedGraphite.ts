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
  label: 'Brushed Graphite',
  description:
    'Dunkler Graphit-Grund mit feinen Haarlinien, Satin-Flächen und Chrom-Lichtkanten.',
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

/** Hell: lifted satin surfaces. */
export const GRAPHITE_SATIN: GraphiteBase = {
  canvas: '#10141B',
  surface: '#171C25',
  surfaceSunken: '#0B0E13',
  border: '#2A3342',
  borderStrong: '#7D8A9E',
  text: '#EEF1F5',
  textMuted: '#A7B0BF',
};

/** Dunkel: the deep graphite base. */
export const GRAPHITE_DEEP: GraphiteBase = {
  canvas: '#0B0E13',
  surface: '#10141B',
  surfaceSunken: '#07090D',
  border: '#2A3342',
  borderStrong: '#7D8A9E',
  text: '#EEF1F5',
  textMuted: '#A7B0BF',
};

export interface SignalTokens {
  success: string;
  successSubtle: string;
  warning: string;
  warningSubtle: string;
  danger: string;
  dangerSubtle: string;
}

/** Terracotta/cyan status accents instead of green/red — >= 6.8:1 on graphite. */
export const GRAPHITE_SIGNALS: SignalTokens = {
  success: '#67D6E6',
  successSubtle: '#0E2A30',
  warning: '#F0C75E',
  warningSubtle: '#2C2512',
  danger: '#EE8470',
  dangerSubtle: '#2E1A17',
};
