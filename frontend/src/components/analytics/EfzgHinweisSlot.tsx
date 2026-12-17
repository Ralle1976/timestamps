/**
 * EfzgHinweisSlot — Vorbereitungs-Slot für EFZG §3 (> 42 Tage Entgeltfortzahlung).
 * Zeigt aktive >42-Tage-Krankheitsfälle aus dem Backend bzw. `krank_ohne_lfz_tage`
 * oder rendert einen ruhigen Vorbereitungs-Hinweis für den Lohnlauf.
 */
import React from 'react';
import { AlertTriangle, HeartPulse } from 'lucide-react';
import type { EfzgHinweisItem } from '../../services';
import { cn } from '../../utils';

export interface EfzgHinweisSlotProps {
  hinweise?: EfzgHinweisItem[];
  krankOhneLfzTage?: number;
  betroffeneNamen?: string[];
  zeitraumLabel?: string;
  className?: string;
}

export const EfzgHinweisSlot: React.FC<EfzgHinweisSlotProps> = ({
  hinweise = [],
  krankOhneLfzTage = 0,
  betroffeneNamen = [],
  zeitraumLabel,
  className,
}) => {
  const aktiveFaelle = hinweise.filter((h) => h.ueber_42_tage || h.krank_kalendertage > 42);
  const hatWarnung = aktiveFaelle.length > 0 || krankOhneLfzTage > 0;

  return (
    <section
      aria-label="EFZG Entgeltfortzahlung über 42 Tage"
      data-testid="efzg-42d-slot"
      className={cn(
        'rounded-lg border px-3.5 py-3 text-xs text-ink',
        hatWarnung
          ? 'zr-schichtkante-fehler border-danger-600/35 bg-danger-50'
          : 'zr-schichtkante-arbeit border-ink-border bg-surface-sunken/70',
        className,
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex items-center gap-1.5 font-semibold text-ink">
            {hatWarnung ? (
              <AlertTriangle className="h-4 w-4 shrink-0 text-danger-600" aria-hidden="true" />
            ) : (
              <HeartPulse className="h-4 w-4 shrink-0 text-primary-ink" aria-hidden="true" />
            )}
            <span>EFZG-Hinweis-Slot (&gt; 42 Tage Entgeltfortzahlung)</span>
            {zeitraumLabel && (
              <span className="font-normal text-ink-muted">· {zeitraumLabel}</span>
            )}
          </div>

          {hatWarnung ? (
            <p className="text-ink">
              {aktiveFaelle.length > 0
                ? `${aktiveFaelle.length} Mitarbeiter überschreiten 42 Krankheitstage (${aktiveFaelle.map((f) => `${f.name}: ${f.krank_kalendertage} T`).join(', ')}). Krankengeld-Übergang (K0) und DEÜV-Unterbrechung prüfen.`
                : `${krankOhneLfzTage.toFixed(1)} Tag(e) Krankheit ohne Lohnfortzahlung (> 42 Tage EFZG §3)${betroffeneNamen.length > 0 ? ` bei ${betroffeneNamen.join(', ')}` : ''}. Krankengeld-Übergang prüfen.`}
            </p>
          ) : (
            <p className="text-ink-muted">
              Keine Überschreitung der 42-Tage-Entgeltfortzahlungsgrenze (EFZG §3) im Zeitraum erkannt.
              Vorbereiteter Prüf-Slot für automatische Frist- und Krankengeld-Warnungen.
            </p>
          )}
        </div>
        <span
          className={cn(
            'shrink-0 rounded border px-2 py-0.5 text-[11px] font-semibold',
            hatWarnung
              ? 'border-danger-600/30 bg-surface text-danger-600'
              : 'border-ink-border bg-surface text-ink-muted',
          )}
        >
          {hatWarnung ? 'Prüfung nötig' : 'EFZG-Slot aktiv'}
        </span>
      </div>
    </section>
  );
};
