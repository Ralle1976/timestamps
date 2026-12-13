/**
 * AnsichtUmschalter — Tag | Liste | Woche | Monat | Team-Matrix.
 * Segmented Control mit aria-pressed; Touch-Ziele >= 44px.
 */

import React from 'react';
import { CalendarDays, Grid3X3, List, Sun, Users } from 'lucide-react';
import { cn } from '../../utils';
import { ANSICHTEN, type KalenderAnsicht } from '../../utils/kalender';

const ICONS = {
  tag: Sun,
  liste: List,
  woche: CalendarDays,
  monat: Grid3X3,
  team: Users,
} as const;

interface AnsichtUmschalterProps {
  ansicht: KalenderAnsicht;
  onChange: (ansicht: KalenderAnsicht) => void;
  teamErlaubt: boolean;
}

export const AnsichtUmschalter: React.FC<AnsichtUmschalterProps> = ({
  ansicht,
  onChange,
  teamErlaubt,
}) => (
  <div
    role="group"
    aria-label="Ansicht wählen"
    className="flex flex-wrap gap-1 rounded-lg border border-ink-border bg-surface-sunken p-1"
  >
    {ANSICHTEN.map(({ id, label }) => {
      const Icon = ICONS[id];
      const deaktiviert = id === 'team' && !teamErlaubt;
      return (
        <button
          key={id}
          type="button"
          onClick={() => onChange(id)}
          aria-pressed={ansicht === id}
          disabled={deaktiviert}
          title={
            deaktiviert
              ? 'Team-Matrix ist Sachbearbeitern (Admin/Kolonnenführer) vorbehalten'
              : label
          }
          className={cn(
            'inline-flex min-h-[44px] items-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-primary-500 focus:ring-offset-1',
            ansicht === id
              ? 'bg-surface text-primary-700 shadow-sm ring-1 ring-blue-200'
              : 'text-ink-muted hover:bg-surface hover:text-ink',
            deaktiviert && 'cursor-not-allowed opacity-50 hover:bg-transparent'
          )}
        >
          <Icon className="h-4 w-4" aria-hidden />
          {label}
        </button>
      );
    })}
  </div>
);
