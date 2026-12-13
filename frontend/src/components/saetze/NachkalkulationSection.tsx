/**
 * NachkalkulationSection (MS 4)
 * Soll-Ist-Vergleich pro Auftrag/Kolonne: S historisch zum Buchungsdatum
 * aufgeloest (POST /nachkalkulation/berechnen), Tabelle mit Summen und
 * Warnungen, Export als CSV oder PDF (Controlling).
 */

import React, { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle } from '../common';
import {
  apiClient,
  berechnenNachkalkulation,
  exportNachkalkulation,
  getErrorMessage,
} from '../../services';
import type { Auftrag, KolonneListResponse, NachkalkulationResponse } from '../../types';
import { eu, inputCls, labelCls } from './saetzeShared';

function monatsStartIso(): string {
  const heute = new Date();
  return new Date(Date.UTC(heute.getFullYear(), heute.getMonth(), 1)).toISOString().slice(0, 10);
}

function download(blob: Blob, dateiname: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = dateiname;
  link.click();
  URL.revokeObjectURL(url);
}

export const NachkalkulationSection: React.FC = () => {
  const [auftraege, setAuftraege] = useState<Auftrag[]>([]);
  const [kolonnen, setKolonnen] = useState<{ id: string; name: string }[]>([]);
  const [von, setVon] = useState(monatsStartIso());
  const [bis, setBis] = useState(new Date().toISOString().slice(0, 10));
  const [auftragId, setAuftragId] = useState('');
  const [kolonneId, setKolonneId] = useState('');
  const [ergebnis, setErgebnis] = useState<NachkalkulationResponse | null>(null);
  const [laedt, setLaedt] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const [exportiert, setExportiert] = useState(false);

  useEffect(() => {
    const laden = async () => {
      try {
        const [a, k] = await Promise.all([
          apiClient.get<Auftrag[]>('/auftraege').then((res) => res.data),
          apiClient.get<KolonneListResponse>('/kolonnen').then((res) => res.data),
        ]);
        setAuftraege(a);
        setKolonnen(k);
      } catch (err) {
        toast.error(getErrorMessage(err));
      }
    };
    void laden();
  }, []);

  const anfrage = () => ({
    zeitraum_von: von,
    zeitraum_bis: bis,
    ...(auftragId ? { auftrag_id: auftragId } : {}),
    ...(kolonneId ? { kolonne_id: kolonneId } : {}),
  });

  const berechnen = async () => {
    setLaedt(true);
    setFehler(null);
    try {
      const daten = await berechnenNachkalkulation(anfrage());
      setErgebnis(daten);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setLaedt(false);
    }
  };

  const exportieren = async (format: 'csv' | 'pdf') => {
    setExportiert(true);
    try {
      const blob = await exportNachkalkulation(anfrage(), format);
      download(blob, `nachkalkulation_${von}_${bis}.${format}`);
      toast.success(`Export (${format.toUpperCase()}) heruntergeladen`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setExportiert(false);
    }
  };

  return (
    <div className="space-y-6">
      <Card variant="bordered">
        <CardHeader>
          <CardTitle>Zeitraum & Filter</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className={labelCls} htmlFor="nk-von">Zeitraum von</label>
              <input id="nk-von" type="date" className={inputCls} value={von} onChange={(e) => setVon(e.target.value)} />
            </div>
            <div>
              <label className={labelCls} htmlFor="nk-bis">Zeitraum bis</label>
              <input id="nk-bis" type="date" className={inputCls} value={bis} onChange={(e) => setBis(e.target.value)} />
            </div>
            <div>
              <label className={labelCls} htmlFor="nk-auftrag">Auftrag (optional)</label>
              <select id="nk-auftrag" className={inputCls} value={auftragId} onChange={(e) => setAuftragId(e.target.value)}>
                <option value="">Alle Aufträge</option>
                {auftraege.map((a) => (
                  <option key={a.id} value={a.id}>{a.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className={labelCls} htmlFor="nk-kolonne">Kolonne (optional)</label>
              <select id="nk-kolonne" className={inputCls} value={kolonneId} onChange={(e) => setKolonneId(e.target.value)}>
                <option value="">Alle Kolonnen</option>
                {kolonnen.map((k) => (
                  <option key={k.id} value={k.id}>{k.name}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button onClick={() => void berechnen()} disabled={laedt}>
              {laedt ? 'Berechne…' : 'Berechnen'}
            </Button>
            {ergebnis && (
              <>
                <Button variant="secondary" onClick={() => void exportieren('csv')} disabled={exportiert}>
                  CSV-Export
                </Button>
                <Button variant="secondary" onClick={() => void exportieren('pdf')} disabled={exportiert}>
                  PDF-Export
                </Button>
              </>
            )}
          </div>
          {fehler && (
            <div role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {fehler}
            </div>
          )}
        </CardContent>
      </Card>

      {ergebnis && (
        <>
          {ergebnis.warnungen.length > 0 && (
            <div role="status" className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
              <p className="font-medium">Hinweise ({ergebnis.warnungen.length})</p>
              <ul className="mt-1 list-inside list-disc">
                {ergebnis.warnungen.slice(0, 12).map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
              {ergebnis.warnungen.length > 12 && <p className="mt-1">… und {ergebnis.warnungen.length - 12} weitere</p>}
            </div>
          )}
          {ergebnis.gruppen.map((gruppe, gi) => (
            <Card key={gi} variant="bordered">
              <CardHeader>
                <CardTitle>
                  {gruppe.auftrag_name ?? 'Ohne Auftrag'}
                  {gruppe.kolonne_name ? ` · ${gruppe.kolonne_name}` : ''}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="text-left text-ink-muted">
                        <th className="py-1 pr-2">Tag</th>
                        <th className="py-1 pr-2">Mitarbeiter</th>
                        <th className="py-1 pr-2">Std</th>
                        <th className="py-1 pr-2">Satz-Basis</th>
                        <th className="py-1 pr-2">Lohnsatz</th>
                        <th className="py-1 pr-2">Kostensatz</th>
                        <th className="py-1 pr-2">Zuschläge</th>
                        <th className="py-1 pr-2">Lohn</th>
                        <th className="py-1 pr-2">Kosten</th>
                        <th className="py-1 pr-2">Verrechnung</th>
                        <th className="py-1">DB</th>
                      </tr>
                    </thead>
                    <tbody>
                      {gruppe.zeilen.map((z, zi) => (
                        <tr key={zi} className="border-t border-ink-border/70">
                          <td className="py-1 pr-2">{z.tag ?? '–'}</td>
                          <td className="py-1 pr-2">{z.mitarbeiter_name}</td>
                          <td className="py-1 pr-2">{String(z.stunden).replace('.', ',')}</td>
                          <td className="py-1 pr-2">{z.satz_basis}</td>
                          <td className="py-1 pr-2">{eu(z.lohnsatz_eur)}</td>
                          <td className="py-1 pr-2">{eu(z.kostensatz_eur)}</td>
                          <td className="py-1 pr-2">{eu(z.zuschlaege.reduce((s, zus) => s + Number(zus.betrag_eur), 0).toFixed(2))}</td>
                          <td className="py-1 pr-2">{eu(z.lohn_eur)}</td>
                          <td className="py-1 pr-2">{eu(z.kosten_eur)}</td>
                          <td className="py-1 pr-2">{eu(z.verrechnung_eur)}</td>
                          <td className={`py-1 ${Number(z.deckungsbeitrag_eur) < 0 ? 'text-red-600' : ''}`}>{eu(z.deckungsbeitrag_eur)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {gruppe.summe && (
                  <p className="mt-2 text-xs text-ink">
                    Summe: {String(gruppe.summe.stunden).replace('.', ',')} Std · Zuschläge {eu(gruppe.summe.zuschlag_eur)} · Lohn{' '}
                    {eu(gruppe.summe.lohn_eur)} · Kosten {eu(gruppe.summe.kosten_eur)} · Verrechnung {eu(gruppe.summe.verrechnung_eur)} ·{' '}
                    <span className={Number(gruppe.summe.deckungsbeitrag_eur) < 0 ? 'text-red-600' : 'font-medium'}>
                      DB {eu(gruppe.summe.deckungsbeitrag_eur)}
                    </span>
                  </p>
                )}
              </CardContent>
              <div className="sr-only">{String(gi)}</div>
            </Card>
          ))}

          <Card variant="bordered">
            <CardHeader>
              <CardTitle>Summen gesamt</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 gap-2 text-sm sm:grid-cols-6">
                <div><span className="text-ink-muted">Std:</span> {String(ergebnis.summen.stunden).replace('.', ',')}</div>
                <div><span className="text-ink-muted">Zuschläge:</span> {eu(ergebnis.summen.zuschlag_eur)}</div>
                <div><span className="text-ink-muted">Lohn:</span> {eu(ergebnis.summen.lohn_eur)}</div>
                <div><span className="text-ink-muted">Kosten:</span> {eu(ergebnis.summen.kosten_eur)}</div>
                <div><span className="text-ink-muted">Verrechnung:</span> {eu(ergebnis.summen.verrechnung_eur)}</div>
                <div><span className="text-ink-muted">DB:</span> {eu(ergebnis.summen.deckungsbeitrag_eur)}</div>
              </div>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
};
