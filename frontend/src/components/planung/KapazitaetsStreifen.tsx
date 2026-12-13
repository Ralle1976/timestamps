/**
 * Grobplanung: Kapazitätsstreifen (MS 9)
 * Netto-Kapazität je Tag (brutto minus Urlaub/Krank/Feiertag) gegen die
 * geplanten Stunden, mit Auslastungs-Ampel und Summenzeile.
 */

import React from 'react';
import { format } from 'date-fns';
import { de } from 'date-fns/locale';
import { Info } from 'lucide-react';
import type { Kapazitaet, KapazitaetTag } from '../../types';
import { cn } from '../../utils';
import { AmpelBadge } from './Badges';

const stunden = (wert: string): string => wert.replace('.', ',');

const TagesKarte: React.FC<{ tag: KapazitaetTag }> = ({ tag }) => {
  const datum = new Date(`${tag.datum}T12:00:00`);
  return (
    <div
      className={cn(
        'rounded-md border px-2.5 py-2',
        tag.ist_arbeitstag ? 'border-ink-border bg-surface' : 'border-ink-border bg-surface-canvas'
      )}
    >
      <div className="flex items-baseline justify-between gap-1">
        <span className="text-xs font-semibold text-ink">
          {format(datum, 'EEE', { locale: de })}
        </span>
        <span className="text-[11px] text-ink-muted tabular-nums">{format(datum, 'dd.MM.')}</span>
      </div>
      {tag.ist_feiertag ? (
        <p className="mt-1 truncate text-[11px] text-ink-muted" title={tag.feiertag ?? 'Feiertag'}>
          {tag.feiertag ?? 'Feiertag'}
        </p>
      ) : (
        <>
          <p className="mt-1 text-sm font-semibold text-ink tabular-nums">
            {stunden(tag.geplant_stunden)}
            <span className="text-xs font-normal text-ink-muted"> h geplant</span>
          </p>
          <p className="text-[11px] text-ink-muted tabular-nums">
            {stunden(tag.netto_stunden)} h netto
            {tag.abwesenheit_stunden !== '0.00' && ` · ${stunden(tag.abwesenheit_stunden)} h abwesend`}
          </p>
          <div className="mt-1.5 flex items-center justify-between gap-1">
            <span className="text-[11px] font-medium text-ink tabular-nums">
              {tag.auslastung_prozent === null ? '–' : `${stunden(tag.auslastung_prozent)} %`}
            </span>
            <AmpelBadge ampel={tag.ampel} />
          </div>
        </>
      )}
    </div>
  );
};

export const KapazitaetsStreifen: React.FC<{ kapazitaet: Kapazitaet | null; laden: boolean }> = ({
  kapazitaet,
  laden,
}) => {
  if (laden && !kapazitaet) {
    return (
      <div className="flex h-[104px] items-center justify-center rounded-lg border border-ink-border bg-surface-sunken text-xs text-ink-muted">
        Kapazität wird berechnet…
      </div>
    );
  }
  if (!kapazitaet) return null;

  const { summe } = kapazitaet;
  return (
    <section className="rounded-lg border border-ink-border bg-surface p-3" aria-label="Grobplanung Kapazität">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-ink">Grobplanung — Netto-Kapazität</h2>
        <div className="flex flex-wrap items-center gap-2 text-xs text-ink-muted tabular-nums">
          <span>
            {stunden(summe.geplant_stunden)} h geplant / {stunden(summe.netto_stunden)} h netto
          </span>
          <span className="text-ink-muted">·</span>
          <span>
            {summe.auslastung_prozent === null ? '–' : `${stunden(summe.auslastung_prozent)} %`}
          </span>
          <AmpelBadge ampel={summe.ampel} />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4 lg:grid-cols-7">
        {kapazitaet.tage.map((tag) => (
          <TagesKarte key={tag.datum} tag={tag} />
        ))}
      </div>

      {kapazitaet.hinweise.length > 0 && (
        <div className="mt-2 flex items-start gap-1.5 text-[11px] text-ink-muted">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-muted" aria-hidden="true" />
          <ul className="space-y-0.5">
            {kapazitaet.hinweise.map((hinweis) => (
              <li key={hinweis}>{hinweis}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
};
