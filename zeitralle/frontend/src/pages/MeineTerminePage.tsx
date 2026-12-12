/**
 * MeineTerminePage
 * Eigene freigegebene Termine in Tag/Woche/Monat innerhalb des
 * Sichtbarkeits-Horizonts. Ein Klick startet die Zeiterfassung.
 */

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { addDays, addMonths, addWeeks } from 'date-fns';
import toast from 'react-hot-toast';
import { AlertCircle, CalendarCheck2, ChevronLeft, ChevronRight, MapPin, Play, Clock } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Button, Spinner } from '../components/common';
import { StatusBadge } from '../components/planung';
import { bestaetigeTermin, getErrorMessage, getHorizont, getMeineTermine } from '../services';
import { useTimeEntry } from '../hooks';
import type { Horizont, Termin } from '../types';
import {
  ANSICHT_LABEL,
  ANSICHT_SCHRITT,
  START_HINDERNIS_TEXT,
  ansichtFenster,
  cn,
  formatDate,
  gruppiereTermine,
  stempelAusTermin,
  terminAktionen,
  terminZeitText,
  type TerminAnsicht,
} from '../utils';

const ANSICHTEN: TerminAnsicht[] = ['tag', 'woche', 'monat'];

export const MeineTerminePage: React.FC = () => {
  const [ansicht, setAnsicht] = useState<TerminAnsicht>('woche');
  const [stichtag, setStichtag] = useState(() => new Date());
  const [termine, setTermine] = useState<Termin[]>([]);
  const [horizont, setHorizont] = useState<Horizont | null>(null);
  const [laden, setLaden] = useState(true);
  const [fehler, setFehler] = useState<string | null>(null);
  const [startet, setStartet] = useState<string | null>(null);
  const { currentStatus, clockIn, error: stempelFehler, clearError } = useTimeEntry();

  // stable window: new Date objects per render would refetch in a loop
  const fenster = useMemo(() => ansichtFenster(ansicht, stichtag), [ansicht, stichtag]);

  const ladenDaten = useCallback(async () => {
    setLaden(true);
    setFehler(null);
    try {
      const [termineListe, horizontWert] = await Promise.all([
        getMeineTermine({ von: fenster.von.toISOString(), bis: fenster.bis.toISOString() }),
        getHorizont(),
      ]);
      setTermine(termineListe);
      setHorizont(horizontWert);
    } catch (error) {
      setFehler(getErrorMessage(error));
    } finally {
      setLaden(false);
    }
  }, [fenster.von, fenster.bis]);

  useEffect(() => {
    void ladenDaten();
  }, [ladenDaten]);

  const bestaetigen = async (termin: Termin) => {
    try {
      await bestaetigeTermin(termin.id);
      toast.success('Termin bestätigt');
      await ladenDaten();
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  };

  const starten = async (termin: Termin) => {
    setStartet(termin.id);
    clearError();
    try {
      await clockIn(stempelAusTermin(termin));
      toast.success('Zeiterfassung gestartet');
      await ladenDaten();
    } catch (error) {
      toast.error(getErrorMessage(error));
    } finally {
      setStartet(null);
    }
  };

  const gruppen = gruppiereTermine(termine);

  return (
    <MainLayout>
      <div className="space-y-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-gray-900">Meine Termine</h1>
          <p className="mt-1 text-sm text-gray-600">
            Freigegebene Einsätze ab Ihrem Sichtbarkeits-Horizont — bestätigen und direkt starten.
          </p>
          {horizont && (
            <p className="mt-1 text-xs text-gray-500 tabular-nums">
              Sichtbar bis {formatDate(horizont.sichtbar_bis)} · Horizont {horizont.sichtbarkeits_horizont_tage} Tage
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-gray-200 bg-white px-2 py-1.5">
          <div className="flex items-center gap-1">
            <button
              type="button"
              aria-label={ANSICHT_SCHRITT[ansicht].zurueck}
              onClick={() => setStichtag((alt) => (ansicht === 'tag' ? addDays(alt, -1) : ansicht === 'woche' ? addWeeks(alt, -1) : addMonths(alt, -1)))}
              className="rounded-md p-2 text-gray-600 transition-colors duration-150 hover:bg-gray-100"
            >
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={() => setStichtag(new Date())}
              className="rounded-md border border-gray-200 px-2 py-1 text-xs font-medium text-gray-700 hover:bg-gray-50"
            >
              Heute
            </button>
            <button
              type="button"
              aria-label={ANSICHT_SCHRITT[ansicht].vor}
              onClick={() => setStichtag((alt) => (ansicht === 'tag' ? addDays(alt, 1) : ansicht === 'woche' ? addWeeks(alt, 1) : addMonths(alt, 1)))}
              className="rounded-md p-2 text-gray-600 transition-colors duration-150 hover:bg-gray-100"
            >
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            </button>
            <span className="ml-1 text-sm font-semibold text-gray-900 tabular-nums">{fenster.label}</span>
          </div>
          <div className="flex overflow-hidden rounded-md border border-gray-200">
            {ANSICHTEN.map((wert) => (
              <button
                key={wert}
                type="button"
                onClick={() => setAnsicht(wert)}
                className={cn(
                  'px-2.5 py-1 text-xs font-medium transition-colors duration-150',
                  ansicht === wert ? 'bg-blue-600 text-white' : 'bg-white text-gray-700 hover:bg-gray-50'
                )}
              >
                {ANSICHT_LABEL[wert]}
              </button>
            ))}
          </div>
        </div>

        {(fehler || stempelFehler) && (
          <div role="alert" className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{fehler ?? stempelFehler}</span>
          </div>
        )}

        {laden && <Spinner size="lg" className="py-12" />}

        {!laden && gruppen.length === 0 && (
          <div className="rounded-lg border border-gray-200 bg-white p-6 text-center text-sm text-gray-500">
            Keine freigegebenen Termine in diesem Zeitraum.
          </div>
        )}

        {!laden && (
          <div className="space-y-4">
            {gruppen.map((gruppe) => (
              <section key={gruppe.datum}>
                <h2 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-gray-500">
                  {gruppe.label}
                </h2>
                <ul className="space-y-2">
                  {gruppe.termine.map((termin) => {
                    const aktionen = terminAktionen(termin, currentStatus);
                    return (
                      <li
                        key={termin.id}
                        className="rounded-lg border border-gray-200 bg-white p-3"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="inline-flex items-center gap-1 text-sm font-semibold text-gray-900 tabular-nums">
                                <Clock className="h-3.5 w-3.5 text-gray-400" aria-hidden="true" />
                                {terminZeitText(termin)}
                              </span>
                              <StatusBadge status={termin.status} />
                            </div>
                            <p className="mt-1 font-medium text-gray-900">{termin.titel}</p>
                            {termin.auftrag_name && (
                              <p className="text-sm text-gray-600">{termin.auftrag_name}</p>
                            )}
                            {termin.auftrag_adresse && (
                              <p className="mt-0.5 inline-flex items-center gap-1 text-xs text-gray-500">
                                <MapPin className="h-3 w-3" aria-hidden="true" /> {termin.auftrag_adresse}
                              </p>
                            )}
                            {termin.notiz && (
                              <p className="mt-1 rounded-md bg-gray-50 px-2 py-1 text-xs text-gray-600">
                                {termin.notiz}
                              </p>
                            )}
                          </div>
                          <div className="flex flex-col items-end gap-1">
                            {aktionen.bestaetigen && (
                              <Button size="sm" variant="secondary" onClick={() => void bestaetigen(termin)}>
                                <CalendarCheck2 className="mr-1 h-4 w-4" aria-hidden="true" /> Bestätigen
                              </Button>
                            )}
                            {aktionen.starten ? (
                              <Button
                                size="sm"
                                variant="primary"
                                onClick={() => void starten(termin)}
                                isLoading={startet === termin.id}
                              >
                                <Play className="mr-1 h-4 w-4" aria-hidden="true" /> Zeiterfassung starten
                              </Button>
                            ) : (
                              aktionen.hindernis && (
                                <p className="max-w-[220px] text-right text-[11px] text-gray-500">
                                  {START_HINDERNIS_TEXT[aktionen.hindernis]}
                                </p>
                              )
                            )}
                          </div>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </section>
            ))}
          </div>
        )}
      </div>
    </MainLayout>
  );
};
