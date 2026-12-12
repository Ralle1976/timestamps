/**
 * Kanonische Fehlzeiten-Metadaten inkl. Lohn-Wertung und barrierefreier
 * Farbcodierung (immer Farbe + Kuerzel + Label, WCAG-Kontrast >= 4.5:1).
 */

export type FehlzeitGruppe =
  | 'urlaub'
  | 'krank_lfz'
  | 'krank_ohne_lfz'
  | 'ueberstundenabbau'
  | 'sonstige_fehlzeit';

export interface FehlzeitStyle {
  gruppe: FehlzeitGruppe;
  kuerzel: string;
  label: string;
  kurzLabel: string;
  lohnWertung: string;
  /** Hochkontrast-Badge-Klassen fuer Zellen & Legende */
  badgeClass: string;
  /** Rahmen-/Schichtkante-Akzent */
  borderClass: string;
}

export const FEHLZEIT_LEGENDE: FehlzeitStyle[] = [
  {
    gruppe: 'urlaub',
    kuerzel: 'U',
    label: 'Urlaub',
    kurzLabel: 'Urlaub',
    lohnWertung: 'Bezahlt · mindert Urlaubskonto',
    badgeClass: 'bg-[#15803D] text-white border-[#14532D]',
    borderClass: 'border-l-[#15803D]',
  },
  {
    gruppe: 'krank_lfz',
    kuerzel: 'K',
    label: 'Krank mit LFZ (≤ 6 W.)',
    kurzLabel: 'Krank (LFZ)',
    lohnWertung: 'Bezahlt nach EFZG (AG)',
    badgeClass: 'bg-[#B91C1C] text-white border-[#7F1D1D]',
    borderClass: 'border-l-[#B91C1C]',
  },
  {
    gruppe: 'krank_ohne_lfz',
    kuerzel: 'K0',
    label: 'Krank ohne LFZ (> 6 W.)',
    kurzLabel: 'Krank ohne LFZ',
    lohnWertung: 'Unbezahlt AG · Krankengeld',
    badgeClass: 'bg-[#7F1D1D] text-white border-[#450A0A] ring-1 ring-inset ring-amber-300',
    borderClass: 'border-l-[#7F1D1D]',
  },
  {
    gruppe: 'ueberstundenabbau',
    kuerzel: 'ÜA',
    label: 'Überstundenabbau',
    kurzLabel: 'Überstundenabbau',
    lohnWertung: 'Freizeitausgleich · Zeitkonto',
    badgeClass: 'bg-[#C2410C] text-white border-[#9A3412]',
    borderClass: 'border-l-[#C2410C]',
  },
  {
    gruppe: 'sonstige_fehlzeit',
    kuerzel: 'SF',
    label: 'Sonstige Fehlzeit',
    kurzLabel: 'Sonstige',
    lohnWertung: 'Sonderurlaub / unbezahlt (markiert)',
    badgeClass: 'bg-[#5E5A50] text-white border-[#1C1B18]',
    borderClass: 'border-l-[#5E5A50]',
  },
];

const BY_GRUPPE: Record<string, FehlzeitStyle> = Object.fromEntries(
  FEHLZEIT_LEGENDE.map((item) => [item.gruppe, item])
);

export function fehlzeitGruppeVonTyp(typ: string): FehlzeitGruppe {
  switch (typ) {
    case 'urlaub':
      return 'urlaub';
    case 'krank':
      return 'krank_lfz';
    case 'krank_ohne_lfz':
      return 'krank_ohne_lfz';
    case 'fza':
    case 'gleitzeit':
      return 'ueberstundenabbau';
    default:
      return 'sonstige_fehlzeit';
  }
}

export function fehlzeitStyleFuer(typOderGruppe: string): FehlzeitStyle {
  if (typOderGruppe in BY_GRUPPE) {
    return BY_GRUPPE[typOderGruppe];
  }
  return BY_GRUPPE[fehlzeitGruppeVonTyp(typOderGruppe)] ?? FEHLZEIT_LEGENDE[4];
}
