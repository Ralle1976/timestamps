/**
 * Tastatur einer Radiogroup (WAI-ARIA): Pfeiltasten wählen den Nachbarn,
 * und nur der gewählte Knopf liegt im Tabstopp.
 */
import type { KeyboardEvent } from 'react';

export function radioTasten<T extends string>(
  ids: readonly T[], aktuell: T, waehlen: (id: T) => void,
): { onKeyDown(e: KeyboardEvent<HTMLElement>): void; tabIndex(id: T): number } {
  const onKeyDown = (e: KeyboardEvent<HTMLElement>) => {
    const schritt = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1
      : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0;
    if (!schritt) return;
    e.preventDefault();
    const next = ids[(ids.indexOf(aktuell) + schritt + ids.length) % ids.length];
    waehlen(next);
    e.currentTarget.querySelector<HTMLElement>(`[data-radio="${next}"]`)?.focus();
  };
  return { onKeyDown, tabIndex: (id) => (id === aktuell ? 0 : -1) };
}
