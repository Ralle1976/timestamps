/**
 * Balance of the vacation account in the drawer's "Konten" tab (#108): the same
 * figures as "Mein Konto", without the master record that stays admin-only.
 */
import React from 'react';
import { InlineAlert } from '../common';
import type { KontoStand } from '../../services';
import { parseSafeNum, verbleibendTon } from '../../pages/urlaubskontoUtils';
import { formatNumberDe } from '../../utils/numberFormat';
import { cn } from '../../utils';
import { fmtDateDE } from './kontoFormat';

interface Props {
  stand?: KontoStand | null;
  fehler: string | null;
}

type StandWert = 'anspruch_anteilig_tage' | 'uebertrag_tage' | 'verbraucht_tage' | 'verbleibend_tage';

const KARTEN: { label: string; key: StandWert }[] = [
  { label: 'Anspruch anteilig', key: 'anspruch_anteilig_tage' },
  { label: 'Übertrag Vorjahr', key: 'uebertrag_tage' },
  { label: 'Verbraucht', key: 'verbraucht_tage' },
  { label: 'Verbleibend', key: 'verbleibend_tage' },
];

export const MitarbeiterUrlaubStand: React.FC<Props> = ({ stand, fehler }) => {
  if (stand === undefined) return null;
  if (fehler) {
    return (
      <InlineAlert variant="danger">
        {`Urlaubskonto konnte nicht geladen werden: ${fehler}`}
      </InlineAlert>
    );
  }
  if (!stand) {
    return (
      <InlineAlert variant="info" title="Kein Urlaubskonto">
        Für das gewählte Jahr ist noch kein Urlaubskonto angelegt. Admins legen es auf der
        Seite „Urlaubskonto“ an.
      </InlineAlert>
    );
  }

  const verfall = `Übertrag Vorjahr ${
    stand.uebertrag_verfallen ? 'verfallen am' : 'gültig bis'
  } ${fmtDateDE(stand.verfallen_am)} (§7 BUrlG)`;

  return (
    <section aria-label="Stand des Urlaubskontos" className="space-y-2">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {KARTEN.map(({ label, key }) => {
          const rest = key === 'verbleibend_tage';
          return (
            <div
              key={key}
              className={cn('rounded-lg border bg-surface-sunken p-3', rest && 'border-primary-600/40')}
            >
              <div className="text-xs text-ink-muted">{label}</div>
              <div
                className={cn(
                  'mt-1 font-mono text-lg font-semibold tabular-nums',
                  rest ? verbleibendTon(stand[key]) : 'text-ink'
                )}
              >
                {`${formatNumberDe(parseSafeNum(stand[key]))} Tage`}
              </div>
            </div>
          );
        })}
      </div>
      <p className="text-xs text-ink-muted">{verfall}</p>
    </section>
  );
};
