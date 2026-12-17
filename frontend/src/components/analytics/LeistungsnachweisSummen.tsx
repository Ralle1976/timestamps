/**
 * Summenkarten des Leistungsnachweises: Auftraege, Budget, Ist-Stunden,
 * Produktivitaet, VMA + Uebernachtung und - falls sichtbar - Lohnkosten.
 */

import React from 'react';
import { Card, CardContent } from '../common';
import type { LeistungsnachweisResponse } from '../../services';
import { formatStunden } from '../../utils/analytics';

interface Props {
  summe: LeistungsnachweisResponse['summe'];
  finanzenSichtbar: boolean;
}

export const LeistungsnachweisSummen: React.FC<Props> = ({ summe, finanzenSichtbar }) => (
  <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
    <Card variant="bordered">
      <CardContent className="py-3">
        <div className="text-[11px] text-ink-muted">Aufträge</div>
        <div className="text-xl font-bold tabular-nums text-ink">{summe.auftraege}</div>
      </CardContent>
    </Card>
    <Card variant="bordered">
      <CardContent className="py-3">
        <div className="text-[11px] text-ink-muted">Budget (Vor-Kalk.)</div>
        <div className="text-xl font-bold tabular-nums text-ink">
          {formatStunden(summe.budget_stunden)}
        </div>
      </CardContent>
    </Card>
    <Card variant="bordered">
      <CardContent className="py-3">
        <div className="text-[11px] text-ink-muted">Ist gesamt</div>
        <div className="text-xl font-bold tabular-nums text-primary-700">
          {formatStunden(summe.ist_stunden)}
        </div>
      </CardContent>
    </Card>
    <Card variant="bordered">
      <CardContent className="py-3">
        <div className="text-[11px] text-ink-muted">Produktiv-Quote</div>
        <div className="text-xl font-bold tabular-nums text-success-600">
          {summe.produktivitaet_prozent} %
        </div>
      </CardContent>
    </Card>
    <Card variant="bordered">
      <CardContent className="py-3">
        <div className="text-[11px] text-ink-muted">VMA &amp; Übernachtung</div>
        <div className="text-base font-bold tabular-nums text-ink">
          {(summe.vma_eur + summe.uebernachtung_eur).toFixed(2)} €
        </div>
      </CardContent>
    </Card>
    {finanzenSichtbar && summe.lohnkosten_eur !== null && (
      <Card variant="bordered">
        <CardContent className="py-3">
          <div className="text-[11px] text-ink-muted">Lohnkosten (Nachkalk.)</div>
          <div className="text-base font-bold tabular-nums text-ink">
            {summe.lohnkosten_eur.toFixed(2)} €
          </div>
        </CardContent>
      </Card>
    )}
  </div>
);
