/**
 * Drawer für Urlaub und Fehlzeiten (Planer 2.0): die Team-Zeitachse des
 * Urlaubskontos öffnet sich über der Tafel — die laufende Planung bleibt
 * stehen, statt auf eine andere Seite zu springen. Die Zeitachse zeigt den
 * Zeitraum der Tafel, und der Tabulator bleibt im Drawer.
 */
import { useEffect, useId, useRef } from 'react';
import { Link } from 'react-router-dom';
import { X } from 'lucide-react';
import { AbwesenheitsMatrix } from '../../urlaub/AbwesenheitsMatrix';
import type { MatrixSpanne } from '../../urlaub/matrixZeitachse';
import type { Horizont } from './kalenderRaster';
import { KNOPF } from './Werkzeugleiste';

/** Die Zeitachse kennt höchstens einen Monat — das Quartal beginnt in seinem ersten. */
const SPANNE: Record<Horizont, MatrixSpanne> = {
  woche: '1w', zweiwochen: '2w', monat: 'monat', quartal: 'monat',
};
const FOKUSIERBAR = [
  'a[href]', 'button:not([disabled])', 'input:not([disabled])', 'select:not([disabled])',
  'textarea:not([disabled])', '[tabindex]:not([tabindex="-1"])',
].join(',');

interface Props {
  offen: boolean;
  onClose(): void;
  /** Horizont und erster Tag der Tafel — die Zeitachse startet im selben Zeitraum. */
  horizont: Horizont;
  start: string;
}

export default function FehlzeitenDrawer({ offen, onClose, horizont, start }: Props) {
  const schliessen = useRef<HTMLButtonElement>(null);
  const bereich = useRef<HTMLElement>(null);
  const titel = useId();

  useEffect(() => {
    if (!offen) return;
    const vorher = document.body.style.overflow;
    const rueckFokus = document.activeElement as HTMLElement | null;
    document.body.style.overflow = 'hidden';
    schliessen.current?.focus();
    const taste = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
      if (e.key !== 'Tab') return;
      const elemente = bereich.current?.querySelectorAll<HTMLElement>(FOKUSIERBAR);
      if (!elemente?.length) return;
      const erster = elemente[0];
      const letzter = elemente[elemente.length - 1];
      const draussen = !bereich.current?.contains(document.activeElement);
      if (e.shiftKey && (draussen || document.activeElement === erster)) {
        e.preventDefault();
        letzter.focus();
      } else if (!e.shiftKey && (draussen || document.activeElement === letzter)) {
        e.preventDefault();
        erster.focus();
      }
    };
    window.addEventListener('keydown', taste);
    return () => {
      document.body.style.overflow = vorher;
      window.removeEventListener('keydown', taste);
      rueckFokus?.focus();
    };
  }, [offen, onClose]);

  if (!offen) return null;
  return (
    <div className="fixed inset-0 z-50" role="dialog" aria-modal="true" aria-labelledby={titel}>
      <div aria-hidden="true" onClick={onClose} className="absolute inset-0 bg-black/40" />
      <aside ref={bereich} className="absolute right-0 top-0 flex h-full w-full max-w-3xl flex-col bg-surface shadow-xl">
        <div className="flex items-start justify-between gap-3 border-b border-ink-border px-4 py-3">
          <div>
            <h2 id={titel} className="text-base font-semibold text-ink">Urlaub &amp; Fehlzeiten</h2>
            <p className="text-xs text-ink-muted">
              Team-Zeitachse: wer ist wann abwesend. Beantragt und genehmigt wird weiter im Urlaubskonto.
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            {/* Neuer Tab: die Tafel bleibt mit ihrer angefangenen Zuweisung im ersten Tab stehen. */}
            <Link
              to="/urlaubskonto"
              target="_blank"
              rel="noopener noreferrer"
              className={KNOPF}
              title="Urlaubskonto in einem neuen Tab — die Tafel bleibt offen"
              data-testid="planer-fehlzeiten-seite"
            >
              Vollständige Seite
            </Link>
            <button
              ref={schliessen}
              type="button"
              onClick={onClose}
              aria-label="Schließen"
              className="flex h-[44px] w-10 items-center justify-center rounded-md border border-ink-strong text-ink hover:bg-surface-sunken"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto p-4">
          <AbwesenheitsMatrix
            key={`${horizont}|${start}`}
            initialSpanne={SPANNE[horizont]}
            initialAnchor={start}
            compactTitle
          />
        </div>
      </aside>
    </div>
  );
}
