/**
 * ZellButton — die bedienbare Zelle der Team-Matrix.
 *
 * Sichtbar bleiben Status-Badge, Stunden und Zahl der Fehlbuchungen; die
 * Begruendung steht im title (Maus) und im Accessible Name. Klick oder Antippen
 * klappt die Detailzeile (ZellDetails) unter dem Mitarbeiter auf.
 */

import React from 'react';
import { cn } from '../../utils';
import { formatStunden } from '../../utils/kalender';
import { StatusBadge } from './StatusBadge';
import type { MatrixLegendeEintrag, MatrixZelle } from '../../types';

interface ZellButtonProps {
  id: string;
  testId: string;
  mitarbeiterName: string;
  /** Wochentag und Datum, im TeamMatrix je Tag einmal formatiert. */
  datumsLabel: string;
  zelle: MatrixZelle;
  legende?: MatrixLegendeEintrag;
  offen: boolean;
  /** id der aufgeklappten Detailzeile, auf die aria-controls zeigt. */
  detailsId: string;
  onToggle: () => void;
}

/** Fehlbuchungen, Hinweise und Sperrgrund als eine Zeile; null, wenn nichts vorliegt. */
function befundTitel(
  fehlbuchungen: string[],
  hinweise: string[],
  gesperrt: boolean,
  sperrGrund?: string | null
): string | null {
  const teile: string[] = [];
  if (fehlbuchungen.length > 0) teile.push(`Fehlbuchungen: ${fehlbuchungen.join('; ')}`);
  if (hinweise.length > 0) teile.push(`Hinweise: ${hinweise.join('; ')}`);
  if (gesperrt) teile.push(`Export gesperrt: ${sperrGrund ?? 'offener Korrekturantrag'}`);
  return teile.length === 0 ? null : teile.join(' | ');
}

export const ZellButton: React.FC<ZellButtonProps> = ({
  id,
  testId,
  mitarbeiterName,
  datumsLabel,
  zelle,
  legende,
  offen,
  detailsId,
  onToggle,
}) => {
  const befund = befundTitel(
    zelle.fehlbuchungen,
    zelle.hinweise,
    zelle.export_gesperrt,
    zelle.export_sperre_grund
  );
  const stunden =
    zelle.netto_stunden > 0 ? formatStunden(zelle.netto_stunden * 3600) : null;
  // Der Accessible Name nennt alles Sichtbare der Zelle.
  const label = [
    `${mitarbeiterName}, ${datumsLabel}`,
    `${legende?.label ?? zelle.status}${stunden ? `, ${stunden}` : ''}`,
    befund,
  ]
    .filter(Boolean)
    .join(' – ');

  return (
    <button
      type="button"
      id={id}
      data-testid={testId}
      title={befund ?? zelle.status}
      aria-label={label}
      aria-expanded={offen}
      aria-controls={offen ? detailsId : undefined}
      onClick={onToggle}
      className={cn(
        'relative inline-flex min-h-[44px] w-full flex-col items-center justify-center gap-0.5 px-1 py-1.5 align-middle hover:bg-surface-sunken/60 focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary-500',
        offen && 'bg-primary-100/70 ring-2 ring-inset ring-primary-600'
      )}
    >
      <StatusBadge status={zelle.status} kompakt exportGesperrt={zelle.export_gesperrt} />
      {stunden && (
        <div className="text-[10px] tabular-nums text-ink-muted">{stunden}</div>
      )}
      {zelle.fehlbuchungen.length > 0 && (
        <div className="text-[10px] font-medium text-red-700">
          {zelle.fehlbuchungen.length} Fehlb.
        </div>
      )}
    </button>
  );
};
