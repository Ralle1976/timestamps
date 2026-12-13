/**
 * LohnVorschauBericht
 * Dry-Run-Pruefbericht: Zaehler, Formatbefunde, Hinweise und die zu
 * exportierenden Positionen (neu/korrektur/storno).
 */

import React from 'react';
import { FileWarning } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '../common';
import type { LohnExportVorschau } from '../../types';

const BADGE: Record<string, string> = {
  NEU: 'bg-green-100 text-green-800',
  KORREKTUR: 'bg-amber-100 text-amber-900',
  STORNO: 'bg-red-100 text-red-800',
};

function Badge({ typ }: { typ: string }): React.ReactElement {
  return (
    <span
      className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${
        BADGE[typ] ?? 'bg-surface-sunken text-ink'
      }`}
    >
      {typ}
    </span>
  );
}

export const LohnVorschauBericht: React.FC<{ vorschau: LohnExportVorschau }> = ({
  vorschau,
}) => (
  <Card variant="elevated">
    <CardHeader>
      <CardTitle>
        Prüfbericht {vorschau.zeitraum.label} · {vorschau.lauf_typ}
      </CardTitle>
    </CardHeader>
    <CardContent>
      <dl className="grid grid-cols-2 gap-2 text-sm sm:grid-cols-5">
        <div>
          <dt className="text-ink-muted">Neu</dt>
          <dd className="font-semibold tabular-nums">{vorschau.anzahl.neu}</dd>
        </div>
        <div>
          <dt className="text-ink-muted">Korrekturen</dt>
          <dd className="font-semibold tabular-nums">{vorschau.anzahl.korrekturen}</dd>
        </div>
        <div>
          <dt className="text-ink-muted">Stornos</dt>
          <dd className="font-semibold tabular-nums">{vorschau.anzahl.stornos}</dd>
        </div>
        <div>
          <dt className="text-ink-muted">Unverändert</dt>
          <dd className="font-semibold tabular-nums">{vorschau.anzahl.unveraendert}</dd>
        </div>
        <div>
          <dt className="text-ink-muted">Summe</dt>
          <dd className="font-semibold tabular-nums">{vorschau.summe_wert}</dd>
        </div>
      </dl>

      {vorschau.format_fehler.length > 0 && (
        <div className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-900">
          <p className="flex items-center gap-1.5 font-medium">
            <FileWarning className="h-4 w-4" /> Formatprüfung fehlgeschlagen
          </p>
          <ul className="mt-1 list-inside list-disc">
            {vorschau.format_fehler.map((fehler) => (
              <li key={fehler}>{fehler}</li>
            ))}
          </ul>
        </div>
      )}

      {vorschau.hinweise.length > 0 && (
        <ul className="mt-3 list-inside list-disc text-sm text-ink">
          {vorschau.hinweise.map((hinweis) => (
            <li key={hinweis}>{hinweis}</li>
          ))}
        </ul>
      )}

      {vorschau.positionen.length > 0 ? (
        <div className="mt-3 max-h-72 overflow-auto rounded border border-ink-border">
          <table className="min-w-full text-sm">
            <thead className="sticky top-0 bg-surface-sunken text-left text-xs uppercase text-ink-muted">
              <tr>
                <th className="px-2 py-1.5">Personalnr.</th>
                <th className="px-2 py-1.5">Lohnart</th>
                <th className="px-2 py-1.5">Bezeichnung</th>
                <th className="px-2 py-1.5 text-right">Wert</th>
                <th className="px-2 py-1.5">Kostenstelle</th>
                <th className="px-2 py-1.5">Art</th>
              </tr>
            </thead>
            <tbody>
              {vorschau.positionen.map((position, index) => (
                <tr
                  key={`${position.personalnummer}-${position.lohnart}-${index}`}
                  className="border-t border-ink-border/70"
                >
                  <td className="px-2 py-1.5 tabular-nums">{position.personalnummer}</td>
                  <td className="px-2 py-1.5 tabular-nums">{position.lohnart}</td>
                  <td className="px-2 py-1.5">{position.bezeichnung}</td>
                  <td className="px-2 py-1.5 text-right tabular-nums">{position.wert}</td>
                  <td className="px-2 py-1.5">{position.kostenstelle ?? '—'}</td>
                  <td className="px-2 py-1.5">
                    <Badge typ={position.korrektur_typ} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="mt-3 text-sm text-ink-muted">Keine Positionen zu exportieren.</p>
      )}
    </CardContent>
  </Card>
);
