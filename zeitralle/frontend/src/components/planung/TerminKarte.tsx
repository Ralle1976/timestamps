/**
 * Planung: Terminkarte auf der Tafel (MS 9)
 * Zeigt Zeit, Titel, Auftrag, Ressourcen und den Konfliktgrad als Rand.
 */

import React from 'react';
import { GripHorizontal } from 'lucide-react';
import type { KonfliktGrad, Termin } from '../../types';
import { cn } from '../../utils';
import { formatTime } from '../../utils';
import { StatusBadge } from './Badges';

export interface TerminKarteProps {
  termin: Termin;
  top: number;
  height: number;
  grad: KonfliktGrad | null;
  onPointerDown: (event: React.PointerEvent<HTMLDivElement>) => void;
  onResizePointerDown: (event: React.PointerEvent<HTMLDivElement>) => void;
  onClick: () => void;
}

export const TerminKarte: React.FC<TerminKarteProps> = ({
  termin,
  top,
  height,
  grad,
  onPointerDown,
  onResizePointerDown,
  onClick,
}) => (
  <div
    role="button"
    tabIndex={0}
    aria-label={`${termin.titel}, ${formatTime(termin.start)} bis ${formatTime(termin.ende)} Uhr`}
    onPointerDown={onPointerDown}
    onClick={onClick}
    onKeyDown={(event) => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        onClick();
      }
    }}
    style={{ top, height }}
    className={cn(
      'absolute inset-x-1 cursor-grab touch-none overflow-hidden rounded-md border bg-white px-1.5 py-1 text-left shadow-sm transition-colors duration-150 hover:bg-blue-50 focus:outline-none focus:ring-2 focus:ring-blue-400',
      grad === 'blockiert' && 'border-red-400 bg-red-50',
      grad === 'warnung' && 'border-amber-400 bg-amber-50',
      grad === null && 'border-gray-200'
    )}
  >
    <p className="truncate text-[11px] font-semibold text-gray-900 leading-tight">{termin.titel}</p>
    <p className="truncate text-[10px] tabular-nums text-gray-600">
      {formatTime(termin.start)}–{formatTime(termin.ende)}
      {termin.ressourcen.length > 0 && ` · ${termin.ressourcen.map((r) => r.name).join(', ')}`}
    </p>
    {height > 44 && termin.auftrag_name && (
      <p className="truncate text-[10px] text-gray-500">{termin.auftrag_name}</p>
    )}
    {height > 64 && <StatusBadge status={termin.status} className="mt-1" />}
    <div
      role="separator"
      aria-label="Dauer ändern"
      onPointerDown={onResizePointerDown}
      className="absolute inset-x-0 bottom-0 flex h-3 cursor-ns-resize items-center justify-center text-gray-300 hover:text-blue-600"
    >
      <GripHorizontal className="h-3 w-3" aria-hidden="true" />
    </div>
  </div>
);
