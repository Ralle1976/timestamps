/**
 * Planung: Serien-Dialog (MS 9)
 * RRULE, Feiertags-Regel, Vorschau der Termine und idempotentes Erzeugen.
 * Erzeugte Termine sind Entwürfe; Freigegebenes bleibt unangetastet.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { format, addDays } from 'date-fns';
import { Button } from '../common';
import type { FeiertagsRegel, Ressource, Serie, SerienVorschau } from '../../types';
import {
  createSerie,
  getErrorMessage,
  listSerien,
  patchSerie,
  serieGenerieren,
  serieVorschau,
} from '../../services';
import { formatDate } from '../../utils';

const REGEL_VORLAGEN: { label: string; rrule: string }[] = [
  { label: 'Mo–Fr (wöchentlich)', rrule: 'FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR' },
  { label: 'Jeden Montag', rrule: 'FREQ=WEEKLY;BYDAY=MO' },
  { label: 'Täglich', rrule: 'FREQ=DAILY' },
  { label: 'Monatlich am 1.', rrule: 'FREQ=MONTHLY;BYMONTHDAY=1' },
];

function alsLokaleEingabe(iso: string): string {
  const datum = new Date(iso);
  const offset = datum.getTimezoneOffset() * 60000;
  return new Date(datum.getTime() - offset).toISOString().slice(0, 16);
}

export interface SerienDialogProps {
  offen: boolean;
  ressourcen: Ressource[];
  onClose: () => void;
  onFertig: () => void;
}

export const SerienDialog: React.FC<SerienDialogProps> = ({ offen, ressourcen, onClose, onFertig }) => {
  const [serien, setSerien] = useState<Serie[]>([]);
  const [auswahl, setAuswahl] = useState<Serie | null>(null);
  const [titel, setTitel] = useState('');
  const [rrule, setRrule] = useState(REGEL_VORLAGEN[0].rrule);
  const [start, setStart] = useState('');
  const [dauer, setDauer] = useState('480');
  const [feiertagsRegel, setFeiertagsRegel] = useState<FeiertagsRegel>('auslassen');
  const [includeSaturdays, setIncludeSaturdays] = useState(false);
  const [includeSundays, setIncludeSundays] = useState(false);
  const [ressourcenIds, setRessourcenIds] = useState<string[]>([]);
  const [bis, setBis] = useState(format(addDays(new Date(), 90), 'yyyy-MM-dd'));
  const [vorschau, setVorschau] = useState<SerienVorschau | null>(null);
  const [meldung, setMeldung] = useState<string | null>(null);
  const [hinweise, setHinweise] = useState<string[]>([]);
  const [fehler, setFehler] = useState<string | null>(null);
  const [arbeitet, setArbeitet] = useState(false);

  const laden = useCallback(async () => {
    try {
      setSerien(await listSerien({}));
    } catch (error) {
      setFehler(getErrorMessage(error));
    }
  }, []);

  useEffect(() => {
    if (!offen) return;
    setFehler(null);
    setMeldung(null);
    setVorschau(null);
    setHinweise([]);
    setAuswahl(null);
    const beginn = new Date();
    beginn.setHours(7, 0, 0, 0);
    setTitel('');
    setStart(alsLokaleEingabe(beginn.toISOString()));
    void laden();
  }, [offen, laden]);

  if (!offen) return null;

  const anlegen = async () => {
    setArbeitet(true);
    setFehler(null);
    setMeldung(null);
    try {
      const serie = await createSerie({
        titel: titel.trim(),
        rrule,
        start: new Date(start).toISOString(),
        dauer_minuten: Number(dauer),
        feiertags_regel: feiertagsRegel,
        include_saturdays: includeSaturdays,
        include_sundays: includeSundays,
        ressourcen_ids: ressourcenIds,
      });
      setSerien((alt) => [serie, ...alt]);
      setAuswahl(serie);
      setMeldung('Serie angelegt. Jetzt Vorschau prüfen und Termine erzeugen.');
    } catch (error) {
      setFehler(getErrorMessage(error));
    } finally {
      setArbeitet(false);
    }
  };

  const vorschauLaden = async (serie: Serie) => {
    setArbeitet(true);
    setFehler(null);
    setMeldung(null);
    try {
      setAuswahl(serie);
      const vorschauWert = await serieVorschau(serie.id, { bis });
      setVorschau(vorschauWert);
      setHinweise(vorschauWert.hinweise ?? []);
    } catch (error) {
      setFehler(getErrorMessage(error));
    } finally {
      setArbeitet(false);
    }
  };

  const generieren = async (serie: Serie) => {
    setArbeitet(true);
    setFehler(null);
    try {
      const ergebnis = await serieGenerieren(serie.id, { bis });
      setMeldung(
        `${ergebnis.erstellt} angelegt, ${ergebnis.ersetzt} Entwürfe ersetzt, ${ergebnis.uebersprungen} übersprungen (nicht mehr Entwurf).`
      );
      setHinweise(ergebnis.hinweise ?? []);
      await laden();
      onFertig();
    } catch (error) {
      setFehler(getErrorMessage(error));
    } finally {
      setArbeitet(false);
    }
  };

  const aktivUmschalten = async (serie: Serie) => {
    try {
      const geaendert = await patchSerie(serie.id, { ist_aktiv: !serie.ist_aktiv });
      setSerien((alt) => alt.map((eintrag) => (eintrag.id === geaendert.id ? geaendert : eintrag)));
    } catch (error) {
      setFehler(getErrorMessage(error));
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-gray-900/40 p-4 sm:items-center">
      <div role="dialog" aria-modal="true" aria-label="Serientermine" className="w-full max-w-3xl rounded-lg border border-gray-200 bg-white p-4 shadow-lg">
        <div className="mb-3 flex items-start justify-between">
          <div>
            <h2 className="text-lg font-semibold text-gray-900">Serientermine</h2>
            <p className="text-xs text-gray-500">RRULE, Feiertags-Regel, Vorschau und Erzeugen.</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Dialog schließen" className="rounded-md p-1.5 text-gray-500 hover:bg-gray-100">
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        {fehler && <div role="alert" className="mb-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{fehler}</div>}
        {meldung && <div className="mb-2 rounded-md border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-800">{meldung}</div>}
        {hinweise.length > 0 && (
          <ul className="mb-2 space-y-1 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] text-amber-800">
            {hinweise.map((hinweis) => (
              <li key={hinweis}>{hinweis}</li>
            ))}
          </ul>
        )}

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="sm:col-span-2">
            <span className="text-xs font-medium text-gray-700">Titel</span>
            <input value={titel} onChange={(event) => setTitel(event.target.value)} maxLength={200} className="mt-1 min-h-[44px] w-full rounded-md border border-gray-300 px-3 text-sm" />
          </label>
          <label>
            <span className="text-xs font-medium text-gray-700">Wiederholung</span>
            <select value={rrule} onChange={(event) => setRrule(event.target.value)} className="mt-1 min-h-[44px] w-full rounded-md border border-gray-300 bg-white px-2 text-sm">
              {REGEL_VORLAGEN.map((vorlage) => (
                <option key={vorlage.rrule} value={vorlage.rrule}>{vorlage.label}</option>
              ))}
            </select>
            <input value={rrule} onChange={(event) => setRrule(event.target.value)} aria-label="RRULE" className="mt-1 min-h-[36px] w-full rounded-md border border-gray-200 px-2 font-mono text-[11px] text-gray-600" />
          </label>
          <label>
            <span className="text-xs font-medium text-gray-700">Erster Termin</span>
            <input type="datetime-local" value={start} onChange={(event) => setStart(event.target.value)} className="mt-1 min-h-[44px] w-full rounded-md border border-gray-300 px-3 text-sm tabular-nums" />
          </label>
          <label>
            <span className="text-xs font-medium text-gray-700">Dauer (Minuten)</span>
            <input type="number" min={1} max={1440} value={dauer} onChange={(event) => setDauer(event.target.value)} className="mt-1 min-h-[44px] w-full rounded-md border border-gray-300 px-3 text-sm tabular-nums" />
          </label>
          <label>
            <span className="text-xs font-medium text-gray-700">Feiertags-Regel</span>
            <select value={feiertagsRegel} onChange={(event) => setFeiertagsRegel(event.target.value as FeiertagsRegel)} className="mt-1 min-h-[44px] w-full rounded-md border border-gray-300 bg-white px-2 text-sm">
              <option value="auslassen">Auslassen (skip)</option>
              <option value="verschieben">Auf nächsten Arbeitstag verschieben (shift_next_workday)</option>
              <option value="ignorieren">Trotzdem planen (include)</option>
            </select>
          </label>
          <div className="sm:col-span-2">
            <p className="text-xs font-medium text-gray-700">Ausnahmen (Standard: überspringen)</p>
            <div className="mt-1 flex flex-wrap gap-3">
              <label className="inline-flex items-center gap-1.5 text-sm text-gray-800">
                <input
                  type="checkbox"
                  checked={includeSaturdays}
                  onChange={(event) => setIncludeSaturdays(event.target.checked)}
                  className="h-4 w-4 rounded border-gray-300 text-blue-600"
                />
                Samstag planen
              </label>
              <label className="inline-flex items-center gap-1.5 text-sm text-gray-800">
                <input
                  type="checkbox"
                  checked={includeSundays}
                  onChange={(event) => setIncludeSundays(event.target.checked)}
                  className="h-4 w-4 rounded border-gray-300 text-blue-600"
                />
                Sonntag planen
              </label>
            </div>
            <p className="mt-1 text-[11px] text-gray-500">
              Feiertage, Sonntage und freie Tage laut Arbeitszeitmodell werden standardmäßig übersprungen.
            </p>
          </div>
        </div>

        <fieldset className="mt-3">
          <legend className="text-xs font-medium text-gray-700">Ressourcen je Termin</legend>
          <div className="mt-1 flex max-h-28 flex-wrap gap-2 overflow-y-auto rounded-md border border-gray-200 p-2">
            {ressourcen.filter((ressource) => ressource.ist_aktiv).map((ressource) => (
              <label key={ressource.id} className="flex items-center gap-1.5 text-sm text-gray-800">
                <input
                  type="checkbox"
                  checked={ressourcenIds.includes(ressource.id)}
                  onChange={(event) =>
                    setRessourcenIds((alt) =>
                      event.target.checked ? [...alt, ressource.id] : alt.filter((id) => id !== ressource.id)
                    )
                  }
                  className="h-4 w-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                />
                {ressource.name}
              </label>
            ))}
          </div>
        </fieldset>

        <div className="mt-3 flex flex-wrap items-end gap-2">
          <label>
            <span className="text-xs font-medium text-gray-700">Erzeugen bis</span>
            <input type="date" value={bis} onChange={(event) => setBis(event.target.value)} className="mt-1 min-h-[44px] rounded-md border border-gray-300 px-3 text-sm tabular-nums" />
          </label>
          <Button size="sm" variant="primary" onClick={() => void anlegen()} disabled={!titel.trim() || !start} isLoading={arbeitet}>
            Serie anlegen
          </Button>
        </div>

        <div className="mt-4 border-t border-gray-100 pt-3">
          <h3 className="text-sm font-semibold text-gray-900">Bestehende Serien</h3>
          <ul className="mt-1 divide-y divide-gray-100">
            {serien.map((serie) => (
              <li key={serie.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-gray-900">{serie.titel}</p>
                  <p className="text-[11px] text-gray-500">
                    {serie.regel_text} · {serie.dauer_minuten} Min · Feiertag: {serie.feiertags_regel}
                    {!serie.ist_aktiv && ' · inaktiv'}
                  </p>
                </div>
                <div className="flex gap-1">
                  <Button size="sm" variant="secondary" onClick={() => void vorschauLaden(serie)}>Vorschau</Button>
                  <Button size="sm" variant="primary" onClick={() => void generieren(serie)} isLoading={arbeitet}>Erzeugen</Button>
                  <Button size="sm" variant="ghost" onClick={() => void aktivUmschalten(serie)}>
                    {serie.ist_aktiv ? 'Deaktivieren' : 'Aktivieren'}
                  </Button>
                </div>
              </li>
            ))}
            {serien.length === 0 && <li className="py-2 text-sm text-gray-500">Noch keine Serie angelegt.</li>}
          </ul>
        </div>

        {vorschau && (
          <div className="mt-3 rounded-md border border-gray-200 bg-gray-50 p-2">
            <p className="text-xs font-medium text-gray-700">
              Vorschau für {auswahl?.titel}: {vorschau.anzahl} Termine
            </p>
            <ul className="mt-1 max-h-32 space-y-0.5 overflow-y-auto text-[11px] text-gray-600">
              {vorschau.termine.slice(0, 40).map((termin) => (
                <li key={termin.serie_start} className="flex items-center gap-2 tabular-nums">
                  <span className={termin.wird_angelegt ? '' : 'line-through text-gray-400'}>
                    {formatDate(termin.start)} {format(new Date(termin.start), 'HH:mm')}
                  </span>
                  {termin.hindernis && <span className="text-amber-700">{termin.hindernis}</span>}
                  {termin.feiertag && <span className="text-amber-700">Feiertag</span>}
                  {termin.verschoben && <span className="text-blue-700">verschoben</span>}
                  {termin.existiert && <span className="text-gray-500">existiert</span>}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
};
