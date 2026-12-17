/**
 * MitarbeiterTabelle
 * Desktop-Tabelle mit horizontalem Scroll-Fallback, mobile Kartenliste.
 * Zeigt Soll/Ist/Saldo, Zuschlagsstunden, ArbZG-Verstoesse und die Ampel.
 */

import React from 'react';
import { ResizableMaximizeCanvas } from '../common';
import { ComplianceBadge } from './ComplianceBadge';
import { formatSaldo, formatStunden } from '../../utils/analytics';
import { cn } from '../../utils';
import type { AnalyticsMitarbeiter } from '../../types/analytics';

interface MitarbeiterTabelleProps {
  kennzahlen: AnalyticsMitarbeiter[];
}

function saldoKlasse(wert: number): string {
  if (wert > 0) return 'text-success-600';
  if (wert < 0) return 'text-danger-600';
  return 'text-ink';
}

function verstoesse(k: AnalyticsMitarbeiter): number {
  return k.pausen_verstoesse + k.tages_verstoesse + k.ruhezeit_verstoesse;
}

const Kopf: React.FC = () => (
  <thead className="bg-surface-sunken text-xs uppercase tracking-wide text-ink-muted">
    <tr>
      <th scope="col" className="px-3 py-2 text-left">Mitarbeiter</th>
      <th scope="col" className="px-3 py-2 text-right">Soll</th>
      <th scope="col" className="px-3 py-2 text-right">Ist</th>
      <th scope="col" className="px-3 py-2 text-right">Saldo</th>
      <th scope="col" className="px-3 py-2 text-right">Kumuliert</th>
      <th scope="col" className="px-3 py-2 text-right">Nacht</th>
      <th scope="col" className="px-3 py-2 text-right">Sonn/Feiertag</th>
      <th scope="col" className="px-3 py-2 text-right">§3/§4/§5</th>
      <th scope="col" className="px-3 py-2 text-left">Ampel</th>
    </tr>
  </thead>
);

