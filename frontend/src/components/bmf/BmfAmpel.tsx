/**
 * Ampel der BMF-Pauschalen: drei Lichter in fester Reihenfolge - Kreis, Dreieck,
 * Achteck. Der aktive Zustand traegt Farbe, Schriftschnitt und Unterlinie; die
 * Form unterscheidet die Zustaende auch ohne Farbsehen.
 */
import React from 'react';
import { AlertOctagon, AlertTriangle, CheckCircle2 } from 'lucide-react';
import type { BmfStatus } from '../../services/bmfService';
import { cn } from '../../utils';

const STATUS_LABEL: Record<BmfStatus, string> = {
  bestaetigt: 'Bestätigt',
  standard: 'Nicht bestätigt',
  fehlt: 'Kein Tabellenstand',
};

const LICHTER: {
  status: BmfStatus;
  Icon: React.ComponentType<{ className?: string }>;
  aktiv: string;
}[] = [
  { status: 'bestaetigt', Icon: CheckCircle2, aktiv: 'border-success-600 text-success-600' },
  { status: 'standard', Icon: AlertTriangle, aktiv: 'border-warning-600 text-warning-600' },
  { status: 'fehlt', Icon: AlertOctagon, aktiv: 'border-danger-600 text-danger-600' },
];

interface Props {
  /** `fallback` (Registry nicht lesbar) ist keiner der drei Zustaende: kein Licht aktiv. */
  status: BmfStatus | 'fallback';
}

export const BmfAmpel: React.FC<Props> = ({ status }) => (
  <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-label="Zustand der BMF-Pauschalen">
    {LICHTER.map(({ status: licht, Icon, aktiv }) => {
      const istAktiv = status === licht;
      return (
        <li
          key={licht}
          aria-current={istAktiv ? 'true' : undefined}
          className={cn(
            'flex items-center gap-1 border-b-2 pb-0.5',
            istAktiv ? cn('font-semibold text-ink', aktiv) : 'border-transparent text-ink-muted'
          )}
        >
          <Icon className="h-3.5 w-3.5" aria-hidden="true" />
          {STATUS_LABEL[licht]}
        </li>
      );
    })}
  </ul>
);
