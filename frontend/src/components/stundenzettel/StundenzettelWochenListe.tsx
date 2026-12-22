/**
 * StundenzettelWochenListe (MS 13)
 * Die Wochen des Jahres mit Status und Summe, dazu das Anlegen einer neuen
 * Woche. Die Woche wird als ISO-Woche gewaehlt (der Server verlangt Montag).
 */
import React from 'react';
import { FileText } from 'lucide-react';
import { Button } from '../common';
import { cn, formatDate } from '../../utils';
import type { StundenzettelKopf } from '../../types';

const STATUS_TEXT: Record<string, string> = {
  entwurf: 'Entwurf',
  abgegeben: 'Abgegeben',
  freigegeben: 'Freigegeben',
  storniert: 'Storniert',
};

const STATUS_KLASSE: Record<string, string> = {
  entwurf: 'bg-surface-sunken text-ink',
  abgegeben: 'bg-amber-100 text-amber-800',
  freigegeben: 'bg-green-100 text-green-800',
  storniert: 'bg-red-100 text-red-800',
};

interface Props {
  boegen: StundenzettelKopf[];
  jahr: number;
  aktivId: string | null;
  woche: string;
  busy: boolean;
  onJahr: (jahr: number) => void;
  onWoche: (woche: string) => void;
  onAnlegen: () => void;
  onOeffnen: (id: string) => void;
}

export const StundenzettelWochenListe: React.FC<Props> = ({
  boegen,
  jahr,
  aktivId,
  woche,
  busy,
  onJahr,
  onWoche,
  onAnlegen,
  onOeffnen,
}) => (
  <div>
    <div className="flex flex-wrap items-end justify-between gap-3">
      <h2 className="text-lg font-semibold text-ink">Meine Wochen</h2>
      <label className="text-sm text-ink-muted">
        Jahr
        <select
          value={jahr}
          onChange={(event) => onJahr(Number(event.target.value))}
          className="ms-2 rounded-md border border-ink-border px-2 py-1"
        >
          {[0, 1, 2].map((zurueck) => {
            const wert = new Date().getFullYear() - zurueck;
            return (
              <option key={wert} value={wert}>
                {wert}
              </option>
            );
          })}
        </select>
      </label>
    </div>

    {boegen.length === 0 ? (
      <p className="mt-3 text-sm text-ink-muted">Noch kein Stundenzettel in diesem Jahr.</p>
    ) : (
      <ul className="mt-3 divide-y divide-gray-100">
        {boegen.map((bogen) => (
          <li key={bogen.id}>
            <button
              type="button"
              onClick={() => onOeffnen(bogen.id)}
              className={cn(
                'flex w-full flex-wrap items-center justify-between gap-2 rounded-md px-2 py-2 text-left text-sm transition-colors hover:bg-surface-sunken',
                aktivId === bogen.id && 'bg-primary-50',
              )}
            >
              <span className="flex items-center gap-2 font-medium text-ink">
                <FileText className="h-4 w-4 text-ink-muted" />
                Woche ab {formatDate(bogen.kw_start)}
              </span>
              <span className="tabular-nums text-ink-muted">
                {bogen.gesamt_stunden.replace('.', ',')} h
              </span>
              <span
                className={cn(
                  'rounded px-2 py-0.5 text-xs font-medium',
                  STATUS_KLASSE[bogen.status],
                )}
              >
                {STATUS_TEXT[bogen.status]}
              </span>
            </button>
          </li>
        ))}
      </ul>
    )}

    <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-ink-border pt-4">
      <label className="text-sm text-ink">
        Neue Woche
        <input
          type="week"
          lang="de"
          value={woche}
          onChange={(event) => onWoche(event.target.value)}
          className="ms-2 rounded-md border border-ink-border px-2 py-1"
        />
      </label>
      <Button size="sm" onClick={onAnlegen} isLoading={busy}>
        Woche anlegen
      </Button>
      <span className="text-xs text-ink-muted">
        Netto-Stunden je Auftrag und Tag; die Woche beginnt am Montag.
      </span>
    </div>
  </div>
);
