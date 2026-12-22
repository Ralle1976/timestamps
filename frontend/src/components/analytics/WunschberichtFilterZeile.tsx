/**
 * Eine Filterregel des Wunschberichts: Spalte, Operator, Wert(e).
 * Reine Ansicht; jede Änderung ersetzt die Regel im Container.
 * Spaltenwechsel und Operatorwechsel legen die Werte zurück, damit nie ein Wert
 * zur falschen Spaltenart abgeschickt wird.
 */
import type { ReactNode } from 'react';
import { Trash2 } from 'lucide-react';
import { Button, Input, Select } from '../common';
import type {
  WunschberichtFilter,
  WunschberichtKatalog,
  WunschberichtOperator,
  WunschberichtSpalteInfo,
} from '../../services/analyticsService';
import { ersterOperator, operatorenFuer, werteAnzahl } from './wunschberichtUtils';

export interface WunschberichtFilterZeileProps {
  katalog: WunschberichtKatalog | null;
  zeile: WunschberichtFilter;
  nr: number;
  /** Spalten, die es in der gewählten Quelle gibt */
  spalten: WunschberichtSpalteInfo[];
  onAendern: (zeile: WunschberichtFilter) => void;
  onEntfernen: () => void;
}

/** Datum und Uhrzeit bekommen den passenden Browser-Dialog statt freiem Text */
const EINGABE_TYP: Record<string, string> = { datum: 'date', zeit: 'time' };

function Feld({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-ink">
        {label}
      </label>
      {children}
    </div>
  );
}

function alsText(wert: WunschberichtFilter['wert']): string {
  if (Array.isArray(wert)) return wert.join(', ');
  return wert === undefined || wert === null ? '' : String(wert);
}

export function WunschberichtFilterZeile({
  katalog,
  zeile,
  nr,
  spalten,
  onAendern,
  onEntfernen,
}: WunschberichtFilterZeileProps) {
  const spalte = spalten.find((s) => s.key === zeile.spalte);
  const art = spalte?.art ?? 'text';
  const anzahl = werteAnzahl(katalog, zeile.operator);
  const eingabeTyp = EINGABE_TYP[art] ?? 'text';
  const istListe = anzahl === 3;
  const istJaNein = art === 'bool';
  const id = (name: string) => `wb-filter-${nr}-${name}`;
  const eingabeKlasse = 'min-h-[44px] text-sm';

  return (
    <div className="grid gap-3 rounded-lg border border-ink-border bg-surface-sunken p-3 sm:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_minmax(0,1.2fr)_auto] sm:items-end">
      <Feld id={id('spalte')} label={`Filter ${nr}: Spalte`}>
        <Select
          id={id('spalte')}
          value={zeile.spalte}
          onChange={(event) =>
            onAendern({ spalte: event.target.value, operator: ersterOperator(katalog, event.target.value) })
          }
          className={eingabeKlasse}
        >
          <option value="">Spalte wählen</option>
          {spalten.map((eintrag) => (
            <option key={eintrag.key} value={eintrag.key}>
              {eintrag.label}
            </option>
          ))}
        </Select>
      </Feld>

      <Feld id={id('operator')} label={`Filter ${nr}: Operator`}>
        <Select
          id={id('operator')}
          value={zeile.operator}
          disabled={!zeile.spalte}
          onChange={(event) =>
            onAendern({ spalte: zeile.spalte, operator: event.target.value as WunschberichtOperator })
          }
          className={eingabeKlasse}
        >
          <option value="" disabled>
            Operator wählen
          </option>
          {operatorenFuer(katalog, zeile.spalte).map((operator) => (
            <option key={operator.key} value={operator.key}>
              {operator.label}
            </option>
          ))}
        </Select>
      </Feld>

      <div className={anzahl === 2 ? 'grid grid-cols-2 gap-2' : undefined}>
        {anzahl === 0 ? (
          <Feld id={id('wert')} label={`Filter ${nr}: Wert`}>
            <p id={id('wert')} className="flex min-h-[44px] items-center text-sm text-ink-muted">
              kein Wert erforderlich
            </p>
          </Feld>
        ) : istJaNein ? (
          <Feld id={id('wert')} label={`Filter ${nr}: Wert`}>
            <Select
              id={id('wert')}
              value={alsText(zeile.wert)}
              onChange={(event) => onAendern({ ...zeile, wert: event.target.value })}
              className={eingabeKlasse}
            >
              <option value="">Wert wählen</option>
              <option value="ja">ja</option>
              <option value="nein">nein</option>
            </Select>
          </Feld>
        ) : (
          <Feld id={id('wert')} label={`Filter ${nr}: Wert`}>
            <Input
              id={id('wert')}
              type={eingabeTyp}
              placeholder={istListe ? 'Wert 1, Wert 2, …' : 'Wert'}
              value={alsText(zeile.wert)}
              onChange={(event) => onAendern({ ...zeile, wert: event.target.value })}
              className={eingabeKlasse}
            />
          </Feld>
        )}
        {anzahl === 2 && (
          <Feld id={id('wert-2')} label={`Filter ${nr}: zweite Grenze`}>
            <Input
              id={id('wert-2')}
              type={eingabeTyp}
              placeholder="Wert bis"
              value={zeile.wert_2 ?? ''}
              onChange={(event) => onAendern({ ...zeile, wert_2: event.target.value })}
              className={eingabeKlasse}
            />
          </Feld>
        )}
      </div>

      <Button
        type="button"
        variant="ghost"
        size="sm"
        aria-label={`Filter ${nr} entfernen`}
        onClick={onEntfernen}
        className="text-danger-600 hover:bg-danger-50"
      >
        <Trash2 className="me-1.5 h-4 w-4" aria-hidden="true" />
        Entfernen
      </Button>
    </div>
  );
}
