/**
 * AnsichtTabs (MS 10 Leitstand): Umschalter der Planer-Ansichten
 * (Board, Auftragsplaner, Auslastungsmonitor, Arbeitsplaene) als
 * barrierefreie Tabliste ueber dem Board.
 */
import React from 'react';
import { useI18n } from '../../i18n';

export type AnsichtModus = 'board' | 'auftraege' | 'auslastung' | 'arbeitsplaene';

const TABS: Array<{ wert: AnsichtModus; label: string | null }> = [
  { wert: 'board', label: 'arbeitsplaene.tabBoard' },
  { wert: 'auftraege', label: null },
  { wert: 'auslastung', label: null },
  { wert: 'arbeitsplaene', label: 'arbeitsplaene.tabPlans' },
];

interface Props {
  ansicht: AnsichtModus;
  onAnsicht: (modus: AnsichtModus) => void;
}

export default function AnsichtTabs({ ansicht, onAnsicht }: Props) {
  const { t } = useI18n();
  return (
    <div
      role="tablist"
      aria-label="Planer Ansicht"
      className="flex flex-wrap gap-1 rounded-md border border-ink-strong bg-surface p-1"
    >
      {TABS.map(({ wert, label }) => (
        <button
          key={wert}
          type="button"
          role="tab"
          aria-selected={ansicht === wert}
          data-testid={`planer-mode-${wert}`}
          onClick={() => onAnsicht(wert)}
          className={
            ansicht === wert
              ? 'min-h-[44px] rounded bg-primary-600 px-3 py-1.5 text-xs font-semibold text-primary-contrast'
              : 'min-h-[44px] rounded bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken'
          }
        >
          {label === null
            ? wert === 'auftraege' ? 'Auftragsplaner' : 'Auslastungsmonitor'
            : t(label)}
        </button>
      ))}
    </div>
  );
}
