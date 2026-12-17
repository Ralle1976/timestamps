/**
 * Karte eines Auftrags im Leistungsnachweis: Ist-Stunden gegen Budget,
 * Bautagesberichte, VMA und Uebernachtungen; im Detailmodus Tätigkeiten und
 * beteiligte Mitarbeiter.
 */

import React from 'react';
import { AlertTriangle, CheckCircle2 } from 'lucide-react';
import { Card, CardContent } from '../common';
import type { LeistungsnachweisOrderItem } from '../../services';

interface Props {
  auftrag: LeistungsnachweisOrderItem;
  modus: 'kompakt' | 'detail';
}

export const LeistungsnachweisAuftragCard: React.FC<Props> = ({ auftrag: o, modus }) => (
  <Card variant="bordered">
    <CardContent className="space-y-3 py-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-base font-semibold text-ink">
              {o.name} {o.nummer ? `(${o.nummer})` : ''}
            </span>
            <span
              className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-xs font-medium ${
                o.soll_ist_status === 'ueberschritten'
                  ? 'bg-red-100 text-red-800'
                  : o.soll_ist_status === 'achtung'
                    ? 'bg-amber-100 text-amber-800'
                    : 'bg-green-100 text-green-800'
              }`}
            >
              {o.soll_ist_status === 'im_plan' ? (
                <CheckCircle2 className="h-3 w-3" />
              ) : (
                <AlertTriangle className="h-3 w-3" />
              )}
              {o.auslastung_prozent !== null ? `${o.auslastung_prozent} % Budget` : 'Ohne Budget'}
            </span>
          </div>
          <p className="text-xs text-ink-muted">
            {o.kunde ?? 'Intern'} {o.kolonne_name ? `· ${o.kolonne_name}` : ''} ·{' '}
            {o.buchungen_anzahl} Buchungen · {o.regieberichte_signiert}/{o.regieberichte_gesamt}{' '}
            Bautagesberichte signiert
            {o.uebernachtungen > 0
              ? ` · ${o.uebernachtungen} Übernachtung(en) (${o.uebernachtung_eur.toFixed(2)} €) + VMA ${o.vma_eur.toFixed(2)} €`
              : ''}
          </p>
        </div>
        <div className="text-right tabular-nums">
          <div className="text-sm font-bold text-ink">{o.ist_stunden.toFixed(2)} Std Ist</div>
          <div className="text-xs text-ink-muted">
            {o.produktiv_stunden.toFixed(1)}h prod. · {o.unproduktiv_stunden.toFixed(1)}h unprod.
          </div>
        </div>
      </div>

      {modus === 'detail' && (o.leistungen?.length || o.mitarbeiter?.length) ? (
        <div className="grid grid-cols-1 gap-3 border-t border-ink-border pt-3 text-xs md:grid-cols-2">
          {o.leistungen && o.leistungen.length > 0 && (
            <div>
              <div className="mb-1 font-semibold text-ink">Tätigkeiten / LV-Positionen</div>
              <ul className="space-y-1">
                {o.leistungen.map((l) => (
                  <li key={l.bezeichnung} className="flex justify-between gap-2 text-ink-muted">
                    <span className="truncate">{l.bezeichnung}</span>
                    <span className="shrink-0 font-medium tabular-nums text-ink">
                      {l.ist_stunden.toFixed(1)}h ({l.buchungen}×)
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {o.mitarbeiter && o.mitarbeiter.length > 0 && (
            <div>
              <div className="mb-1 font-semibold text-ink">Beteiligte Mitarbeiter</div>
              <ul className="space-y-1">
                {o.mitarbeiter.map((m) => (
                  <li key={m.name} className="flex justify-between gap-2 text-ink-muted">
                    <span>{m.name}</span>
                    <span className="font-medium tabular-nums text-ink">
                      {m.ist_stunden.toFixed(1)}h ({m.buchungen}×)
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      ) : null}
    </CardContent>
  </Card>
);
