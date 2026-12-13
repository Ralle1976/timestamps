/**
 * ZuschlaegeTabelle
 * §3b-EStG-Zuschlagszeilen (minutengenauer Mitternachts-Split) je Tag und
 * Mitarbeiter — der Lohnart-Feed für DATEV (1040 §3b-Nacht, 1050 Samstag,
 * 1060 Vorfeiertag, 1070 Wechselschicht).
 */

import React from 'react';
import type { ZuschlagZeile } from '../../services/schichtplanService';

function h(wert: number): string {
  return wert === 0 ? '–' : wert.toFixed(2).replace('.', ',');
}

export const ZuschlaegeTabelle: React.FC<{ zeilen: ZuschlagZeile[] }> = ({ zeilen }) => {
  if (zeilen.length === 0) {
    return (
      <p className="text-sm text-ink-muted">
        Keine Zuschläge im Zeitraum — Plan oder Zuordnungen für den Zeitraum prüfen.
      </p>
    );
  }
  return (
    <div className="overflow-x-auto rounded-lg border border-ink-border">
      <table className="min-w-full text-sm">
        <thead className="bg-surface-sunken">
          <tr>
            <th className="px-3 py-2 text-left font-medium text-ink-muted">Tag</th>
            <th className="px-3 py-2 text-left font-medium text-ink-muted">Schicht</th>
            <th className="px-3 py-2 text-right font-medium text-ink-muted">Netto</th>
            <th className="px-3 py-2 text-right font-medium text-ink-muted">§3b Nacht (20–04)</th>
            <th className="px-3 py-2 text-right font-medium text-ink-muted">Sonntag</th>
            <th className="px-3 py-2 text-right font-medium text-ink-muted">Feiertag</th>
            <th className="px-3 py-2 text-right font-medium text-ink-muted">Samstag</th>
            <th className="px-3 py-2 text-right font-medium text-ink-muted">Vorfeiertag</th>
            <th className="px-3 py-2 text-right font-medium text-ink-muted">Wechselschicht</th>
            <th className="px-3 py-2 text-center font-medium text-ink-muted">Kaskade</th>
          </tr>
        </thead>
        <tbody>
          {zeilen.map((z, i) => (
            <tr key={`${z.tag}-${z.user_id}-${i}`} className="border-t border-ink-border/70">
              <td className="px-3 py-1.5 whitespace-nowrap text-ink">{z.tag}</td>
              <td className="px-3 py-1.5 font-medium text-ink">{z.code}</td>
              <td className="px-3 py-1.5 text-right text-ink">{h(z.netto_stunden)}</td>
              <td className="px-3 py-1.5 text-right text-indigo-700">{h(z.nacht_stunden)}</td>
              <td className="px-3 py-1.5 text-right text-ink">{h(z.sonntag_stunden)}</td>
              <td className="px-3 py-1.5 text-right text-ink">{h(z.feiertag_stunden)}</td>
              <td className="px-3 py-1.5 text-right text-ink">{h(z.samstag_stunden)}</td>
              <td className="px-3 py-1.5 text-right text-ink">{h(z.vorfeiertag_stunden)}</td>
              <td className="px-3 py-1.5 text-right text-ink">{h(z.wechselschicht_stunden)}</td>
              <td className="px-3 py-1.5 text-center">
                <span
                  className={
                    'inline-block rounded px-1.5 py-0.5 text-xs ' +
                    (z.kumuliert
                      ? 'bg-emerald-100 text-emerald-800'
                      : 'bg-surface-sunken text-ink-muted')
                  }
                  title={`Modus: ${z.kaskade_modus}`}
                >
                  {z.kumuliert ? 'kumuliert' : 'höchster'}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
