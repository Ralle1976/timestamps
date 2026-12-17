/**
 * LeistungsnachweisMitarbeiterListe — Perspektive "mitarbeiter" im Leistungsnachweis.
 * Zeigt je Mitarbeiter Produktivitaet, Auftragszuordnungen, Fahrtzeit, VMA & Ueberstunden.
 */
import React from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '../common';
import type { LeistungsnachweisMitarbeiterResponse } from '../../services/enterpriseAnalyticsService';
import { formatSaldo, formatStunden } from '../../utils/analytics';

interface Props {
  daten: LeistungsnachweisMitarbeiterResponse;
  modus: 'kompakt' | 'detail';
}

export const LeistungsnachweisMitarbeiterListe: React.FC<Props> = ({ daten, modus }) => {
  if (daten.mitarbeiter.length === 0) {
    return (
      <div className="rounded-lg border border-ink-border bg-surface p-4 text-sm text-ink-muted">
        Keine mitarbeiterbezogenen Leistungsdaten im gewählten Zeitraum.
      </div>
    );
  }

  return (
    <div className="space-y-4" data-testid="leistungsnachweis-mitarbeiter-liste">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Card variant="bordered">
          <CardContent className="py-3">
            <div className="text-[11px] text-ink-muted">Mitarbeiter</div>
            <div className="text-xl font-bold tabular-nums text-ink">{daten.summe.mitarbeiter}</div>
          </CardContent>
        </Card>
        <Card variant="bordered">
          <CardContent className="py-3">
            <div className="text-[11px] text-ink-muted">Produktiv-Quote</div>
            <div className="text-xl font-bold tabular-nums text-primary-ink">
              {daten.summe.produktivitaet_prozent.toFixed(1)} %
            </div>
          </CardContent>
        </Card>
        <Card variant="bordered">
          <CardContent className="py-3">
            <div className="text-[11px] text-ink-muted">Fahrt &amp; km</div>
            <div className="text-xl font-bold tabular-nums text-ink">
              {formatStunden(daten.summe.fahrtzeit_stunden)} · {daten.summe.kilometer.toFixed(0)} km
            </div>
          </CardContent>
        </Card>
        <Card variant="bordered">
          <CardContent className="py-3">
            <div className="text-[11px] text-ink-muted">VMA &amp; Übernachtung</div>
            <div className="text-xl font-bold tabular-nums text-ink">
              {(daten.summe.vma_eur + daten.summe.uebernachtung_eur).toFixed(2)} €
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="space-y-3">
        {daten.mitarbeiter.map((ma) => (
          <Card key={ma.user_id} variant="elevated">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="text-base">
                    {ma.name} {ma.personalnummer ? `(#${ma.personalnummer})` : ''}
                  </CardTitle>
                  <p className="text-xs text-ink-muted">
                    {ma.kolonne_name ?? 'Ohne Kolonne'} · {ma.auftraege_anzahl} Aufträge · {ma.buchungen_anzahl} Buchungen
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-3 text-xs tabular-nums">
                  <span>Ist: {formatStunden(ma.ist_stunden)}</span>
                  <span className="text-primary-ink">Produktiv: {ma.produktivitaet_prozent.toFixed(1)}%</span>
                  <span>Saldo: {formatSaldo(ma.saldo_stunden)}</span>
                  <span>VMA: {ma.vma_eur.toFixed(2)} €</span>
                  {daten.finanzen_sichtbar && ma.lohnkosten_eur !== null && (
                    <span className="font-semibold text-ink">{ma.lohnkosten_eur.toFixed(2)} €</span>
                  )}
                </div>
              </div>
            </CardHeader>
            {modus === 'detail' && ma.auftraege.length > 0 && (
              <CardContent className="overflow-x-auto pt-0">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-ink-border text-ink-muted">
                      <th className="py-1.5 pr-3 font-medium">Auftrag</th>
                      <th className="whitespace-nowrap py-1.5 pr-3 text-right font-medium">Ist</th>
                      <th className="whitespace-nowrap py-1.5 pr-3 text-right font-medium">Produktiv</th>
                      <th className="whitespace-nowrap py-1.5 pr-3 text-right font-medium">Fahrt</th>
                      <th className="whitespace-nowrap py-1.5 pr-3 text-right font-medium">km</th>
                      <th className="whitespace-nowrap py-1.5 text-right font-medium">VMA / ÜN</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-ink-border/60">
                    {ma.auftraege.map((a) => (
                      <tr key={a.auftrag_id}>
                        <td className="min-w-[160px] py-1.5 pr-3 font-medium text-ink">
                          {a.nummer} · {a.name} {a.kunde ? `(${a.kunde})` : ''}
                        </td>
                        <td className="whitespace-nowrap py-1.5 pr-3 text-right tabular-nums">{formatStunden(a.ist_stunden)}</td>
                        <td className="whitespace-nowrap py-1.5 pr-3 text-right tabular-nums">{formatStunden(a.produktiv_stunden)}</td>
                        <td className="whitespace-nowrap py-1.5 pr-3 text-right tabular-nums">{formatStunden(a.fahrtzeit_stunden)}</td>
                        <td className="whitespace-nowrap py-1.5 pr-3 text-right tabular-nums">{a.kilometer.toFixed(1)}</td>
                        <td className="whitespace-nowrap py-1.5 text-right tabular-nums">
                          {(a.vma_eur + a.uebernachtung_eur).toFixed(2)} €
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </CardContent>
            )}
          </Card>
        ))}
      </div>
    </div>
  );
};
