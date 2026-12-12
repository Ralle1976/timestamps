/**
 * Planung: Formularfelder des Termin-Dialogs (MS 9)
 * Reine Darstellung mit kontrollierten Werten; die Regeln (Speichern,
 * Konflikte, Status) liegen im Dialog. Ausnahme-Flags heben den
 * Standard-Skip für Samstag/Sonntag/Feiertag auf.
 */

import React, { useMemo } from 'react';
import type { Ressource } from '../../types';
import type { AuftragKurz } from '../../services/auftragService';

const EINGABE =
  'mt-1 min-h-[44px] w-full rounded-md border border-gray-300 px-3 text-sm focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-100';

export interface TerminFormularWerte {
  titel: string;
  start: string;
  ende: string;
  auftragId: string;
  kolonneId: string;
  notiz: string;
  ausgewaehlt: string[];
  includeSaturdays: boolean;
  includeSundays: boolean;
  includeHolidays: boolean;
}

export interface TerminFormularProps {
  werte: TerminFormularWerte;
  setzen: <K extends keyof TerminFormularWerte>(feld: K, wert: TerminFormularWerte[K]) => void;
  ressourcen: Ressource[];
  auftraege: AuftragKurz[];
  kolonnen: { id: string; name: string }[];
  gesperrt: boolean;
}

const AUSNAHMEN: { feld: 'includeSaturdays' | 'includeSundays' | 'includeHolidays'; text: string }[] = [
  { feld: 'includeSaturdays', text: 'Samstag planen' },
  { feld: 'includeSundays', text: 'Sonntag planen' },
  { feld: 'includeHolidays', text: 'Feiertag planen' },
];

export const TerminFormular: React.FC<TerminFormularProps> = ({
  werte,
  setzen,
  ressourcen,
  auftraege,
  kolonnen,
  gesperrt,
}) => {
  const nachTyp = useMemo(() => {
    const gruppen: Record<string, Ressource[]> = { mitarbeiter: [], maschine: [], extern: [] };
    ressourcen.filter((ressource) => ressource.ist_aktiv).forEach((ressource) => {
      gruppen[ressource.typ].push(ressource);
    });
    return gruppen;
  }, [ressourcen]);

  const umschalten = (id: string, aktiv: boolean) => {
    setzen(
      'ausgewaehlt',
      aktiv ? [...werte.ausgewaehlt, id] : werte.ausgewaehlt.filter((wert) => wert !== id)
    );
  };

  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
      <label className="sm:col-span-2">
        <span className="text-xs font-medium text-gray-700">Titel</span>
        <input
          value={werte.titel}
          onChange={(event) => setzen('titel', event.target.value)}
          maxLength={200}
          disabled={gesperrt}
          className={EINGABE}
        />
      </label>
      <label>
        <span className="text-xs font-medium text-gray-700">Beginn</span>
        <input
          type="datetime-local"
          value={werte.start}
          onChange={(event) => setzen('start', event.target.value)}
          disabled={gesperrt}
          className={`${EINGABE} tabular-nums`}
        />
      </label>
      <label>
        <span className="text-xs font-medium text-gray-700">Ende</span>
        <input
          type="datetime-local"
          value={werte.ende}
          onChange={(event) => setzen('ende', event.target.value)}
          disabled={gesperrt}
          className={`${EINGABE} tabular-nums`}
        />
      </label>
      <label>
        <span className="text-xs font-medium text-gray-700">Auftrag</span>
        <select
          value={werte.auftragId}
          onChange={(event) => setzen('auftragId', event.target.value)}
          disabled={gesperrt}
          className={`${EINGABE} bg-white px-2`}
        >
          <option value="">Ohne Auftrag</option>
          {auftraege.map((auftrag) => (
            <option key={auftrag.id} value={auftrag.id}>{auftrag.name}</option>
          ))}
        </select>
      </label>
      <label>
        <span className="text-xs font-medium text-gray-700">Kolonne</span>
        <select
          value={werte.kolonneId}
          onChange={(event) => setzen('kolonneId', event.target.value)}
          disabled={gesperrt}
          className={`${EINGABE} bg-white px-2`}
        >
          <option value="">Ohne Kolonne</option>
          {kolonnen.map((kolonne) => (
            <option key={kolonne.id} value={kolonne.id}>{kolonne.name}</option>
          ))}
        </select>
      </label>
      <label className="sm:col-span-2">
        <span className="text-xs font-medium text-gray-700">Notiz (für Mitarbeitende sichtbar)</span>
        <textarea
          value={werte.notiz}
          onChange={(event) => setzen('notiz', event.target.value)}
          rows={2}
          maxLength={2000}
          disabled={gesperrt}
          className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-100"
        />
      </label>

      <fieldset className="sm:col-span-2">
        <legend className="text-xs font-medium text-gray-700">Ausnahmen vom Standard-Skip</legend>
        <p className="mt-0.5 text-[11px] text-gray-500">
          Standardmäßig werden Sonntage, Feiertage und freie Tage laut Arbeitszeitmodell übersprungen.
          Mehrträgige Termine werden je erlaubtem Tag als Block angelegt.
        </p>
        <div className="mt-1 flex flex-wrap gap-3">
          {AUSNAHMEN.map(({ feld, text }) => (
            <label key={feld} className="inline-flex items-center gap-1.5 text-sm text-gray-800">
              <input
                type="checkbox"
                checked={werte[feld]}
                onChange={(event) => setzen(feld, event.target.checked)}
                disabled={gesperrt}
                className="h-4 w-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
              />
              {text}
            </label>
          ))}
        </div>
        {(werte.includeSundays || werte.includeHolidays) && (
          <p className="mt-1 rounded-md border border-amber-200 bg-amber-50 px-2 py-1 text-[11px] text-amber-800">
            ArbZG §9/§11: Ersatzruhetag erforderlich · §3b EStG: Zuschläge nur auf Grundlohn steuerfrei (MS 8).
          </p>
        )}
      </fieldset>

      <fieldset className="sm:col-span-2">
        <legend className="text-xs font-medium text-gray-700">Ressourcen</legend>
        <div className="mt-1 max-h-40 space-y-2 overflow-y-auto rounded-md border border-gray-200 p-2">
          {(['mitarbeiter', 'maschine', 'extern'] as const).map((typ) => (
            <div key={typ}>
              <p className="text-[11px] uppercase tracking-wide text-gray-400">
                {typ === 'mitarbeiter' ? 'Mitarbeiter' : typ === 'maschine' ? 'Maschinen' : 'Externe'}
              </p>
              {nachTyp[typ].length === 0 && <p className="text-xs text-gray-400">keine</p>}
              {nachTyp[typ].map((ressource) => (
                <label key={ressource.id} className="flex items-center gap-2 py-0.5 text-sm text-gray-800">
                  <input
                    type="checkbox"
                    checked={werte.ausgewaehlt.includes(ressource.id)}
                    onChange={(event) => umschalten(ressource.id, event.target.checked)}
                    disabled={gesperrt}
                    className="h-4 w-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                  />
                  <span className="truncate">{ressource.name}</span>
                  {ressource.benoetigte_qualifikation && (
                    <span className="rounded bg-amber-50 px-1 text-[10px] text-amber-800">
                      Bediener: {ressource.benoetigte_qualifikation.code}
                    </span>
                  )}
                </label>
              ))}
            </div>
          ))}
        </div>
      </fieldset>
    </div>
  );
};
