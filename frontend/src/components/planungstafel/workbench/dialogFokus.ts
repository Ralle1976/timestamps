import { useEffect, useRef } from 'react';

const FOKUSIERBAR = [
  'a[href]', 'button:not([disabled])', 'input:not([disabled])', 'select:not([disabled])',
  'textarea:not([disabled])', '[tabindex]:not([tabindex="-1"])',
].join(',');

/**
 * Fokusführung eines Dialogs: Der Fokus startet in der Karte (tabIndex={-1})
 * statt hinter dem Overlay, Tab bleibt in der Karte, Escape schließt, die
 * Seite dahinter scrollt nicht — und beim Schließen geht der Fokus an das
 * öffnende Element zurück. Der Dialog muss unter dem Öffnen gemountet werden.
 */
export function useDialogFokus<T extends HTMLElement>(onEscape: () => void) {
  const bereich = useRef<T>(null);
  // Beim Rendern steht der Fokus noch auf dem öffnenden Element — ein Feld mit
  // autoFocus im Dialog nimmt ihn erst beim Einhängen.
  const opener = useRef<HTMLElement | null>(
    document.activeElement instanceof HTMLElement ? document.activeElement : null,
  );
  const schliessen = useRef(onEscape);
  schliessen.current = onEscape;
  useEffect(() => {
    const karte = bereich.current;
    const rueckFokus = opener.current;
    if (karte && !karte.contains(document.activeElement)) karte.focus();
    const vorher = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const taste = (e: KeyboardEvent) => {
      // Am Fenster, nicht an der Karte: Eine deaktivierte Schaltfläche gibt den
      // Fokus her — nach „Vorschau" läge er sonst nirgends, und Escape träfe nichts.
      if (e.key === 'Escape') {
        // Nicht weiterreichen: Ein zweites offenes Overlay (z. B. der
        // Fehlzeiten-Drawer) darf nicht mitschließen.
        e.preventDefault();
        e.stopPropagation();
        schliessen.current();
        return;
      }
      if (e.key !== 'Tab' || !karte) return;
      const elemente = Array.from(karte.querySelectorAll<HTMLElement>(FOKUSIERBAR));
      const erster = elemente[0];
      const letzter = elemente[elemente.length - 1];
      if (!erster || !letzter) {
        e.preventDefault();
        karte.focus();
        return;
      }
      const aktiv = document.activeElement;
      // Die Karte selbst steht vor dem ersten Element: Shift+Tab von ihr geht zum letzten.
      const vorErstem = aktiv === karte || !karte.contains(aktiv);
      if (e.shiftKey && (vorErstem || aktiv === erster)) {
        e.preventDefault();
        letzter.focus();
      } else if (!e.shiftKey && (aktiv === letzter || !karte.contains(aktiv))) {
        e.preventDefault();
        erster.focus();
      }
    };
    window.addEventListener('keydown', taste);
    return () => {
      window.removeEventListener('keydown', taste);
      document.body.style.overflow = vorher;
      // Hängt die Karte noch, räumt React nur Effekte auf (StrictMode) — der Dialog bleibt offen.
      if (karte?.isConnected === false) rueckFokus?.focus();
    };
  }, []);
  return bereich;
}
