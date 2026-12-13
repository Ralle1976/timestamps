/**
 * StundenzettelInbox (MS 13)
 * Die Abgaben, die auf Freigabe warten - aelteste zuerst. Ein Klick oeffnet
 * den Bogen in der Matrix darunter.
 */
import React from 'react';
import { Inbox } from 'lucide-react';
import { formatDate } from '../../utils';
import type { StundenzettelKopf } from '../../types';

interface Props {
  boegen: StundenzettelKopf[];
  aktivId: string | null;
  onOeffnen: (id: string) => void;
}

export const StundenzettelInbox: React.FC<Props> = ({ boegen, aktivId, onOeffnen }) => (
  <div>
    <div className="flex items-center gap-2">
      <Inbox className="h-4 w-4 text-ink-muted" />
      <h2 className="text-lg font-semibold text-ink">Zur Freigabe</h2>
      <span className="rounded bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
        {boegen.length}
      </span>
    </div>
    {boegen.length === 0 ? (
      <p className="mt-2 text-sm text-ink-muted">Keine offenen Abgaben.</p>
    ) : (
      <ul className="mt-2 divide-y divide-gray-100">
        {boegen.map((bogen) => (
          <li key={bogen.id}>
            <button
              type="button"
              onClick={() => onOeffnen(bogen.id)}
              className={`flex w-full items-center justify-between gap-3 rounded-md px-2 py-2 text-left text-sm transition-colors hover:bg-surface-sunken ${
                aktivId === bogen.id ? 'bg-primary-50' : ''
              }`}
            >
              <span className="font-medium text-ink">{bogen.user_name}</span>
              <span className="text-ink-muted">
                KW ab {formatDate(bogen.kw_start)} · {bogen.gesamt_stunden.replace('.', ',')} h
              </span>
              <span className="text-xs text-ink-muted">
                {bogen.abgegeben_am ? formatDate(bogen.abgegeben_am) : ''}
              </span>
            </button>
          </li>
        ))}
      </ul>
    )}
  </div>
);
