/**
 * Werkzeugleiste des Planers (Planer 2.0): Titel, Ansicht-Tabs, Zeithorizont
 * Woche / 2 Wochen / Monat / Quartal und Zeitraum-Navigation — alles in derselben Tafel.
 */
import type { ReactNode } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle, Boxes, CalendarClock, CalendarRange, ChevronLeft, ChevronRight, Layers, Monitor, Printer,
} from 'lucide-react';
import { BereichsHistorieButton } from '../../audit';
import { InfoTooltip, Input } from '../../common';
import { useAuth } from '../../../hooks';
import AnsichtTabs, { type AnsichtModus } from '../AnsichtTabs';
import { HORIZONTE, horizontNav, horizontTitel, isoHeute, type Horizont } from './kalenderRaster';
import { radioTasten } from './radioTasten';

export const KNOPF = 'inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken';
/** Nur Icon — der Name steht in title und aria-label. */
const ICON_KNOPF = 'inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-md border border-ink-strong bg-surface text-ink-muted hover:bg-surface-sunken lg:h-8 lg:w-8';

interface Props {
  ansicht: AnsichtModus;
  onAnsicht(m: AnsichtModus): void;
  horizont: Horizont;
  onHorizont(h: Horizont): void;
  start: string;
  ende: string;
  /** Tafel beginnt am Horizont-Anfang dieses Tags. */
  onAnker(iso: string): void;
  konflikte: { hart: number; weich: number };
  onFehlzeiten(): void;
  /** Urlaub und Krankheit gibt es nur bei Menschen — sonst fehlt der Einstieg. */
  mitFehlzeiten?: boolean;
  monitorOffen: boolean;
  onMonitor(): void;
  children?: ReactNode;
}

export default function Werkzeugleiste({
  ansicht, onAnsicht, horizont, onHorizont, start, ende, onAnker, konflikte,
  onFehlzeiten, mitFehlzeiten = true, monitorOffen, onMonitor, children,
}: Props) {
  const { isAdmin } = useAuth();
  const tasten = radioTasten(HORIZONTE.map((h) => h.id), horizont, onHorizont);
  const navigate = useNavigate();
  const n = konflikte.hart + konflikte.weich;
  const monitorTitel = monitorOffen ? 'Zweitmonitor ausblenden' : 'Zweitmonitor';
  return (
    <header className="space-y-3">
      <div className="zr-schichtkante-akzent flex flex-col gap-3 rounded-lg border border-ink-border bg-surface px-4 py-3 shadow-sm lg:flex-row lg:items-center lg:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <CalendarClock className="h-5 w-5 text-primary-ink" aria-hidden="true" />
            <h1 className="text-xl font-semibold tracking-tight text-ink">Ressourcenplaner</h1>
            {n > 0 && (
              <span
                className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-semibold tabular-nums ${konflikte.hart ? 'border-danger-600/30 bg-danger-50 text-danger-600' : 'border-ink-border bg-surface-sunken text-plan-under'}`}
              >
                <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                {n} Konflikte
              </span>
            )}
          </div>
          <p className="mt-1 hidden text-sm text-ink-muted md:block">Aufträge und Ressourcen in einer Tafel planen.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <AnsichtTabs ansicht={ansicht} onAnsicht={onAnsicht} />
          <div className="flex flex-wrap items-center gap-1.5">
            {mitFehlzeiten && (
              <button
                type="button"
                onClick={onFehlzeiten}
                title="Urlaub & Fehlzeiten"
                aria-label="Urlaub & Fehlzeiten"
                className={`${ICON_KNOPF} text-primary-ink`}
                data-testid="planer-fehlzeiten-oeffnen"
              >
                <CalendarRange className="h-4 w-4" aria-hidden="true" />
              </button>
            )}
            <button
              type="button"
              onClick={() => navigate('/planer/kapazitaet')}
              title="Kapazität & Serien"
              aria-label="Kapazität & Serien"
              className={`${ICON_KNOPF} hidden md:inline-flex`}
            >
              <Layers className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={() => navigate('/planer/ressourcen')}
              title="Ressourcen"
              aria-label="Ressourcen"
              className={ICON_KNOPF}
            >
              <Boxes className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={() => navigate(`/planer/druck?von=${start}&bis=${ende}&zoom=${horizont}`)}
              title="Druckansicht"
              aria-label="Druckansicht"
              className={`${ICON_KNOPF} hidden md:inline-flex`}
            >
              <Printer className="h-4 w-4" aria-hidden="true" />
            </button>
            {isAdmin && (
              <button
                type="button"
                onClick={onMonitor}
                aria-pressed={monitorOffen}
                title={monitorTitel}
                aria-label={monitorTitel}
                className={ICON_KNOPF}
              >
                <Monitor className="h-4 w-4" aria-hidden="true" />
              </button>
            )}
            <BereichsHistorieButton bereich="planung" label="Änderungshistorie" />
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 rounded-lg border border-ink-border bg-surface px-3 py-2">
        <div
          role="radiogroup"
          aria-label="Zeithorizont"
          onKeyDown={tasten.onKeyDown}
          className="inline-flex overflow-hidden rounded-md border border-ink-strong bg-surface"
        >
          {HORIZONTE.map(({ id, label }) => (
            <button
              key={id}
              type="button"
              role="radio"
              aria-checked={horizont === id}
              onClick={() => onHorizont(id)}
              data-testid={`planer-horizont-${id}`}
              data-radio={id}
              tabIndex={tasten.tabIndex(id)}
              className={`min-h-[44px] px-3 text-xs font-semibold ${horizont === id ? 'bg-primary-600 text-primary-contrast' : 'text-ink hover:bg-surface-sunken'}`}
            >
              {label}
            </button>
          ))}
        </div>

        <nav aria-label="Zeitraum" className="inline-flex items-center overflow-hidden rounded-md border border-ink-strong bg-surface">
          <button
            type="button"
            aria-label="Früherer Zeitraum"
            onClick={() => onAnker(horizontNav(horizont, start, -1))}
            className="flex h-[44px] w-10 items-center justify-center text-ink hover:bg-surface-sunken"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => onAnker(isoHeute())}
            title="Heute anzeigen"
            aria-label={`Zeitraum: ${horizontTitel(horizont, start, ende)}. Heute anzeigen`}
            className="min-h-[44px] px-3 text-sm font-semibold tabular-nums text-ink hover:bg-surface-sunken"
          >
            {horizontTitel(horizont, start, ende)}
          </button>
          <button
            type="button"
            aria-label="Späterer Zeitraum"
            onClick={() => onAnker(horizontNav(horizont, start, 1))}
            className="flex h-[44px] w-10 items-center justify-center text-ink hover:bg-surface-sunken"
          >
            <ChevronRight className="h-4 w-4" aria-hidden="true" />
          </button>
        </nav>

        <Input
          type="date"
          value={start}
          onChange={(e) => { if (e.target.value) onAnker(e.target.value); }}
          aria-label="Datum wählen — die Tafel beginnt am Horizont-Anfang dieses Tags"
          data-testid="planer-datum"
          className="min-w-[9.5rem] w-auto"
        />
        <InfoTooltip
          text="Woche, 2 Wochen, Monat oder Quartal — dieselbe Tafel, derselbe Planungsstand. Kalenderwochen, Wochenenden und Feiertage sind markiert; die Balken zeigen geplante gegen Soll-Stunden."
        />
        {children}
      </div>
    </header>
  );
}
