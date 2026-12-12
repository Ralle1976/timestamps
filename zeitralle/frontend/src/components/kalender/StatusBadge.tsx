/**
 * StatusBadge — Status der Team-Matrix als Farbe + Icon + Text.
 *
 * Farbe allein reicht nicht (Farbsehschwäche, Druck, Screenreader):
 * jedes Badge traegt Icon und Beschriftung. Die Langbeschreibung steht
 * im title/aria-label der Zelle.
 */

import React from 'react';
import { Lock } from 'lucide-react';
import { cn } from '../../utils';
import { STATUS_META } from './statusMeta';
import type { MatrixStatus } from '../../types';

interface StatusBadgeProps {
  status: MatrixStatus;
  kompakt?: boolean;
  exportGesperrt?: boolean;
  className?: string;
  title?: string;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  status,
  kompakt = false,
  exportGesperrt = false,
  className,
  title,
}) => {
  const meta = STATUS_META[status] ?? STATUS_META.frei;
  const Icon = meta.icon;
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-xs font-medium',
        meta.klassen,
        className
      )}
      title={title ?? meta.label}
    >
      <Icon className={kompakt ? 'h-3.5 w-3.5 shrink-0' : 'h-4 w-4 shrink-0'} aria-hidden />
      <span className={kompakt ? 'sr-only sm:not-sr-only' : undefined}>
        {kompakt ? meta.kurz : meta.label}
      </span>
      {exportGesperrt && (
        <>
          <Lock className="h-3.5 w-3.5 shrink-0" aria-hidden />
          <span className="sr-only">Export gesperrt</span>
        </>
      )}
    </span>
  );
};

export const ExportSperreBadge: React.FC<{ grund?: string | null }> = ({ grund }) => (
  <span
    className="inline-flex items-center gap-1 rounded border border-amber-300 bg-amber-50 px-1.5 py-0.5 text-xs font-medium text-amber-900"
    title={grund ?? 'Export gesperrt'}
  >
    <Lock className="h-3.5 w-3.5" aria-hidden />
    Export gesperrt
  </span>
);
