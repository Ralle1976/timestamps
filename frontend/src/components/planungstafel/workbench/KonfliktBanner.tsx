/**
 * Konflikt-Banner (Planer 2.0, Slice 2): Mitarbeiter-Einsätze mit hartem
 * Konflikt — die löst ein anderer Mitarbeiter auf. Das Banner führt zum
 * Ersatz-Assistenten; das Dreieck in der Zelle tut dasselbe.
 */
import { AlertTriangle } from 'lucide-react';
import type { EinsatzOut } from '../../../services/planungstafelService';
import type { KonfliktEinsatz } from './ersatzKonflikte';
import { tagMonatJahr } from './kalenderRaster';
import { SLOT_KURZ } from './schichtZeiten';

const MAX = 8;

export default function KonfliktBanner({ konflikte, onErsatz }: {
  konflikte: KonfliktEinsatz[];
  onErsatz(einsatz: EinsatzOut): void;
}) {
  if (!konflikte.length) return null;
  return (
    <section
      aria-label="Mitarbeiter-Einsätze mit Konflikt"
      data-testid="planer-konflikt-banner"
      className="rounded-lg border border-danger-600/40 bg-danger-50/40 px-3 py-2"
    >
      <h2 className="flex items-center gap-1.5 text-sm font-semibold text-danger-600">
        <AlertTriangle className="h-4 w-4 shrink-0 text-danger-600" aria-hidden="true" />
        {`${konflikte.length} ${konflikte.length === 1 ? 'Mitarbeiter-Einsatz' : 'Mitarbeiter-Einsätze'} mit Konflikt`}
      </h2>
      <ul className="mt-1 space-y-0.5">
        {konflikte.slice(0, MAX).map(({ einsatz, name, text }) => (
          <li key={einsatz.id} className="flex flex-wrap items-baseline gap-x-2 text-xs leading-5 text-ink">
            <span className="tabular-nums">{tagMonatJahr(einsatz.datum)}</span>
            <span>{SLOT_KURZ[einsatz.slot]}</span>
            <span className="font-semibold">{name}</span>
            {/* Schmal reicht die Zeile nicht: Der Grund bricht um, statt abgeschnitten zu werden. */}
            <span className="min-w-0 basis-full break-words sm:flex-1 sm:basis-0 sm:truncate" title={text}>{text}</span>
            <button
              type="button"
              onClick={() => onErsatz(einsatz)}
              data-testid="planer-ersatz-suchen"
              data-einsatz-id={einsatz.id}
              className="min-h-7 rounded-md border border-ink-strong bg-surface px-2 text-xs font-semibold text-ink hover:bg-surface-sunken"
            >
              Ersatz suchen
            </button>
          </li>
        ))}
      </ul>
      {konflikte.length > MAX && (
        <p className="mt-1 text-xs text-ink-muted">
          {`+ ${konflikte.length - MAX} weitere — das Konfliktdreieck in der Zelle anklicken`}
        </p>
      )}
    </section>
  );
}