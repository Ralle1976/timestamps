/**
 * OrdersImportPanel
 * CSV/Excel-Import-Assistent mit Dry-Run-Vorschau: erst prüfen (anlegen /
 * aktualisieren / Fehler je Zeile), dann festschreiben.
 */

import React, { useRef, useState } from 'react';
import { Download, FileSpreadsheet, Upload } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorBanner } from '../common';
import {
  importiereAuftraege,
  ladeImportVorlage,
  ladeImportVorschau,
} from '../../services';
import { getErrorMessage } from '../../services/api';
import type { ImportVorschau } from '../../types';

const AKTION_STIL: Record<string, string> = {
  anlegen: 'bg-success-50 text-success-600',
  aktualisieren: 'bg-primary-100 text-primary-ink',
  fehler: 'bg-danger-50 text-danger-600',
};

export const OrdersImportPanel: React.FC = () => {
  const dateiRef = useRef<HTMLInputElement>(null);
  const [datei, setDatei] = useState<File | null>(null);
  const [vorschau, setVorschau] = useState<ImportVorschau | null>(null);
  const [arbeitet, setArbeitet] = useState<'vorschau' | 'import' | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleDatei = (event: React.ChangeEvent<HTMLInputElement>): void => {
    const gewaehlt = event.target.files?.[0] ?? null;
    setDatei(gewaehlt);
    setVorschau(null);
    setError(null);
  };

  const handleVorschau = async (): Promise<void> => {
    if (!datei) return;
    setArbeitet('vorschau');
    setError(null);
    try {
      setVorschau(await ladeImportVorschau(datei));
    } catch (fehler) {
      setError(getErrorMessage(fehler));
    } finally {
      setArbeitet(null);
    }
  };

  const handleImport = async (): Promise<void> => {
    if (!datei) return;
    setArbeitet('import');
    setError(null);
    try {
      const ergebnis = await importiereAuftraege(datei);
      toast.success(
        `Import: ${ergebnis.angelegt} angelegt, ${ergebnis.aktualisiert} aktualisiert, ${ergebnis.fehler} fehlerhaft.`
      );
      setVorschau(null);
      setDatei(null);
      if (dateiRef.current) dateiRef.current.value = '';
    } catch (fehler) {
      setError(getErrorMessage(fehler));
    } finally {
      setArbeitet(null);
    }
  };

  const handleVorlage = async (): Promise<void> => {
    try {
      toast.success(`Vorlage: ${await ladeImportVorlage()}`);
    } catch (fehler) {
      setError(getErrorMessage(fehler));
    }
  };

  return (
    <div className="space-y-4">
      <Card variant="elevated">
        <CardHeader>
          <CardTitle>Aufträge importieren (CSV / Excel)</CardTitle>
          <p className="mt-1 text-sm text-ink-muted">
            Pflichtspalten: Name und Auftragsnummer. Vor dem Schreiben zeigt die Vorschau
            je Zeile, ob angelegt, aktualisiert oder abgelehnt wird.
          </p>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-[1fr_auto]">
            <label className="block text-sm">
              <span className="mb-1 block font-medium text-ink">Datei</span>
              <input
                ref={dateiRef}
                type="file"
                accept=".csv,.xlsx,.xlsm,text/csv"
                onChange={handleDatei}
                className="block w-full cursor-pointer rounded-md border border-ink-border p-2 text-sm file:mr-3 file:min-h-[36px] file:rounded file:border-0 file:bg-primary-50 file:px-3 file:text-primary-ink"
              />
            </label>
            <div className="flex items-end">
              <Button variant="ghost" onClick={() => void handleVorlage()}>
                <Download className="mr-1.5 h-4 w-4" />
                Vorlage
              </Button>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap gap-2">
            <Button
              variant="secondary"
              onClick={() => void handleVorschau()}
              isLoading={arbeitet === 'vorschau'}
              disabled={!datei || arbeitet !== null}
            >
              <FileSpreadsheet className="mr-1.5 h-4 w-4" />
              Vorschau (Dry-Run)
            </Button>
            <Button
              variant="success"
              onClick={() => void handleImport()}
              isLoading={arbeitet === 'import'}
              disabled={!vorschau || arbeitet !== null || vorschau.anzahl.anlegen + vorschau.anzahl.aktualisieren === 0}
            >
              <Upload className="mr-1.5 h-4 w-4" />
              Importieren
            </Button>
          </div>

          <ErrorBanner message={error} />
        </CardContent>
      </Card>

      {vorschau && (
        <Card variant="elevated">
          <CardHeader>
            <CardTitle>Vorschau · {vorschau.dateiname}</CardTitle>
          </CardHeader>
          <CardContent>
            <dl className="mb-3 grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
              <div>
                <dt className="text-ink-muted">Zeilen</dt>
                <dd className="font-semibold tabular-nums">{vorschau.anzahl.zeilen}</dd>
              </div>
              <div>
                <dt className="text-ink-muted">Anlegen</dt>
                <dd className="font-semibold tabular-nums">{vorschau.anzahl.anlegen}</dd>
              </div>
              <div>
                <dt className="text-ink-muted">Aktualisieren</dt>
                <dd className="font-semibold tabular-nums">{vorschau.anzahl.aktualisieren}</dd>
              </div>
              <div>
                <dt className="text-ink-muted">Fehler</dt>
                <dd className="font-semibold tabular-nums">{vorschau.anzahl.fehler}</dd>
              </div>
            </dl>

            <div className="max-h-80 overflow-auto rounded border border-ink-border">
              <table className="min-w-full text-sm">
                <thead className="sticky top-0 bg-surface-sunken text-left text-xs uppercase text-ink-muted">
                  <tr>
                    <th className="px-2 py-1.5">Zeile</th>
                    <th className="px-2 py-1.5">Name</th>
                    <th className="px-2 py-1.5">Nummer</th>
                    <th className="px-2 py-1.5">Kunde</th>
                    <th className="px-2 py-1.5">Zeitraum</th>
                    <th className="px-2 py-1.5">Aktion</th>
                    <th className="px-2 py-1.5">Befund</th>
                  </tr>
                </thead>
                <tbody>
                  {vorschau.zeilen.map((zeile) => (
                    <tr key={zeile.zeilennummer} className="border-t border-ink-border/70">
                      <td className="px-2 py-1.5 tabular-nums text-ink-muted">
                        {zeile.zeilennummer}
                      </td>
                      <td className="px-2 py-1.5">{zeile.name || '—'}</td>
                      <td className="px-2 py-1.5 tabular-nums">{zeile.nummer || '—'}</td>
                      <td className="px-2 py-1.5">{zeile.kunde || '—'}</td>
                      <td className="px-2 py-1.5 text-ink-muted">
                        {zeile.start_datum ?? '—'} – {zeile.ende_datum ?? '—'}
                      </td>
                      <td className="px-2 py-1.5">
                        <span
                          className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${
                            AKTION_STIL[zeile.aktion] ?? 'bg-surface-sunken text-ink'
                          }`}
                        >
                          {zeile.aktion}
                        </span>
                      </td>
                      <td className="px-2 py-1.5 text-xs text-ink">
                        {zeile.fehler.length > 0
                          ? zeile.fehler.join(' · ')
                          : zeile.hinweis ?? ''}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
};
