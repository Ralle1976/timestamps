/**
 * Ressourcen-Stammdaten: Tabelle mit Typfilter (Alle/Mitarbeiter/
 * Fahrzeug/Maschine/Extern), Neuanlage über RessourceAnlegenForm und
 * Mitarbeiter-Abgleich (MS 9).
 */

import React, { useMemo, useState } from 'react';
import { AlertTriangle, Plus } from 'lucide-react';
import { Button } from '../common';
import { ResourceTypeIcon } from '../planungstafel/ResourceIcons';
import type { PlanQualifikation, Ressource, RessourceTyp, Arbeitstag } from '../../types';
import { createRessource, getErrorMessage, syncMitarbeiter } from '../../services';
import { getActiveTeams } from '../../services/teamService';
import {
  parseDezimal,
  RESSOURCE_TYP_LABEL,
  zaehleAbgelaufene,
} from '../../utils';
import { RessourceAnlegenForm, type RessourceAnlegenWerte } from './RessourceAnlegenForm';

export interface RessourcenTabelleProps {
  ressourcen: Ressource[];
  qualifikationen: PlanQualifikation[];
  ausgewaehlt: string | null;
  onAuswahl: (ressourceId: string) => void;
  onGeaendert: () => void;
  onFehler: (meldung: string | null) => void;
}

type TypFilter = 'alle' | RessourceTyp;

const FILTER: TypFilter[] = ['alle', 'mitarbeiter', 'fahrzeug', 'maschine', 'extern'];

