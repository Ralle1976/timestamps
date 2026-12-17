/**
 * PlanungPage
 * Feinplanung (Tafel mit Drag & Drop und Konflikt-Wächter) und Grobplanung
 * (Netto-Kapazität, Auslastungs-Ampel) - Planner (admin/kolonnenführer).
 */

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { addDays, addWeeks, endOfWeek, format, startOfWeek } from 'date-fns';
import { de } from 'date-fns/locale';
import { AlertCircle, Boxes, CalendarPlus, ChevronLeft, ChevronRight, Repeat } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Button, Spinner } from '../components/common';
import {
  KapazitaetsStreifen,
  KonfliktListe,
  PlanungsTafel,
  SerienDialog,
  TerminDialog,
} from '../components/planung';
import {
  getErrorMessage,
  getKapazitaet,
  getKonfliktFehler,
  listEintraege,
  listKonflikte,
  listRessourcen,
  patchEintrag,
} from '../services';
import type { Kapazitaet, Konflikt, Ressource, Termin, TerminAntwort } from '../types';
import { cn } from '../utils';

type Ansicht = 'grob' | 'fein';

export const PlanungPage: React.FC = () => {
  const [ansicht, setAnsicht] = useState<Ansicht>('fein');
  const [stichtag, setStichtag] = useState<Date>(() => new Date());
  const [ressourcen, setRessourcen] = useState<Ressource[]>([]);
  const [termine, setTermine] = useState<Termin[]>([]);
  const [konflikte, setKonflikte] = useState<Konflikt[]>([]);
  const [kapazitaet, setKapazitaet] = useState<Kapazitaet | null>(null);
  const [mitarbeiterAnzahl, setMitarbeiterAnzahl] = useState('');
  const [maschinenAnzahl, setMaschinenAnzahl] = useState('');
  const [laden, setLaden] = useState(true);
  const [fehler, setFehler] = useState<string | null>(null);
  const [dialog, setDialog] = useState<{ offen: boolean; termin: Termin | null; start?: Date }>({
    offen: false,
    termin: null,
  });
  const [serienOffen, setSerienOffen] = useState(false);

  const tage = useMemo(() => {
    const montag = startOfWeek(stichtag, { locale: de });
    return Array.from({ length: 7 }, (_, index) => addDays(montag, index));
  }, [stichtag]);

  const fenster = useMemo(() => {
    const von = startOfWeek(stichtag, { locale: de });
    return { von, bis: endOfWeek(stichtag, { locale: de }) };
  }, [stichtag]);

  const ladenDaten = useCallback(async () => {
    setLaden(true);
    setFehler(null);
    try {
      const [ressourcenListe, termineListe, konfliktListe, kapazitaetsWert] = await Promise.all([
        listRessourcen({ ist_aktiv: true }),
        listEintraege({ von: fenster.von.toISOString(), bis: fenster.bis.toISOString() }),
        listKonflikte({ von: fenster.von.toISOString(), bis: fenster.bis.toISOString() }),
        getKapazitaet({
          von: fenster.von.toISOString(),
          bis: fenster.bis.toISOString(),
          mitarbeiter_anzahl: mitarbeiterAnzahl ? Number(mitarbeiterAnzahl) : undefined,
          maschinen_anzahl: maschinenAnzahl ? Number(maschinenAnzahl) : undefined,
        }),
      ]);
      setRessourcen(ressourcenListe);
      setTermine(termineListe);
      setKonflikte(konfliktListe);
      setKapazitaet(kapazitaetsWert);
    } catch (error) {
      const konfliktFehler = getKonfliktFehler(error);
      setFehler(konfliktFehler ? konfliktFehler.message : getErrorMessage(error));
    } finally {
      setLaden(false);
    }
  }, [fenster, mitarbeiterAnzahl, maschinenAnzahl]);

  useEffect(() => {
    void ladenDaten();
  }, [ladenDaten]);

  const verschieben = async (termin: Termin, start: Date, ende: Date) => {
    try {
      const antwort = await patchEintrag(termin.id, {
        start: start.toISOString(),
        ende: ende.toISOString(),
      });
      setTermine((alt) => alt.map((eintrag) => (eintrag.id === antwort.eintrag.id ? antwort.eintrag : eintrag)));
      setKonflikte(antwort.konflikte);
      void ladenDaten();
    } catch (error) {
      const konfliktFehler = getKonfliktFehler(error);
      setFehler(
        konfliktFehler
          ? `${konfliktFehler.message}: ${konfliktFehler.konflikte.map((k) => k.meldung).join(' · ')}`
          : getErrorMessage(error)
      );
    }
  };

  const gespeichert = (antwort: TerminAntwort) => {
    setTermine((alt) => {
      const vorhanden = alt.some((eintrag) => eintrag.id === antwort.eintrag.id);
      return vorhanden
        ? alt.map((eintrag) => (eintrag.id === antwort.eintrag.id ? antwort.eintrag : eintrag))
        : [...alt, antwort.eintrag];
    });
    setKonflikte(antwort.konflikte);
    void ladenDaten();
  };

  const blockierend = konflikte.filter((konflikt) => konflikt.grad === 'blockiert').length;
  const warnungen = konflikte.length - blockierend;

  return (
    <MainLayout>
      <div className="space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">Planer (SOLL)</h1>
            <p className="mt-1 text-sm text-ink-muted">
              SOLL-Planung getrennt vom IST-Kalender: Kapazität, Termine, Serien und Bedienpflicht für Mitarbeiter und Maschinen.
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5">
            <Link to="/planer/ressourcen">
              <Button size="sm" variant="secondary">
                <Boxes className="me-1 h-4 w-4" aria-hidden="true" /> Ressourcen
              </Button>
            </Link>
            <Button size="sm" variant="secondary" onClick={() => setSerienOffen(true)}>
              <Repeat className="me-1 h-4 w-4" aria-hidden="true" /> Serien
            </Button>
            <Button
              size="sm"
              variant="primary"
              onClick={() => setDialog({ offen: true, termin: null, start: tage[0] })}
            >
              <CalendarPlus className="me-1 h-4 w-4" aria-hidden="true" /> Neuer Termin
            </Button>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-ink-border bg-surface px-2.5 py-2">
          <div className="flex items-center gap-1">
            <button
              type="button"
              aria-label="Vorherige Woche"
              onClick={() => setStichtag((alt) => addWeeks(alt, -1))}
              className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-md text-ink-muted transition-colors duration-150 hover:bg-surface-sunken hover:text-ink"
            >
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={() => setStichtag(new Date())}
              className="min-h-[44px] rounded-md border border-ink-strong px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken"
            >
              Heute
            </button>
            <button
              type="button"
              aria-label="Nächste Woche"
              onClick={() => setStichtag((alt) => addWeeks(alt, 1))}
              className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-md text-ink-muted transition-colors duration-150 hover:bg-surface-sunken hover:text-ink"
            >
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            </button>
            <span className="ms-1 text-sm font-semibold text-ink tabular-nums">
              {format(tage[0], 'dd.MM.', { locale: de })} – {format(tage[6], 'dd.MM.yyyy', { locale: de })}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex overflow-hidden rounded-md border border-ink-strong">
              {(['grob', 'fein'] as Ansicht[]).map((wert) => (
                <button
                  key={wert}
                  type="button"
                  onClick={() => setAnsicht(wert)}
                  className={cn(
                    'min-h-[44px] px-3 py-1.5 text-xs font-medium transition-colors duration-150',
                    ansicht === wert ? 'bg-primary-600 text-primary-contrast' : 'bg-surface text-ink hover:bg-surface-sunken'
                  )}
                >
                  {wert === 'grob' ? 'Grobplanung' : 'Feinplanung'}
                </button>
              ))}
            </div>
            {(blockierend > 0 || warnungen > 0) && (
              <span className="rounded-md border border-danger-600/30 bg-danger-50 px-2.5 py-1 text-xs font-medium tabular-nums text-danger-600">
                {blockierend} Blocker · {warnungen} Warnungen
              </span>
            )}
          </div>
        </div>

        {fehler && (
          <div role="alert" className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <div className="min-w-0">
              <p>{fehler}</p>
              <button type="button" className="mt-1 text-xs underline" onClick={() => void ladenDaten()}>
                Erneut laden
              </button>
            </div>
          </div>
        )}

        {laden && <Spinner size="lg" className="py-12" />}

        {!laden && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-end gap-2">
              <label>
                <span className="block text-xs text-ink-muted">What-if Mitarbeiter</span>
                <input
                  type="number"
                  min={0}
                  value={mitarbeiterAnzahl}
                  onChange={(event) => setMitarbeiterAnzahl(event.target.value)}
                  placeholder="IST"
                  className="min-h-[44px] w-24 rounded-md border border-ink-strong bg-surface px-2.5 text-sm tabular-nums text-ink"
                />
              </label>
              <label>
                <span className="block text-xs text-ink-muted">What-if Maschinen</span>
                <input
                  type="number"
                  min={0}
                  value={maschinenAnzahl}
                  onChange={(event) => setMaschinenAnzahl(event.target.value)}
                  placeholder="IST"
                  className="min-h-[44px] w-24 rounded-md border border-ink-strong bg-surface px-2.5 text-sm tabular-nums text-ink"
                />
              </label>
              <Button size="sm" variant="secondary" onClick={() => void ladenDaten()}>Neu rechnen</Button>
            </div>

            {ansicht === 'grob' && <KapazitaetsStreifen kapazitaet={kapazitaet} laden={laden} />}

            {ansicht === 'fein' && (
              <PlanungsTafel
                tage={tage}
                ressourcen={ressourcen}
                termine={termine}
                konflikte={konflikte}
                onTerminClick={(termin) => setDialog({ offen: true, termin })}
                onVerschieben={(termin, start, ende) => void verschieben(termin, start, ende)}
                onNeu={(start) => setDialog({ offen: true, termin: null, start })}
              />
            )}

            {konflikte.length > 0 && (
              <div className="rounded-lg border border-ink-border bg-surface p-3">
                <h2 className="mb-2 text-sm font-semibold text-ink">Konflikte dieser Woche</h2>
                <KonfliktListe konflikte={konflikte} />
              </div>
            )}
          </div>
        )}
      </div>

      <TerminDialog
        offen={dialog.offen}
        termin={dialog.termin}
        startVorschlag={dialog.start}
        ressourcen={ressourcen}
        onClose={() => {
          setDialog({ offen: false, termin: null });
          void ladenDaten();
        }}
        onGespeichert={gespeichert}
      />
      <SerienDialog
        offen={serienOffen}
        ressourcen={ressourcen}
        onClose={() => {
          setSerienOffen(false);
          void ladenDaten();
        }}
        onFertig={() => void ladenDaten()}
      />
    </MainLayout>
  );
};
