/**
 * Grobplanungs-Raster (Auftragsplaner, Auslastungsmonitor): Zoomstufen und
 * Rahmenfarben. Die Feinplanung des Ressourcenplaners rechnet mit dem
 * Horizont aus workbench/kalenderRaster.
 */
export type Thema = 'hell' | 'dunkel' | 'kontrast';
export type Zoom = 'stunde' | 'tag' | 'woche' | 'zweiwochen' | 'vierwochen' | 'monat' | 'quartal';

/** Tage je Zoomstufe; Stunde/Tag zeigen einen Kalendertag. */
export const ZOOM_TAGE: Record<Zoom, number> = {
  stunde: 1, tag: 1, woche: 7, zweiwochen: 14, vierwochen: 28, monat: 31, quartal: 90,
};

/** Themenrahmen: Tabellen-/Textfarben je Thema. */
export const THEMEN: Record<Thema, {
  seite: string; tabelle: string; kopf: string; zeileKopf: string;
  abwesend: string; konflikt: string; badge: string;
}> = {
  hell: {
    seite: 'bg-surface text-ink',
    tabelle: 'border-ink-border',
    kopf: 'bg-surface-sunken text-ink',
    zeileKopf: 'bg-surface text-ink',
    abwesend: 'bg-surface-sunken text-ink',
    konflikt: 'ring-2 ring-inset ring-danger-600',
    badge: 'bg-surface/90 text-ink border border-ink-strong',
  },
  dunkel: {
    seite: 'bg-[#14161A] text-[#ECEBE6]',
    tabelle: 'border-[#2E333A]',
    kopf: 'bg-[#1B1E23] text-[#ECEBE6]',
    zeileKopf: 'bg-[#1B1E23] text-[#ECEBE6]',
    abwesend: 'bg-[#101216] text-[#A8A69E]',
    konflikt: 'ring-2 ring-[#FCA5A5]',
    badge: 'bg-[#1B1E23]/90 text-[#ECEBE6] border border-[#6B7484]',
  },
  kontrast: {
    seite: 'bg-black text-white',
    tabelle: 'border-white',
    kopf: 'bg-black text-white',
    zeileKopf: 'bg-black text-white',
    abwesend: 'bg-neutral-800 text-white',
    konflikt: 'ring-4 ring-yellow-300',
    badge: 'bg-black text-white border-2 border-white',
  },
};
