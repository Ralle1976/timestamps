/**
 * Ton der sticky Datumskopfzelle der AbwesenheitsMatrix — pure Helfer ohne React-Anteil.
 * Genau EINE Hintergrund-Klasse je Zelle: die Sticky-Zelle braucht eine deckende Fläche,
 * und `.bg-surface-sunken` stünde im Stylesheet hinter Heute- und Kollisionston und
 * würde beide überdecken. Rangfolge wie vor dem Sticky-Kopf: Heute > Wochenende > Kollision.
 */
const TON_HEUTE = 'bg-primary-50 text-primary-ink ring-1 ring-inset ring-primary-600/40';
const TON_WOCHENENDE = 'bg-surface-sunken text-ink-muted';
const TON_KOLLISION = 'bg-danger-50 text-danger-600';
const TON_STANDARD = 'bg-surface-sunken';

export function kopfZellenTon(isHeute: boolean, isWeekend: boolean, hatKollision: boolean): string {
  if (isHeute) return TON_HEUTE;
  if (isWeekend) return TON_WOCHENENDE;
  if (hatKollision) return TON_KOLLISION;
  return TON_STANDARD;
}