export const MitarbeiterTabelle: React.FC<MitarbeiterTabelleProps> = ({ kennzahlen }) => {
  if (kennzahlen.length === 0) {
    return (
      <p className="py-8 text-center text-sm text-ink-muted">
        Keine Mitarbeiter im Auswertungsbereich.
      </p>
    );
  }

  return (
    <ResizableMaximizeCanvas
      storageKey="analytics-mitarbeiter"
      title="Leistungsnachweis · Mitarbeitertabelle"
      subtitle={`${kennzahlen.length} Mitarbeiter`}
    >
      {/* Desktop */}
      <div className="hidden overflow-x-auto md:block">
        <table className="min-w-full divide-y divide-gray-200 text-sm">
          <caption className="sr-only">
            Kennzahlen je Mitarbeiter: Soll, Ist, Saldo, Zuschlagsstunden und
            ArbZG-Ampel
          </caption>
          <Kopf />
          <tbody className="divide-y divide-gray-100">
            {kennzahlen.map((k) => (
              <tr key={k.user_id} className="hover:bg-surface-sunken">
                <td className="whitespace-nowrap px-3 py-2.5">
                  <div className="font-medium text-ink">{k.name}</div>
                  <div className="text-xs text-ink-muted">
                    {k.personalnummer ? `PN ${k.personalnummer}` : 'ohne Personalnummer'}
                  </div>
                  {k.schutz_warnungen.length > 0 && (
                    <div
                      className="text-xs font-medium text-warning-600"
                      title={k.schutz_warnungen.join(' ')}
                    >
                      Schutz: JArbSchG/MuSchG
                    </div>
                  )}
                </td>
                <td className="whitespace-nowrap px-3 py-2.5 text-right tabular-nums">
                  {formatStunden(k.soll_stunden)}
                </td>
                <td className="whitespace-nowrap px-3 py-2.5 text-right tabular-nums">
                  {formatStunden(k.ist_stunden)}
                </td>
                <td
                  className={cn(
                    'whitespace-nowrap px-3 py-2.5 text-right font-medium tabular-nums',
                    saldoKlasse(k.saldo_stunden)
                  )}
                >
                  {formatSaldo(k.saldo_stunden)}
                </td>
                <td className="whitespace-nowrap px-3 py-2.5 text-right tabular-nums text-ink">
                  {formatSaldo(k.kumulativ_saldo_stunden)}
                </td>
                <td className="whitespace-nowrap px-3 py-2.5 text-right tabular-nums text-ink">
                  {formatStunden(k.nacht_stunden)}
                </td>
                <td className="whitespace-nowrap px-3 py-2.5 text-right tabular-nums text-ink">
                  {formatStunden(k.sonntag_stunden + k.feiertag_stunden)}
                </td>
                <td
                  className={cn(
                    'whitespace-nowrap px-3 py-2.5 text-right tabular-nums',
                    verstoesse(k) > 0 ? 'font-semibold text-danger-600' : 'text-ink-muted'
                  )}
                >
                  {k.tages_verstoesse}/{k.pausen_verstoesse}/{k.ruhezeit_verstoesse}
                </td>
                <td className="whitespace-nowrap px-3 py-2.5">
                  <ComplianceBadge
                    status={k.compliance_status}
                    title={k.warnungen.join(' ')}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile Karten (kein horizontales Scrollen) */}
      <ul className="space-y-3 md:hidden">
        {kennzahlen.map((k) => (
          <li key={k.user_id} className="rounded-lg border border-ink-border p-3">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate font-medium text-ink">{k.name}</p>
                <p className="text-xs text-ink-muted">
                  {k.personalnummer ? `PN ${k.personalnummer}` : 'ohne Personalnummer'}
                  {k.tage > 0 ? ` · ${k.tage} Tage` : ''}
                </p>
                {k.schutz_warnungen.length > 0 && (
                  <p className="text-xs font-medium text-warning-600">
                    Schutz: JArbSchG/MuSchG ({k.schutz_warnungen.length})
                  </p>
                )}
              </div>
              <ComplianceBadge status={k.compliance_status} className="shrink-0" />
            </div>

            <dl className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1.5 text-sm">
              <div className="flex justify-between gap-2">
                <dt className="text-ink-muted">Soll</dt>
                <dd className="tabular-nums">{formatStunden(k.soll_stunden)}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-ink-muted">Ist</dt>
                <dd className="tabular-nums">{formatStunden(k.ist_stunden)}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-ink-muted">Saldo</dt>
                <dd className={cn('font-medium tabular-nums', saldoKlasse(k.saldo_stunden))}>
                  {formatSaldo(k.saldo_stunden)}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-ink-muted">Kumuliert</dt>
                <dd className="tabular-nums">{formatSaldo(k.kumulativ_saldo_stunden)}</dd>
              </div>
            </dl>

            <p className="mt-2 text-xs text-ink-muted">
              Nacht {formatStunden(k.nacht_stunden)} · Sonntag{' '}
              {formatStunden(k.sonntag_stunden)} · Feiertag{' '}
              {formatStunden(k.feiertag_stunden)}
            </p>

            {verstoesse(k) > 0 && (
              <p className="mt-1 text-xs font-medium text-red-700">
                ArbZG: {k.tages_verstoesse} Tageszeit · {k.pausen_verstoesse} Pause ·{' '}
                {k.ruhezeit_verstoesse} Ruhezeit
              </p>
            )}

            {k.warnungen.length > 0 && (
              <details className="mt-2 text-xs text-ink-muted">
                <summary className="min-h-[44px] cursor-pointer py-2 font-medium text-ink">
                  Hinweise ({k.warnungen.length})
                </summary>
                <ul className="list-inside list-disc space-y-1">
                  {k.warnungen.map((warnung) => (
                    <li key={warnung}>{warnung}</li>
                  ))}
                </ul>
              </details>
            )}
          </li>
        ))}
      </ul>
    </ResizableMaximizeCanvas>
  );
};
