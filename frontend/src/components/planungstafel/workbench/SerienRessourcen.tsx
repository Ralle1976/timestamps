/**
 * Felder des Serien-Dialogs (Planer 2.0): die nach Typ gruppierte
 * Ressourcen-Auswahl und die Ausnahmetage der Serie.
 */
import { useState } from 'react';
import { Button, Input } from '../../common';
import { tagMonatJahr } from './kalenderRaster';
import type { Spur } from './spuren';

export const FELD_LABEL = 'block text-xs font-semibold text-ink-muted';

const SPUR_TYPEN: Spur['typ'][] = ['mitarbeiter', 'kolonne', 'fahrzeug', 'maschine'];
const TYP_LABEL: Record<Spur['typ'], string> = {
  mitarbeiter: 'Mitarbeiter', kolonne: 'Kolonnen', fahrzeug: 'Fahrzeuge', maschine: 'Maschinen',
};

export function RessourcenWaehler({ spuren, gewaehlt, onToggle, hinweis }: {
  spuren: Spur[];
  gewaehlt: string[];
  onToggle(spurId: string): void;
  hinweis?: string;
}) {
  return (
    <div className="sm:col-span-2">
      <p className={FELD_LABEL}>Ressourcen{hinweis ? ` — ${hinweis}` : ''}</p>
      <div className="max-h-28 overflow-y-auto rounded border border-ink-strong p-2">
        {spuren.length === 0 && <p className="text-xs text-ink-muted">Keine Zeilen in der Tafel.</p>}
        {SPUR_TYPEN.map((typ) => {
          const gruppe = spuren.filter((s) => s.typ === typ);
          if (!gruppe.length) return null;
          return (
            <div key={typ} className="mb-1 last:mb-0">
              <p className="px-1 text-[11px] font-semibold uppercase tracking-wide text-ink-muted">{TYP_LABEL[typ]}</p>
              {gruppe.map((s) => (
                <label
                  key={s.id}
                  className="flex min-h-[36px] cursor-pointer items-center gap-2 rounded px-1 text-sm text-ink hover:bg-surface-sunken"
                >
                  <input
                    type="checkbox"
                    checked={gewaehlt.includes(s.id)}
                    onChange={() => onToggle(s.id)}
                    data-testid={`serie-ressource-${s.id}`}
                    className="h-4 w-4 shrink-0 accent-primary-600"
                  />
                  <span className="min-w-0">
                    <span className="block truncate">{s.name}</span>
                    <span className="block truncate text-[11px] text-ink-muted">{s.untertitel}</span>
                  </span>
                </label>
              ))}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function AusnahmeTage({ tage, onHinzufuegen, onEntfernen }: {
  tage: string[];
  onHinzufuegen(datum: string): void;
  onEntfernen(datum: string): void;
}) {
  const [datum, setDatum] = useState('');
  return (
    <div className="sm:col-span-2">
      <p className={FELD_LABEL}>Ausnahmetage — Tage im Muster, die nicht geplant werden</p>
      <div className="flex flex-wrap items-center gap-2">
        <Input
          type="date" aria-label="Ausnahmetag" value={datum} className="w-[160px]"
          onChange={(e) => setDatum(e.target.value)} data-testid="serie-ausnahme-datum"
        />
        <Button
          variant="secondary" size="sm" disabled={!datum || tage.includes(datum)}
          onClick={() => { onHinzufuegen(datum); setDatum(''); }}
        >
          Hinzufügen
        </Button>
        {tage.map((d) => (
          <span key={d} className="inline-flex items-center gap-1 rounded border border-ink-border bg-surface-sunken px-2 py-1 text-xs text-ink">
            {tagMonatJahr(d)}
            <button
              type="button" aria-label={`Ausnahmetag ${tagMonatJahr(d)} entfernen`} onClick={() => onEntfernen(d)}
              className="flex h-6 w-6 items-center justify-center text-ink-muted hover:text-danger-600"
            >
              ✕
            </button>
          </span>
        ))}
      </div>
    </div>
  );
}