export const RessourcenTabelle: React.FC<RessourcenTabelleProps> = ({
  ressourcen,
  qualifikationen,
  ausgewaehlt,
  onAuswahl,
  onGeaendert,
  onFehler,
}) => {
  const [typFilter, setTypFilter] = useState<TypFilter>('alle');
  const [formOffen, setFormOffen] = useState(false);
  const [kolonnen, setKolonnen] = useState<{ id: string; name: string }[]>([]);
  const [arbeitet, setArbeitet] = useState(false);

  const sichtbare = useMemo(
    () => (typFilter === 'alle' ? ressourcen : ressourcen.filter((r) => r.typ === typFilter)),
    [ressourcen, typFilter],
  );

  const formOeffnen = async () => {
    setFormOffen(true);
    onFehler(null);
    try {
      const teams = await getActiveTeams();
      setKolonnen(teams.map((team) => ({ id: team.id, name: team.name })));
    } catch {
      setKolonnen([]);
    }
  };

  const anlegen = async (werte: RessourceAnlegenWerte) => {
    if (!werte.name) {
      onFehler('Bitte einen Namen angeben.');
      return;
    }
    const soll = werte.tagesSoll.trim() ? parseDezimal(werte.tagesSoll) : null;
    if (werte.tagesSoll.trim() && soll === null) {
      onFehler('Tages-Soll-Stunden bitte mit höchstens zwei Nachkommastellen angeben.');
      return;
    }
    setArbeitet(true);
    onFehler(null);
    try {
      await createRessource({
        typ: werte.typ,
        name: werte.name,
        kennzeichen: werte.typ === 'fahrzeug' || werte.typ === 'maschine'
          ? werte.kennzeichen || null
          : null,
        kategorie: werte.typ === 'fahrzeug' ? werte.kategorie || null : null,
        benoetigte_qualifikation_id: werte.typ === 'maschine'
          ? werte.benoetigteQualifikationId || null
          : null,
        kolonne_id: werte.kolonneId || null,
        tages_soll_stunden: soll,
        arbeitstage: werte.arbeitstage.length > 0 ? (werte.arbeitstage as Arbeitstag[]) : null,
      });
      setFormOffen(false);
      onGeaendert();
    } catch (error) {
      onFehler(getErrorMessage(error));
    } finally {
      setArbeitet(false);
    }
  };

  const sync = async () => {
    if (!window.confirm('Für jeden Mitarbeiter ohne Ressource wird eine angelegt. Fortfahren?')) return;
    setArbeitet(true);
    onFehler(null);
    try {
      const ergebnis = await syncMitarbeiter();
      onFehler(null);
      window.alert(`${ergebnis.erstellt} Mitarbeiter-Ressource(n) angelegt.`);
      onGeaendert();
    } catch (error) {
      onFehler(getErrorMessage(error));
    } finally {
      setArbeitet(false);
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-1.5">
        <div
          role="radiogroup"
          aria-label="Ressourcentyp"
          data-testid="ressourcen-typ"
          className="inline-flex overflow-hidden rounded-md border border-ink-strong bg-surface"
        >
          {FILTER.map((wert) => (
            <button
              key={wert}
              type="button"
              role="radio"
              aria-checked={typFilter === wert}
              data-testid={`ressourcen-typ-${wert}`}
              onClick={() => setTypFilter(wert)}
              className={
                typFilter === wert
                  ? 'min-h-[36px] bg-primary-600 px-2.5 py-1 text-xs font-semibold text-primary-contrast'
                  : 'min-h-[36px] bg-surface px-2.5 py-1 text-xs font-medium text-ink hover:bg-surface-sunken'
              }
            >
              {wert === 'alle' ? 'Alle' : RESSOURCE_TYP_LABEL[wert]}
            </button>
          ))}
        </div>
        <Button size="sm" variant="secondary" data-testid="ressource-neu" onClick={() => void formOeffnen()}>
          <Plus className="me-1 h-4 w-4" aria-hidden="true" /> Ressource anlegen
        </Button>
      </div>

      {formOffen && (
        <RessourceAnlegenForm
          qualifikationen={qualifikationen}
          kolonnen={kolonnen}
          arbeitet={arbeitet}
          onAnlegen={(werte) => void anlegen(werte)}
          onAbbrechen={() => setFormOffen(false)}
          onMitarbeiterSync={() => void sync()}
        />
      )}

      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-ink-border text-[11px] uppercase tracking-wide text-ink-muted">
              <th className="py-2 pr-2">Name</th>
              <th className="py-2 pr-2">Typ</th>
              <th className="py-2 pr-2">Bediener</th>
              <th className="py-2 pr-2">Soll</th>
              <th className="py-2 pr-2">Nachweise</th>
              <th className="py-2">Status</th>
            </tr>
          </thead>
          <tbody>
            {sichtbare.map((ressource) => {
              const abgelaufen = zaehleAbgelaufene(ressource.qualifikationen);
              return (
                <tr
                  key={ressource.id}
                  data-testid={`ressource-zeile-${ressource.id}`}
                  onClick={() => onAuswahl(ressource.id)}
                  className={`cursor-pointer border-b border-ink-border/70 transition-colors duration-150 hover:bg-surface-sunken ${
                    ausgewaehlt === ressource.id ? 'bg-primary-50' : ''
                  }`}
                >
                  <td className="py-2 pr-2">
                    <div className="flex items-center gap-2">
                      <ResourceTypeIcon
                        typ={ressource.typ}
                        name={ressource.name}
                        kennzeichen={ressource.kennzeichen}
                        className="h-4 w-4 shrink-0 text-primary-ink"
                      />
                      <div>
                        <p className="font-medium text-ink" data-testid={`ressource-name-${ressource.id}`}>{ressource.name}</p>
                        {(ressource.kennzeichen || ressource.kategorie) && (
                          <p className="text-[11px] text-ink-muted">
                            {[ressource.kennzeichen, ressource.kategorie].filter(Boolean).join(' · ')}
                          </p>
                        )}
                      </div>
                    </div>
                  </td>
                  <td className="py-2 pr-2 text-ink-muted">{RESSOURCE_TYP_LABEL[ressource.typ]}</td>
                  <td className="py-2 pr-2 text-ink-muted">
                    {ressource.benoetigte_qualifikation ? (
                      <span className="rounded bg-amber-50 px-1 text-[11px] text-amber-800">
                        {ressource.benoetigte_qualifikation.code}
                      </span>
                    ) : '—'}
                  </td>
                  <td className="py-2 pr-2 text-ink-muted tabular-nums">
                    {ressource.tages_soll_stunden ?? 'Kalender'}
                  </td>
                  <td className="py-2 pr-2 text-ink-muted tabular-nums">
                    {ressource.qualifikationen.length}
                    {abgelaufen > 0 && (
                      <span className="ms-1 inline-flex items-center gap-0.5 text-[11px] text-red-700">
                        <AlertTriangle className="h-3 w-3" aria-hidden="true" /> {abgelaufen} abgelaufen
                      </span>
                    )}
                  </td>
                  <td className="py-2">
                    {ressource.ist_aktiv ? (
                      <span className="text-[11px] text-green-700">aktiv</span>
                    ) : (
                      <span className="text-[11px] text-ink-muted">inaktiv</span>
                    )}
                  </td>
                </tr>
              );
            })}
            {sichtbare.length === 0 && (
              <tr>
                <td colSpan={6} className="py-4 text-sm text-ink-muted">
                  Keine Ressourcen in dieser Auswahl. „Mitarbeiter übernehmen“ legt die Mitarbeiter an.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
