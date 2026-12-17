/**
 * DsgvoKonformitaetPanel — Mandantenweite DSGVO-Konformitaetsauswertung.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Download, FileText, Lock, ShieldAlert, ShieldCheck, Trash2 } from 'lucide-react';
import toast from 'react-hot-toast';
import { Card, CardContent, CardHeader, CardTitle, ErrorBanner, Spinner } from '../common';
import { KpiKarte } from './KpiKarte';
import {
  fetchDsgvoKonformitaet,
  saveEnterpriseExport,
  type DsgvoKonformitaetResponse,
} from '../../services/enterpriseAnalyticsService';
import { getErrorMessage } from '../../services';

interface Props {
  canExport?: boolean;
}

const AMPEL_STYLE: Record<'gruen' | 'gelb' | 'rot', string> = {
  gruen: 'bg-success-50 text-success-600 border-success-500/30',
  gelb: 'bg-warning-50 text-warning-600 border-warning-500/30',
  rot: 'bg-danger-50 text-danger-600 border-danger-500/30',
};

const AMPEL_LABEL: Record<'gruen' | 'gelb' | 'rot', string> = {
  gruen: 'Konform',
  gelb: 'Prüfen',
  rot: 'Handlungsbedarf',
};

export const DsgvoKonformitaetPanel: React.FC<Props> = ({ canExport = true }) => {
  const [daten, setDaten] = useState<DsgvoKonformitaetResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);

  const laden = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchDsgvoKonformitaet();
      setDaten(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void laden();
  }, [laden]);

  const handleExport = async (fmt: 'csv' | 'pdf') => {
    setExporting(fmt);
    try {
      const name = await saveEnterpriseExport('/analytics/dsgvo-konformitaet', fmt, {});
      toast.success(`DSGVO-Bericht gespeichert: ${name}`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setExporting(null);
    }
  };

  if (loading && !daten) {
    return (
      <Card variant="elevated">
        <CardContent>
          <Spinner size="md" />
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-4" data-testid="dsgvo-konformitaet-panel">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-ink-border bg-surface px-4 py-3">
        <div>
          <h2 className="text-base font-semibold text-ink">DSGVO-Konformitätsauswertung</h2>
          <p className="text-xs text-ink-muted">
            Stichtag {daten?.stichtag ?? 'aktuell'} · Art. 7 GPS/Foto, Art. 17 Löschfristen (30d), Art. 33/34 Datenpannen (72h) &amp; Zweitmonitor-PIN
          </p>
        </div>
        {canExport && (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={exporting !== null}
              onClick={() => void handleExport('csv')}
              className="inline-flex min-h-[42px] items-center gap-1 rounded border border-ink-strong bg-surface px-3 text-xs font-semibold text-ink hover:bg-surface-sunken"
            >
              <FileText className="h-3.5 w-3.5 text-success-600" aria-hidden="true" />
              CSV
            </button>
            <button
              type="button"
              disabled={exporting !== null}
              onClick={() => void handleExport('pdf')}
              className="inline-flex min-h-[42px] items-center gap-1 rounded border border-ink-strong bg-surface px-3 text-xs font-semibold text-ink hover:bg-surface-sunken"
            >
              <Download className="h-3.5 w-3.5 text-danger-600" aria-hidden="true" />
              Audit-PDF
            </button>
          </div>
        )}
      </div>

      <ErrorBanner message={error} />

      {daten && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiKarte
              title="DSGVO-Gesamtscore"
              value={`${daten.score_prozent.toFixed(0)}%`}
              hint={`Ampel: ${AMPEL_LABEL[daten.ampel]} · Offene Risiken: ${daten.summe.offene_risiken}`}
              tone={daten.ampel === 'gruen' ? 'green' : daten.ampel === 'gelb' ? 'amber' : 'red'}
              icon={ShieldCheck}
            />
            <KpiKarte
              title="Art. 17 Löschanträge"
              value={String(daten.loeschantraege_art17.offen)}
              hint={`Überfällig (>30d): ${daten.loeschantraege_art17.ueberfaellig_30_tage} · Abgeschl.: ${daten.loeschantraege_art17.abgeschlossen}`}
              tone={daten.loeschantraege_art17.ueberfaellig_30_tage > 0 ? 'red' : 'blue'}
              icon={Trash2}
            />
            <KpiKarte
              title="Art. 33/34 Datenpannen"
              value={String(daten.vorfaelle_art33_34.offen)}
              hint={`72h-Frist überschritten: ${daten.vorfaelle_art33_34.frist_72h_ueberschritten}`}
              tone={daten.vorfaelle_art33_34.frist_72h_ueberschritten > 0 ? 'red' : 'green'}
              icon={ShieldAlert}
            />
            <KpiKarte
              title="Zweitmonitor & Aufbewahrung"
              value={daten.zweitmonitor_pin_hygiene.pin_gesetzt ? 'PIN aktiv' : 'PIN offen'}
              hint={`Geräte aktiv: ${daten.zweitmonitor_pin_hygiene.geraete_aktiv} · Ausgetr. >3J: ${daten.aufbewahrungsfristen.ausgetreten_ueber_3_jahre_aktiv_oder_unpseudonymisiert}`}
              tone={
                !daten.zweitmonitor_pin_hygiene.pin_gesetzt ||
                daten.aufbewahrungsfristen.ausgetreten_ueber_3_jahre_aktiv_oder_unpseudonymisiert > 0
                  ? 'amber'
                  : 'green'
              }
              icon={Lock}
            />
          </div>

          <Card variant="elevated">
            <CardHeader>
              <CardTitle>Prüfpunkte nach DSGVO-Artikeln</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {daten.kategorien.map((kat) => (
                <div
                  key={kat.kategorie}
                  className="flex flex-col justify-between gap-2 rounded-md border border-ink-border p-3 sm:flex-row sm:items-center"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-ink">{kat.kategorie}</span>
                      <span className="text-xs text-ink-muted">({kat.artikel})</span>
                      <span
                        className={`inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-semibold ${AMPEL_STYLE[kat.status]}`}
                      >
                        {AMPEL_LABEL[kat.status]}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-ink-muted">{kat.hinweis}</p>
                  </div>
                  <div className="flex shrink-0 items-center gap-3 text-xs tabular-nums text-ink">
                    <span>Ist: {kat.kennzahl}</span>
                    <span className="text-ink-muted">Ziel: {kat.zielwert}</span>
                    {kat.problem_anzahl > 0 && (
                      <span className="font-semibold text-danger-600">Probleme: {kat.problem_anzahl}</span>
                    )}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
};
