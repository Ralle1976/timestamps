/**
 * useFokusInsBild — setzt den Fokus auf `rahmen` und holt es in den sichtbaren
 * Bereich, sobald `anstoss` einen neuen Wert annimmt: ein Formular, das ein
 * Klick geöffnet hat, oder eine Meldung nach dem Absenden (#220). Gescrollt
 * wird nur so weit, dass das Element im Viewport liegt; der Abstand zu fixen
 * Elementen gehört als scroll-margin ans Element.
 */

import { useEffect, useRef } from 'react';

/** Als Objekt, damit dieselbe Meldung noch einmal als neuer Wert gilt und wieder ins Bild kommt. */
export interface Meldung {
  text: string;
}

export function useFokusInsBild<T extends HTMLElement = HTMLElement>(anstoss: unknown) {
  const rahmen = useRef<T | null>(null);

  useEffect(() => {
    const element = rahmen.current;
    if (!element) return;
    element.focus({ preventScroll: true });
    element.scrollIntoView({ block: 'nearest' });
  }, [anstoss]);

  return rahmen;
}
