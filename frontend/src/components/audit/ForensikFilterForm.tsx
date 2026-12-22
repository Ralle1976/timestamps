/**
 * Filter der Forensik-Zeitachse: Zeitraum, Mitarbeiter, Ereignistypen.
 * Reine Ansicht. Änderungen gehen an den Container, gesucht wird ausdrücklich über „Suchen“.
 */
import type { ReactNode } from 'react';
import { Button, Chip, Input, Select } from '../common';
import { cn } from '../../utils';
import { FORENSIK_TYPEN, type ForensikFilter } from './forensikUtils';

export interface ForensikFilterFormProps {
  filter: ForensikFilter;
  /** Klartext, wenn der Zeitraum nicht trägt; sperrt die Suche */
  zeitraumFehler: string | null;
  mitarbeiterOptionen: ReadonlyArray<{ id: string; name: string }>;
  /** Die Mitarbeiterliste war nicht ladbar; ohne Auswahl werden alle durchsucht */
  mitarbeiterFehler: boolean;
  loading: boolean;
  onFilter: (aenderung: Partial<ForensikFilter>) => void;
  onSuchen: () => void;
}

interface FeldProps {
  id: string;
  label: string;
  hinweis?: string;
  children: ReactNode;
}

function Feld({ id, label, hinweis, children }: FeldProps) {
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-ink">
        {label}
      </label>
      {children}
      {hinweis && <p className="mt-1 text-xs text-ink-muted">{hinweis}</p>}
    </div>
  );
}

export function ForensikFilterForm({
  filter,
  zeitraumFehler,
  mitarbeiterOptionen,
  mitarbeiterFehler,
  loading,
  onFilter,
  onSuchen,
}: ForensikFilterFormProps) {
  const ungueltig = zeitraumFehler !== null;
  const datumKlasse = cn('min-h-[44px] text-sm', ungueltig && 'border-danger-600');

  const toggleTyp = (typ: string) => {
    const typen = filter.typen.includes(typ)
      ? filter.typen.filter((t) => t !== typ)
      : [...filter.typen, typ];
    onFilter({ typen });
  };

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSuchen();
      }}
      aria-label="Forensik-Filter"
      className="space-y-4"
    >
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-[minmax(0,180px)_minmax(0,180px)_minmax(0,320px)]">
        <Feld id="forensik-von" label="Von">
          <Input
            id="forensik-von"
            type="date"
            value={filter.von}
            onChange={(event) => onFilter({ von: event.target.value })}
            aria-invalid={ungueltig}
            aria-describedby={ungueltig ? 'forensik-zeitraum' : undefined}
            className={datumKlasse}
          />
        </Feld>
        <Feld id="forensik-bis" label="Bis">
          <Input
            id="forensik-bis"
            type="date"
            value={filter.bis}
            onChange={(event) => onFilter({ bis: event.target.value })}
            aria-invalid={ungueltig}
            aria-describedby={ungueltig ? 'forensik-zeitraum' : undefined}
            className={datumKlasse}
          />
        </Feld>
        <Feld
          id="forensik-mitarbeiter"
          label="Mitarbeiter"
          hinweis={mitarbeiterFehler ? 'Mitarbeiterliste nicht verfügbar – es werden alle durchsucht.' : undefined}
        >
          <Select
            id="forensik-mitarbeiter"
            value={filter.mitarbeiterId}
            disabled={mitarbeiterFehler}
            onChange={(event) => onFilter({ mitarbeiterId: event.target.value })}
            className="min-h-[44px] text-sm"
          >
            <option value="">Alle Mitarbeiter</option>
            {mitarbeiterOptionen.map((option) => (
              <option key={option.id} value={option.id}>
                {option.name}
              </option>
            ))}
          </Select>
        </Feld>
      </div>

      <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
        <label
          htmlFor="forensik-nur-anomalien"
          className="flex min-h-[44px] cursor-pointer items-center gap-2 text-sm text-ink"
        >
          <input
            id="forensik-nur-anomalien"
            type="checkbox"
            checked={filter.nurAnomalien}
            onChange={(event) => onFilter({ nurAnomalien: event.target.checked })}
            className="h-6 w-6 shrink-0 rounded border-ink-border accent-primary-600"
          />
          Nur Auffälligkeiten
        </label>
        <Button type="submit" isLoading={loading} disabled={ungueltig}>
          Suchen
        </Button>
      </div>

      <fieldset className="min-w-0">
        <legend className="mb-2 text-sm font-medium text-ink">
          Ereignistypen
          <span className="font-normal text-ink-muted"> – nichts gewählt heißt alle</span>
        </legend>
        <div className="flex flex-wrap gap-2">
          {FORENSIK_TYPEN.map((typ) => (
            <Chip
              key={typ.value}
              aktiv={filter.typen.includes(typ.value)}
              onClick={() => toggleTyp(typ.value)}
            >
              {typ.label}
            </Chip>
          ))}
        </div>
      </fieldset>
    </form>
  );
}
