/**
 * 2D-Zwilling der vier Info-Panels (S-VR-Planer): Auswertung, Audit, Integrationen und
 * Hilfe aus derselben Quelle wie die In-World-Tafel (infoSeite) — Karten und Tabelle.
 */
import React from 'react';
import { cn } from '../../utils/cn';
import { infoSeite, type InfoPanelId, type InfoTon } from './vrInfoTextur';
import { useVrRaum } from './vrRaumKontext';

const TON: Record<InfoTon, string> = {
  normal: 'text-ink',
  akzent: 'text-primary-ink',
  ok: 'text-success-600',
  warnung: 'text-warning-600',
  gefahr: 'text-danger-600',
};

export const VrInfoSeite: React.FC<{ panel: InfoPanelId }> = ({ panel }) => {
  const { stand } = useVrRaum();
  const seite = infoSeite(panel, stand);

  return (
    <div className="space-y-3" data-testid={`vr-info-${panel}`}>
      <div>
        <h3 className="text-sm font-bold text-ink">{seite.titel}</h3>
        <p className="text-xs text-ink-muted">{seite.untertitel}</p>
      </div>
      {stand.kpiFehler && panel !== 'integrationen' && panel !== 'hilfe' && (
        <p role="alert" className="rounded-lg border border-danger-600 bg-danger-50 px-3 py-2 text-xs text-ink">
          Kennzahlen nicht verfügbar: {stand.kpiFehler}
        </p>
      )}
      <div className="grid grid-cols-2 gap-2 lg:grid-cols-3">
        {seite.karten.map((karte) => (
          <div key={karte.label} className="rounded-lg border border-ink-border bg-surface p-3">
            <div className="text-[11px] text-ink-muted">{karte.label}</div>
            <div className={cn('mt-1 text-xl font-bold tabular-nums', TON[karte.ton ?? 'normal'])}>{karte.wert}</div>
            {karte.zusatz && <div className="mt-0.5 text-[11px] text-ink-muted">{karte.zusatz}</div>}
          </div>
        ))}
      </div>
      {seite.spalten.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-ink-border bg-surface">
          <table className="w-full min-w-[560px] border-collapse text-xs">
            <caption className="px-3 py-2 text-left text-ink-muted">{seite.titel}</caption>
            <thead>
              <tr>
                {seite.spalten.map((spalte) => (
                  <th scope="col" key={spalte.titel} style={{ width: `${spalte.anteil * 100}%` }} className="border-b border-ink-border px-3 py-2 text-left font-semibold text-ink">
                    {spalte.titel}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {seite.zeilen.map((zeile, i) => (
                <tr key={i} className="border-b border-ink-border last:border-b-0">
                  {zeile.zellen.map((zelle, j) => (
                    <td key={j} className={cn('px-3 py-2 align-top text-ink', j === 0 && 'font-semibold', zeile.ton && TON[zeile.ton])}>
                      {zelle}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="text-[11px] text-ink-muted">{seite.fuss}</p>
    </div>
  );
};
