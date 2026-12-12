/**
 * LohnExportPanel
 * Exportlauf mit Dry-Run-Pruefbericht und Festschreibung. Der Dry-Run zeigt
 * vor dem Buchen, was neu ist, was korrigiert wird und was storniert wird —
 * genau die Information, die vor einer Doppelausgabe schuetzt.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Download, Play, RefreshCw, ShieldCheck } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorBanner } from '../common';
import { LohnVorschauBericht } from './LohnVorschauBericht';
import {
  fetchLaeufe,
  fetchLohnProfile,
  ladeLaufDatei,
  ladeStandardIni,
  ladeVorschau,
  starteLauf,
} from '../../services';
import { getErrorMessage } from '../../services/api';
import { toDateString } from '../../utils';
import type {
  ExportBatchKurz,
  ExportModus,
  ExportProfilInfo,
  LohnExportVorschau,
  ZeitraumTyp,
} from '../../types';

export const LohnExportPanel: React.FC = () => {
  const [profile, setProfile] = useState<ExportProfilInfo[]>([]);
  const [profilCode, setProfilCode] = useState('DATEV_LODAS');
  const [zeitraum, setZeitraum] = useState<ZeitraumTyp>('monat');
  const [stichtag, setStichtag] = useState(() => toDateString(new Date()));
  const [modus, setModus] = useState<ExportModus>('DELTA');
  const [mitAbwesenheiten, setMitAbwesenheiten] = useState(false);
  const [beraternummer, setBeraternummer] = useState('');
  const [mandantennummer, setMandantennummer] = useState('');
  const [vorschau, setVorschau] = useState<LohnExportVorschau | null>(null);
  const [laeufe, setLaeufe] = useState<ExportBatchKurz[]>([]);
  const [laeuft, setLaeuft] = useState<'vorschau' | 'lauf' | null>(null);
  const [error, setError] = useState<string | null>(null);

  const profil = profile.find((eintrag) => eintrag.code === profilCode);

  const ladeHistorie = useCallback(async () => {
    try {
      setLaeufe(await fetchLaeufe(20));
    } catch (fehler) {
      setError(getErrorMessage(fehler));
    }
  }, []);

  useEffect(() => {
    fetchLohnProfile()
      .then(setProfile)
      .catch((fehler) => setError(getErrorMessage(fehler)));
    void ladeHistorie();
  }, [ladeHistorie]);

  const anfrage = useCallback(
    () => ({
      profil: profilCode,
      zeitraum,
      stichtag,
      modus,
      mit_abwesenheiten: mitAbwesenheiten,
      beraternummer: beraternummer || undefined,
      mandantennummer: mandantennummer || undefined,
    }),
    [profilCode, zeitraum, stichtag, modus, mitAbwesenheiten, beraternummer, mandantennummer]
  );

  const handleVorschau = async (): Promise<void> => {
    setLaeuft('vorschau');
    setError(null);
    try {
      setVorschau(await ladeVorschau(anfrage()));
    } catch (fehler) {
      setError(getErrorMessage(fehler));
    } finally {
      setLaeuft(null);
    }
  };

  const handleLauf = async (): Promise<void> => {
    setLaeuft('lauf');
    setError(null);
    try {
      const ergebnis = await starteLauf(anfrage());
      if (ergebnis.leer) {
        toast('Keine Änderungen — kein Lauf angelegt.', { icon: 'ℹ️' });
      } else {
        toast.success(
          `Lauf #${ergebnis.batch_nummer} festgeschrieben (${ergebnis.anzahl.neu} neu, ${ergebnis.anzahl.korrekturen} Korrekturen).`
        );
      }
      setVorschau(null);
      await ladeHistorie();
    } catch (fehler) {
      setError(getErrorMessage(fehler));
    } finally {
      setLaeuft(null);
    }
  };

  const handleDownload = async (batchId: string): Promise<void> => {
    try {
      toast.success(`Download: ${await ladeLaufDatei(batchId)}`);
    } catch (fehler) {
      setError(getErrorMessage(fehler));
    }
  };

  const handleIni = async (batchId: string): Promise<void> => {
    try {
      toast.success(`Download: ${await ladeStandardIni(batchId)}`);
    } catch (fehler) {
      setError(getErrorMessage(fehler));
    }
  };

  return (
    <div className="space-y-4">
      <Card variant="elevated">
        <CardHeader>
          <CardTitle>Lohn-Export mit Festschreibung</CardTitle>
          <p className="mt-1 text-sm text-gray-600">
            Erst prüfen (Dry-Run), dann festschreiben. Bereits exportierte Werte werden nie
            erneut in voller Höhe gebucht — Korrekturen gehen als Differenz raus.
          </p>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <label className="block text-sm">
              <span className="mb-1 block font-medium text-gray-700">Profil</span>
              <select
                className="min-h-[44px] w-full rounded-md border border-gray-300 px-2"
                value={profilCode}
                onChange={(event) => setProfilCode(event.target.value)}
              >
                {profile.map((eintrag) => (
                  <option key={eintrag.code} value={eintrag.code}>
                    {eintrag.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              <span className="mb-1 block font-medium text-gray-700">Zeitraum</span>
              <select
                className="min-h-[44px] w-full rounded-md border border-gray-300 px-2"
                value={zeitraum}
                onChange={(event) => setZeitraum(event.target.value as ZeitraumTyp)}
              >
                <option value="monat">Monat</option>
                <option value="woche">Woche</option>
              </select>
            </label>
            <label className="block text-sm">
              <span className="mb-1 block font-medium text-gray-700">Stichtag</span>
              <input
                type="date"
                className="min-h-[44px] w-full rounded-md border border-gray-300 px-2"
                value={stichtag}
                onChange={(event) => setStichtag(event.target.value)}
              />
            </label>
            <label className="block text-sm">
              <span className="mb-1 block font-medium text-gray-700">Modus</span>
              <select
                className="min-h-[44px] w-full rounded-md border border-gray-300 px-2"
                value={modus}
                onChange={(event) => setModus(event.target.value as ExportModus)}
              >
                <option value="DELTA">Delta (neu + Korrekturen)</option>
                <option value="ERSTLAUF">Erstlauf (nur neue Positionen)</option>
              </select>
            </label>
            {profil?.braucht_kopfdaten && (
              <>
                <label className="block text-sm">
                  <span className="mb-1 block font-medium text-gray-700">Beraternummer</span>
                  <input
                    className="min-h-[44px] w-full rounded-md border border-gray-300 px-2"
                    value={beraternummer}
                    onChange={(event) => setBeraternummer(event.target.value)}
                    placeholder="z.B. 1234567"
                  />
                </label>
                <label className="block text-sm">
                  <span className="mb-1 block font-medium text-gray-700">Mandantennummer</span>
                  <input
                    className="min-h-[44px] w-full rounded-md border border-gray-300 px-2"
                    value={mandantennummer}
                    onChange={(event) => setMandantennummer(event.target.value)}
                    placeholder="z.B. 98765"
                  />
                </label>
              </>
            )}
            <label className="flex min-h-[44px] items-center gap-2 text-sm text-gray-700">
              <input
                type="checkbox"
                className="h-4 w-4"
                checked={mitAbwesenheiten}
                onChange={(event) => setMitAbwesenheiten(event.target.checked)}
              />
              Urlaub/Krank als eigene Lohnart
            </label>
          </div>

          {profil && (
            <p className="mt-3 text-xs text-gray-500">
              {profil.beschreibung} · {profil.format} · {profil.encoding}
            </p>
          )}

          <div className="mt-4 flex flex-wrap gap-2">
            <Button
              variant="secondary"
              onClick={() => void handleVorschau()}
              isLoading={laeuft === 'vorschau'}
              disabled={laeuft !== null}
            >
              <RefreshCw className="mr-1.5 h-4 w-4" />
              Vorschau (Dry-Run)
            </Button>
            <Button
              variant="success"
              onClick={() => void handleLauf()}
              isLoading={laeuft === 'lauf'}
              disabled={laeuft !== null || !vorschau || vorschau.leer}
            >
              <ShieldCheck className="mr-1.5 h-4 w-4" />
              Festschreiben
            </Button>
          </div>

          <ErrorBanner message={error} />
        </CardContent>
      </Card>

      {vorschau && <LohnVorschauBericht vorschau={vorschau} />}

      <Card variant="elevated">
        <CardHeader>
          <CardTitle>Exportläufe</CardTitle>
        </CardHeader>
        <CardContent>
          {laeufe.length === 0 ? (
            <p className="text-sm text-gray-600">Noch kein Lauf festgeschrieben.</p>
          ) : (
            <ul className="divide-y divide-gray-100">
              {laeufe.map((lauf) => (
                <li key={lauf.id} className="flex flex-wrap items-center gap-2 py-2 text-sm">
                  <span className="font-semibold tabular-nums">#{lauf.batch_nummer}</span>
                  <span className="text-gray-700">{lauf.profil_code}</span>
                  <span className="text-gray-500">
                    {lauf.zeitraum_von} – {lauf.zeitraum_bis}
                  </span>
                  <span className="rounded bg-gray-100 px-1.5 py-0.5 text-xs text-gray-700">
                    {lauf.lauf_typ}
                  </span>
                  <span className="tabular-nums text-gray-700">
                    {lauf.positionen_anzahl} Zeilen · {lauf.summe_wert}
                  </span>
                  <span className="ml-auto flex items-center gap-2">
                    <code className="hidden text-xs text-gray-400 sm:inline">
                      {lauf.pruefsumme_sha256?.slice(0, 12)}
                    </code>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => void handleDownload(lauf.id)}
                      aria-label={`Datei von Lauf ${lauf.batch_nummer} herunterladen`}
                    >
                      <Download className="mr-1 h-4 w-4" />
                      Datei
                    </Button>
                    {lauf.profil_code === 'DATEV_LUG' && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => void handleIni(lauf.id)}
                        aria-label={`Standard.ini von Lauf ${lauf.batch_nummer} herunterladen`}
                      >
                        Standard.ini
                      </Button>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          )}
          <p className="mt-3 flex items-center gap-1.5 text-xs text-gray-500">
            <Play className="h-3.5 w-3.5" />
            Jede Datei ist über ihre SHA256-Prüfsumme an den Lauf gebunden.
          </p>
        </CardContent>
      </Card>
    </div>
  );
};
