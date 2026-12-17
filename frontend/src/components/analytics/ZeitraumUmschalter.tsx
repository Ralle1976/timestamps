/**
 * ZeitraumUmschalter
 * Woche/Monat-Umschalter mit touch-tauglichen Zielen (>= 44px).
 */

import React from 'react';
import { cn } from '../../utils';
import type { ZeitraumTyp } from '../../types/analytics';

interface ZeitraumUmschalterProps {
  wert: ZeitraumTyp;
  onChange: (wert: ZeitraumTyp) => void;
  disabled?: boolean;
}

const OPTIONEN: Array<{ wert: ZeitraumTyp; label: string }> = [
  { wert: 'woche', label: 'Woche' },
  { wert: 'monat', label: 'Monat' },
];

export const ZeitraumUmschalter: React.FC<ZeitraumUmschalterProps> = ({
  wert,
  onChange,
  disabled = false,
}) => (
  <div
    className="inline-flex rounded-lg border border-ink-strong bg-surface p-1"
    role="group"
    aria-label="Auswertungszeitraum"
  >
    {OPTIONEN.map((option) => (
      <button
        key={option.wert}
        type="button"
        onClick={() => onChange(option.wert)}
        disabled={disabled}
        aria-pressed={wert === option.wert}
        className={cn(
          'min-h-[44px] rounded-md px-4 text-sm font-medium transition-colors disabled:opacity-50',
          wert === option.wert
            ? 'bg-primary-600 text-primary-contrast'
            : 'text-ink hover:bg-surface-sunken'
        )}
      >
        {option.label}
      </button>
    ))}
  </div>
);
