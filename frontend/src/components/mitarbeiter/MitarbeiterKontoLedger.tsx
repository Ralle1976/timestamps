/**
 * Account ledger of the employee drawer (overtime in hours, vacation in days).
 * From `sm` upwards a table, below a stacked list: the GoBD storno action stays
 * reachable on a phone without scrolling sideways (#108).
 */
import React from 'react';
import { RotateCcw } from 'lucide-react';
import { Button } from '../common';
import type { KontoBewegung } from '../../services';
import { cn } from '../../utils';
import { VORGANG_LABELS, fmtDateDE, fmtDeNum } from './kontoFormat';

interface Props {
  rows: KontoBewegung[];
  einheit: 'Std' | 'Tage';
  jahr: number;
  canBookAccounts: boolean;
  stornierteIds: Set<string>;
  stornoTargetId: string | null;
  stornoGrund: string;
  onStartStorno: (id: string) => void;
  onStornoGrundChange: (grund: string) => void;
  onConfirmStorno: (bewegung: KontoBewegung) => void;
  onCancelStorno: () => void;
}

export const MitarbeiterKontoLedger: React.FC<Props> = ({
  rows,
  einheit,
  jahr,
  canBookAccounts,
  stornierteIds,
  stornoTargetId,
  stornoGrund,
  onStartStorno,
  onStornoGrundChange,
  onConfirmStorno,
  onCancelStorno,
}) => {
  const vorgang = (b: KontoBewegung) => VORGANG_LABELS[b.vorgangsart] ?? b.vorgangsart;
  const betrag = (b: KontoBewegung) => `${fmtDeNum(b.betrag, 2, true)} ${einheit}`;
  const betragTon = (b: KontoBewegung) =>
    Number(b.betrag) >= 0 ? 'text-emerald-700' : 'text-red-700';

  const aktion = (b: KontoBewegung) => {
    const hinweis = <span className="text-xs text-ink-muted">—</span>;
    if (b.vorgangsart === 'storno') {
      return <span className="text-xs text-ink-muted">Stornobuchung</span>;
    }
    if (stornierteIds.has(b.id)) {
      return <span className="text-xs text-ink-muted">Storniert</span>;
    }
    if (!canBookAccounts) return hinweis;
    if (stornoTargetId !== b.id) {
      return (
        <Button
          type="button"
          size="sm"
          variant="secondary"
          onClick={() => onStartStorno(b.id)}
        >
          <RotateCcw className="me-1 h-3 w-3" aria-hidden="true" />
          Stornieren
        </Button>
      );
    }
    // Full width on a phone, fixed width inside the table from `sm` upwards.
    return (
      <div className="flex w-full items-center justify-end gap-1.5 sm:w-auto">
        <input
          type="text"
          aria-label="Stornogrund"
          value={stornoGrund}
          onChange={(e) => onStornoGrundChange(e.target.value)}
          placeholder="Stornogrund..."
          className="min-h-[44px] min-w-0 flex-1 rounded border border-ink-border bg-surface px-2 py-1 text-xs sm:w-36 sm:flex-none"
        />
        <Button
          type="button"
          size="sm"
          variant="danger"
          aria-label="Storno bestätigen"
          onClick={() => onConfirmStorno(b)}
        >
          OK
        </Button>
        <Button
          type="button"
          size="sm"
          variant="secondary"
          aria-label="Storno abbrechen"
          onClick={onCancelStorno}
        >
          ×
        </Button>
      </div>
    );
  };

  const leerText = `Keine Kontobewegungen im Jahr ${jahr}.`;

  return (
    <div data-testid="konto-ledger">
      <div className="hidden overflow-x-auto rounded-lg border border-ink-border sm:block">
        <table aria-label="Kontobewegungen" className="min-w-full divide-y divide-ink-border text-sm">
          <thead className="bg-surface-sunken text-left text-xs font-semibold text-ink-muted">
            <tr>
              <th scope="col" className="px-3 py-2">Datum</th>
              <th scope="col" className="px-3 py-2">Vorgang</th>
              <th scope="col" className="px-3 py-2 text-right">Betrag</th>
              <th scope="col" className="px-3 py-2">Begründung</th>
              <th scope="col" className="px-3 py-2 text-right">GoBD-Storno</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-ink-border">
            {rows.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-3 py-6 text-center text-sm text-ink-muted">
                  {leerText}
                </td>
              </tr>
            ) : (
              rows.map((b) => (
                <tr key={b.id} data-bewegung-id={b.id}>
                  <td className="px-3 py-2 font-mono text-xs text-ink">{fmtDateDE(b.gueltig_am)}</td>
                  <td className="px-3 py-2 text-xs font-semibold text-ink">{vorgang(b)}</td>
                  <td
                    className={cn(
                      'whitespace-nowrap px-3 py-2 text-right font-mono font-semibold tabular-nums',
                      betragTon(b)
                    )}
                  >
                    {betrag(b)}
                  </td>
                  <td className="break-words px-3 py-2 text-xs text-ink">{b.grund}</td>
                  <td className="px-3 py-2 text-right">{aktion(b)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <ul
        aria-label="Kontobewegungen"
        className="divide-y divide-ink-border rounded-lg border border-ink-border sm:hidden"
      >
        {rows.length === 0 ? (
          <li className="px-3 py-6 text-center text-sm text-ink-muted">{leerText}</li>
        ) : (
          rows.map((b) => (
            <li key={b.id} data-bewegung-id={b.id} className="px-3 py-3">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="text-xs font-semibold text-ink">{vorgang(b)}</div>
                  <div className="font-mono text-xs text-ink-muted">{fmtDateDE(b.gueltig_am)}</div>
                </div>
                <div className={cn('shrink-0 font-mono text-sm font-semibold tabular-nums', betragTon(b))}>
                  {betrag(b)}
                </div>
              </div>
              {b.grund && <p className="mt-1 break-words text-xs text-ink">{b.grund}</p>}
              <div className="mt-2 flex justify-end">{aktion(b)}</div>
            </li>
          ))
        )}
      </ul>
    </div>
  );
};
