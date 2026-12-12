/**
 * PausenAutomatikPage (MS 13) - /pausen-automatik
 * Dokumentiert die gesetzliche Pause (ArbZG §4) nachtraeglich als
 * gekennzeichnete manuelle Eintraege. Die Vorschau schreibt nichts; erst
 * "Ausfuehren" legt die Pausen an. Die Automatik ersetzt nicht, dass der
 * Arbeitgeber die Pause tatsaechlich gewaehrt.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, ArrowLeft, CheckCircle2, Coffee, PlayCircle } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Button, Card, CardContent, CardHeader, Spinner } from '../components/common';
import {
  fetchPausenAutomatik,
  getErrorMessage,
  previewPausenAutomatik,
  runPausenAutomatik,
  savePausenAutomatik,
} from '../services';
import { formatDate } from '../utils';
import type {
  PausenAutomatikEinstellungen,
  PausenAutomatikErgebnis,
  PausenAutomatikPruefenRequest,
} from '../types';

export const PausenAutomatikPage: React.FC = () => {
  const [einstellungen, setEinstellungen] = useState<PausenAutomatikEinstellungen | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const [meldung, setMeldung] = useState<string | null>(null);
  const [ergebnis, setErgebnis] = useState<PausenAutomatikErgebnis | null>(null);
  const [von, setVon] = useState('');
  const [bis, setBis] = useState('');

  const laden = useCallback(async () => {
    setIsLoading(true);
    setFehler(null);
    try {
      setEinstellungen(await fetchPausenAutomatik());
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void laden();
  }, [laden]);

  const speichern = async () => {
    if (!einstellungen) return;
    setBusy(true);
    setFehler(null);
    setMeldung(null);
    try {
      setEinstellungen(await savePausenAutomatik(einstellungen));
      setMeldung('Einstellungen gespeichert.');
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const laufen = async (trockenlauf: boolean) => {
    const anfrage: PausenAutomatikPruefenRequest = {
      von: von || undefined,
      bis: bis || undefined,
    };
    setBusy(true);
    setFehler(null);
    setMeldung(null);
    setErgebnis(null);
    try {
      const antwort = trockenlauf
        ? await previewPausenAutomatik(anfrage)
        : await runPausenAutomatik(anfrage);
      setErgebnis(antwort);
      setMeldung(
        trockenlauf
          ? `Vorschau: ${antwort.ergaenzt.length} Pausen würden ergänzt.`
          : `${antwort.ergaenzt.length} Pausen ergänzt.`,
      );
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <MainLayout>
      <div className="mx-auto max-w-4xl space-y-6">
        <div>
          <Link
            to="/einstellungen"
            className="inline-flex min-h-[36px] items-center gap-1.5 rounded-md border border-gray-200 bg-white px-3 py-1.5 text-sm font-medium text-gray-700 transition-colors hover:bg-gray-50"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Zurück zu Einstellungen
          </Link>
        </div>
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-gray-900">Pausenautomatik</h1>
          <p className="mt-1 text-gray-600">
            Ergänzt fehlende Pausen geschlossener Schichten als manuelle, gekennzeichnete
            Einträge – erst nach Ihrer Freigabe, nie rückwirkend ohne Spur.
          </p>
        </div>

        {fehler && (
          <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <p>{fehler}</p>
            </div>
          </div>
        )}
        {meldung && (
          <div className="flex items-center gap-2 rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">
            <CheckCircle2 className="h-4 w-4" />
            {meldung}
          </div>
        )}

        {isLoading ? (
          <Spinner size="lg" className="py-12" />
        ) : (
          einstellungen && (
            <>
              <Card variant="bordered">
                <CardHeader>
                  <div className="flex items-center gap-2">
                    <Coffee className="h-4 w-4 text-gray-500" />
                    <h2 className="text-lg font-semibold text-gray-900">Einstellungen</h2>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <label className="flex items-center gap-3 text-sm">
                    <input
                      type="checkbox"
                      checked={einstellungen.aktiv}
                      onChange={(event) =>
                        setEinstellungen({ ...einstellungen, aktiv: event.target.checked })
                      }
                      className="h-5 w-5 rounded border-gray-300"
                    />
                    <span className="font-medium text-gray-900">
                      Pausenautomatik aktiv
                    </span>
                  </label>

                  <div className="grid gap-3 sm:grid-cols-3">
                    <label className="block text-sm">
                      <span className="font-medium text-gray-700">Pausendauer (Minuten)</span>
                      <input
                        type="number"
                        min={5}
                        max={120}
                        value={einstellungen.dauer_minuten}
                        onChange={(event) =>
                          setEinstellungen({
                            ...einstellungen,
                            dauer_minuten: Number(event.target.value),
                          })
                        }
                        className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2"
                      />
                    </label>
                    <label className="block text-sm">
                      <span className="font-medium text-gray-700">Platzierung</span>
                      <select
                        value={einstellungen.platzierung}
                        onChange={(event) =>
                          setEinstellungen({
                            ...einstellungen,
                            platzierung: event.target.value as 'mitte' | 'fest',
                          })
                        }
                        className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2"
                      >
                        <option value="mitte">Mitte der längsten Arbeitsphase</option>
                        <option value="fest">Feste Uhrzeit</option>
                      </select>
                    </label>
                    <label className="block text-sm">
                      <span className="font-medium text-gray-700">Feste Uhrzeit</span>
                      <input
                        type="time"
                        lang="de"
                        value={einstellungen.feste_uhrzeit}
                        disabled={einstellungen.platzierung !== 'fest'}
                        onChange={(event) =>
                          setEinstellungen({ ...einstellungen, feste_uhrzeit: event.target.value })
                        }
                        className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 disabled:bg-gray-100"
                      />
                    </label>
                  </div>

                  <p className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                    Die Automatik dokumentiert die Soll-Pause. Sie ersetzt nicht, dass die Pause
                    tatsächlich gewährt und genommen wird.
                  </p>

                  <div className="flex justify-end">
                    <Button onClick={() => void speichern()} isLoading={busy}>
                      Speichern
                    </Button>
                  </div>
                </CardContent>
              </Card>

              <Card variant="bordered">
                <CardHeader>
                  <div className="flex items-center gap-2">
                    <PlayCircle className="h-4 w-4 text-gray-500" />
                    <h2 className="text-lg font-semibold text-gray-900">Lauf</h2>
                  </div>
                  <p className="mt-1 text-sm text-gray-600">
                    Ohne Zeitraum prüft der Lauf gestern und heute.
                  </p>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid gap-3 sm:grid-cols-2">
                    <label className="block text-sm">
                      <span className="font-medium text-gray-700">Von (optional)</span>
                      <input
                        type="date"
                        lang="de"
                        value={von}
                        onChange={(event) => setVon(event.target.value)}
                        className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2"
                      />
                    </label>
                    <label className="block text-sm">
                      <span className="font-medium text-gray-700">Bis (optional)</span>
                      <input
                        type="date"
                        lang="de"
                        value={bis}
                        onChange={(event) => setBis(event.target.value)}
                        className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2"
                      />
                    </label>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button variant="secondary" onClick={() => void laufen(true)} isLoading={busy}>
                      Vorschau
                    </Button>
                    <Button onClick={() => void laufen(false)} isLoading={busy}>
                      Ausführen
                    </Button>
                  </div>

                  {ergebnis && (
                    <div className="space-y-3 border-t border-gray-200 pt-3 text-sm">
                      <p className="text-gray-700">
                        {ergebnis.gepruefte_tage} Tage geprüft · {ergebnis.ergaenzt.length} Pausen
                        ergänzt · {ergebnis.uebersprungen.length} übersprungen
                      </p>
                      {ergebnis.ergaenzt.length > 0 && (
                        <ul className="divide-y divide-gray-100">
                          {ergebnis.ergaenzt.map((eintrag, index) => (
                            <li
                              key={`${eintrag.user_id}-${eintrag.tag}-${index}`}
                              className="flex flex-wrap justify-between gap-2 py-1"
                            >
                              <span className="font-medium text-gray-900">{eintrag.user_name}</span>
                              <span className="text-gray-600">
                                {formatDate(eintrag.tag)} · {eintrag.dauer_minuten} Min.
                                {eintrag.nach_sechs_stunden && ' · nach 6 Stunden'}
                              </span>
                            </li>
                          ))}
                        </ul>
                      )}
                      {ergebnis.uebersprungen.length > 0 && (
                        <ul className="space-y-1">
                          {ergebnis.uebersprungen.map((eintrag, index) => (
                            <li key={`${eintrag.user_id}-${eintrag.tag}-${index}`} className="text-amber-800">
                              {eintrag.user_name} · {formatDate(eintrag.tag)}: {eintrag.grund}
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>
            </>
          )
        )}
      </div>
    </MainLayout>
  );
};
