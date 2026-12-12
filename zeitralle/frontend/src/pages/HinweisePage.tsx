/**
 * HinweisePage (MS 13) - /hinweise
 * Das proaktive Mahnwesen: vergessene Ausstempelungen, alte Anträge,
 * ablaufende Nachweise, Auftragsbudgets und Kontosalden. Die Hinweise werden
 * bei jedem Abruf neu berechnet; "Erledigt" blendet einen fuer sieben Tage aus.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, BellRing, CheckCircle2, Mail, SlidersHorizontal } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Button, Card, CardContent, CardHeader, Spinner } from '../components/common';
import { HinweisRegelnForm } from '../components/hinweis/HinweisRegelnForm';
import { useAuthStore } from '../store';
import {
  fetchHinweise,
  fetchHinweisRegeln,
  getErrorMessage,
  mailHinweisUebersicht,
  quittiereHinweis,
  saveHinweisRegeln,
} from '../services';
import { cn, formatDate } from '../utils';
import type { Hinweis, HinweisRegeln, HinweisUebersicht } from '../types';

const REGEL_LABEL: Record<string, string> = {
  vergessene_ausstempelung: 'Ausstempelung',
  offener_antrag: 'Antrag',
  zertifikat: 'Zertifikat',
  auftragsbudget: 'Auftragsbudget',
  ampelkonto: 'Arbeitszeitkonto',
};

export const HinweisePage: React.FC = () => {
  const user = useAuthStore((state) => state.user);
  const istAdmin = user?.rolle === 'admin';
  const [daten, setDaten] = useState<HinweisUebersicht | null>(null);
  const [regeln, setRegeln] = useState<HinweisRegeln | null>(null);
  const [regelnOffen, setRegelnOffen] = useState(false);
  const [filter, setFilter] = useState<'alle' | 'kritisch'>('alle');
  const [isLoading, setIsLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  const [meldung, setMeldung] = useState<string | null>(null);

  const laden = useCallback(async () => {
    setIsLoading(true);
    setFehler(null);
    try {
      setDaten(await fetchHinweise());
      if (istAdmin) setRegeln(await fetchHinweisRegeln());
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [istAdmin]);

  useEffect(() => {
    void laden();
  }, [laden]);

  const quittieren = async (hinweis: Hinweis) => {
    setBusy(hinweis.schluessel);
    setFehler(null);
    setMeldung(null);
    try {
      await quittiereHinweis({ schluessel: hinweis.schluessel });
      setMeldung('Hinweis für sieben Tage ausgeblendet.');
      await laden();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const mailSenden = async () => {
    setBusy('mail');
    setFehler(null);
    setMeldung(null);
    try {
      const antwort = await mailHinweisUebersicht();
      setMeldung(`Übersicht an ${antwort.gesendet_an} gesendet (${antwort.hinweise} Hinweise).`);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const regelnSpeichern = async (neu: HinweisRegeln) => {
    setBusy('regeln');
    setFehler(null);
    setMeldung(null);
    try {
      setRegeln(await saveHinweisRegeln(neu));
      setMeldung('Regeln gespeichert.');
      await laden();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const sichtbar = (daten?.hinweise ?? []).filter(
    (hinweis) => filter === 'alle' || hinweis.schwere === 'kritisch',
  );

  return (
    <MainLayout>
      <div className="mx-auto max-w-4xl space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-3xl font-bold tracking-tight text-gray-900">Hinweise</h1>
            <p className="mt-1 text-gray-600">
              Was Aufmerksamkeit braucht – berechnet bei jedem Aufruf, ohne Job und ohne
              veralteten Stand.
            </p>
          </div>
          {istAdmin && (
            <div className="flex gap-2">
              <Button variant="secondary" size="sm" onClick={() => void mailSenden()} isLoading={busy === 'mail'}>
                <Mail className="mr-2 h-4 w-4" />
                Per Mail
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setRegelnOffen((offen) => !offen)}
              >
                <SlidersHorizontal className="mr-2 h-4 w-4" />
                Regeln
              </Button>
            </div>
          )}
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
          daten && (
            <>
              <div className="flex flex-wrap items-center gap-3 text-sm">
                <span className="rounded bg-red-100 px-2 py-1 font-medium text-red-800">
                  {daten.zaehler.kritisch} kritisch
                </span>
                <span className="rounded bg-amber-100 px-2 py-1 font-medium text-amber-800">
                  {daten.zaehler.warnung} Warnungen
                </span>
                <div className="ml-auto flex gap-1">
                  {(['alle', 'kritisch'] as const).map((wert) => (
                    <button
                      key={wert}
                      type="button"
                      onClick={() => setFilter(wert)}
                      className={cn(
                        'rounded px-2 py-1 transition-colors',
                        filter === wert ? 'bg-gray-900 text-white' : 'text-gray-600 hover:bg-gray-100',
                      )}
                    >
                      {wert === 'alle' ? 'Alle' : 'Nur kritische'}
                    </button>
                  ))}
                </div>
              </div>

              {regelnOffen && regeln && istAdmin && (
                <Card variant="bordered">
                  <CardHeader>
                    <h2 className="text-lg font-semibold text-gray-900">Schwellen</h2>
                  </CardHeader>
                  <CardContent>
                    <HinweisRegelnForm regeln={regeln} busy={busy === 'regeln'} onSpeichern={(neu) => void regelnSpeichern(neu)} />
                  </CardContent>
                </Card>
              )}

              {sichtbar.length === 0 ? (
                <Card variant="bordered">
                  <CardContent>
                    <div className="flex flex-col items-center gap-2 py-10 text-center text-gray-500">
                      <BellRing className="h-8 w-8 text-gray-300" />
                      <p className="text-sm">Keine offenen Hinweise.</p>
                    </div>
                  </CardContent>
                </Card>
              ) : (
                <ul className="space-y-2">
                  {sichtbar.map((hinweis) => (
                    <li
                      key={hinweis.schluessel}
                      className={cn(
                        'rounded-lg border bg-white p-4',
                        hinweis.schwere === 'kritisch'
                          ? 'border-red-200 border-l-4 border-l-red-600'
                          : 'border-amber-200 border-l-4 border-l-amber-500',
                      )}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span
                              className={cn(
                                'rounded px-1.5 py-0.5 text-xs font-semibold uppercase',
                                hinweis.schwere === 'kritisch'
                                  ? 'bg-red-100 text-red-800'
                                  : 'bg-amber-100 text-amber-800',
                              )}
                            >
                              {hinweis.schwere}
                            </span>
                            <span className="text-xs text-gray-500">
                              {REGEL_LABEL[hinweis.regel] ?? hinweis.regel}
                            </span>
                            {hinweis.datum && (
                              <span className="text-xs text-gray-500">{formatDate(hinweis.datum)}</span>
                            )}
                          </div>
                          <p className="mt-1 font-semibold text-gray-900">{hinweis.titel}</p>
                          <p className="mt-0.5 text-sm text-gray-700">{hinweis.text}</p>
                        </div>
                        <Button
                          variant="ghost"
                          size="sm"
                          isLoading={busy === hinweis.schluessel}
                          onClick={() => void quittieren(hinweis)}
                        >
                          Erledigt
                        </Button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </>
          )
        )}
      </div>
    </MainLayout>
  );
};
