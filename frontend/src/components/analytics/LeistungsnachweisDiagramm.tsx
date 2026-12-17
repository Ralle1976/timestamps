/**
 * SVG-Diagramm des Leistungsnachweises: Soll-Budget gegen produktive und
 * unproduktive Ist-Stunden je Auftrag.
 */

import React from 'react';
import { Briefcase } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '../common';
import type { LeistungsnachweisOrderItem } from '../../services';

interface Props {
  auftraege: LeistungsnachweisOrderItem[];
}

export const LeistungsnachweisDiagramm: React.FC<Props> = ({ auftraege }) => {
  const maxH = Math.max(
    1,
    ...auftraege.map((o) => Math.max(o.ist_stunden, o.budget_stunden ?? 0))
  );

  return (
    <Card variant="elevated">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2 text-base">
            <Briefcase className="h-4 w-4 text-primary-ink" aria-hidden="true" />
            Budget-Vergleich &amp; Produktivität je Auftrag (SVG)
          </CardTitle>
          <div className="flex flex-wrap items-center gap-3 text-[11px] text-ink-muted">
            <span className="inline-flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-sm bg-slate-300" />
              Soll-Budget
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-sm bg-primary-600" />
              Produktiv
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-sm bg-amber-600" />
              Unproduktiv / Rüstzeit
            </span>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <svg
          role="img"
          aria-label="Soll-Budget und Ist-Stunden je Auftrag"
          viewBox={`0 0 720 ${Math.max(80, auftraege.length * 36 + 20)}`}
          className="h-auto w-full"
        >
          {auftraege.map((o, i) => {
            const y = 12 + i * 36;
            const barW = 410;
            const sollW = o.budget_stunden ? Math.min(barW, (o.budget_stunden / maxH) * barW) : 0;
            const prodW = (o.produktiv_stunden / maxH) * barW;
            const unprodW = (o.unproduktiv_stunden / maxH) * barW;
            return (
              <g key={o.auftrag_id}>
                <text x={0} y={y + 11} fontSize={11} fontWeight="600" fill="currentColor">
                  {(o.nummer ? `${o.nummer} ` : '') + o.name.slice(0, 26)}
                </text>
                {sollW > 0 && (
                  <rect x={220} y={y + 2} width={sollW} height={18} rx={3} fill="#CBD5E1" opacity={0.6} />
                )}
                <rect
                  x={220}
                  y={y + 5}
                  width={prodW}
                  height={12}
                  rx={2}
                  fill={o.soll_ist_status === 'ueberschritten' ? '#B91C1C' : '#2563EB'}
                />
                {unprodW > 0 && (
                  <rect x={220 + prodW} y={y + 5} width={unprodW} height={12} rx={2} fill="#D97706" />
                )}
                <text x={638} y={y + 15} fontSize={10.5} fill="currentColor" className="tabular-nums">
                  {o.ist_stunden.toFixed(1)}h {o.budget_stunden ? `/ ${o.budget_stunden.toFixed(0)}h` : ''}
                </text>
              </g>
            );
          })}
        </svg>
      </CardContent>
    </Card>
  );
};
