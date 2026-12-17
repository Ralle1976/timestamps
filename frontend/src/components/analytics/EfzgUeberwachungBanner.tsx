/**
 * EfzgUeberwachungBanner — Automatische Erkennung > 42 Kalendertage Krankheit (§ 3 EFZG).
 * Matcht den Schema-Vertrag von portfolio_fehlzeiten.efzg_ueberwachung.
 */
import React from 'react';
import { AlertTriangle } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '../common';
import type { EfzgUeberwachungBlock } from '../../services/enterpriseAnalyticsService';

interface Props {
  ueberwachung?: EfzgUeberwachungBlock | null;
}

export const EfzgUeberwachungBanner: React.FC<Props> = ({ ueberwachung }) => {
  if (!ueberwachung) return null;
  const relevant = ueberwachung.mitarbeiter.filter((m) => m.status !== 'ok');
  if (relevant.length === 0) return null;

  return (
    <Card variant="bordered" className="border-warning-500/40 bg-warning-50/40" data-testid="efzg-ueberwachung-banner">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-warning-600" aria-hidden="true" />
            <CardTitle>EFZG-Überwachung (&gt; {ueberwachung.schwelle_kalendertage} Kalendertage / 6 Wochen)</CardTitle>
          </div>
          <span className="text-xs tabular-nums text-ink-muted">
            Überschritten: {ueberwachung.summe.ueberschritten} · Kritisch: {ueberwachung.summe.kritisch} · K→K0 nötig: {ueberwachung.summe.umstellung_noetig}
          </span>
        </div>
      </CardHeader>
      <CardContent className="space-y-2">
        {relevant.map((m) => (
          <div
            key={m.user_id}
            className="flex flex-col justify-between gap-1 rounded border border-ink-border bg-surface px-3 py-2 text-xs sm:flex-row sm:items-center"
          >
            <div>
              <span className="font-semibold text-ink">
                {m.name} {m.personalnummer ? `(#${m.personalnummer})` : ''}
              </span>{' '}
              <span className="text-ink-muted">
                {m.aktuelle_strecke_von && m.aktuelle_strecke_bis
                  ? `(${m.aktuelle_strecke_von} – ${m.aktuelle_strecke_bis})`
                  : ''}
                {m.episoden_12m > 1 ? ` · ${m.episoden_12m} Episoden in 12M` : ''}
              </span>
              <p className="mt-0.5 text-ink-muted">{m.hinweis}</p>
            </div>
            <div className="flex shrink-0 items-center gap-2 tabular-nums">
              <span
                className={
                  m.lfz_ueberschritten
                    ? 'rounded bg-danger-50 px-2 py-0.5 font-semibold text-danger-600'
                    : 'rounded bg-warning-50 px-2 py-0.5 font-semibold text-warning-600'
                }
              >
                {m.massgebliche_tage} / {ueberwachung.schwelle_kalendertage} Tage
              </span>
              {m.uebergang_k_zu_k0_datum && (
                <span className="text-ink-muted">
                  K→K0: {m.uebergang_k_zu_k0_datum}
                  {m.offene_umstellung_k_zu_k0 ? ' (Umstellung offen!)' : ''}
                </span>
              )}
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  );
};
