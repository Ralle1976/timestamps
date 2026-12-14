/**
 * Ressourcen-Stammdaten: Tabelle, Neuanlage (Maschine/Extern) und
 * Mitarbeiter-Abgleich (MS 9).
 */

import React, { useState } from 'react';
import { AlertTriangle, Plus, Users } from 'lucide-react';
import { Button } from '../common';
import { ResourceTypeIcon } from '../planungstafel/ResourceIcons';
import type { PlanQualifikation, Ressource, RessourceTyp, Arbeitstag } from '../../types';
import { createRessource, getErrorMessage, syncMitarbeiter } from '../../services';
import { getActiveTeams } from '../../services/teamService';
import {
  ARBEITSTAGE,
  ARBEITSTAG_LABEL,
  parseDezimal,
  RESSOURCE_TYP_LABEL,
  zaehleAbgelaufene,
} from '../../utils';

export interface RessourcenTabelleProps {
  ressourcen: Ressource[];
  qualifikationen: PlanQualifikation[];
  ausgewaehlt: string | null;
  onAuswahl: (ressourceId: string) => void;
  onGeaendert: () => void;
  onFehler: (meldung: string | null) => void;
}

export const RessourcenTabelle: React.FC<RessourcenTabelleProps> = ({
  ressourcen,
  qualifikationen,
  ausgewaehlt,
  onAuswahl,
  onGeaendert,
  onFehler,
}) => {
  const [neuTyp, setNeuTyp] = useState<RessourceTyp | null>(null);
  const [name, setName] = useState('');
  const [kennzeichen, setKennzeichen] = useState('');
  const [qualifikationId, setQualifikationId] = useState('');
  const [tagesSoll, setTagesSoll] = useState('');
  const [arbeitstage, setArbeitstage] = useState<Arbeitstag[]>([]);
  const [kolonneId, setKolonneId] = useState('');
  const [kolonnen, setKolonnen] = useState<{ id: string; name: string }[]>([]);
  const [arbeitet, setArbeitet] = useState(false);

  const neueOeffnen = async (typ: RessourceTyp) => {
    setNeuTyp(typ);
    setName('');
    setKennzeichen('');
    setQualifikationId('');
    setTagesSoll('');
    setArbeitstage([]);
    onFehler(null);
    try {
      const teams = await getActiveTeams();
      setKolonnen(teams.map((team) => ({ id: team.id, name: team.name })));
    } catch {
      setKolonnen([]);
    }
  };

  const anlegen = async () => {
    if (!neuTyp) return;
    if (!name.trim()) {
      onFehler('Bitte einen Namen angeben.');
      return;
    }
    const soll = tagesSoll.trim() ? parseDezimal(tagesSoll) : null;
    if (tagesSoll.trim() && soll === null) {
      onFehler('Tages-Soll-Stunden bitte mit höchstens zwei Nachkommastellen angeben.');
      return;
    }
    setArbeitet(true);
    onFehler(null);
    try {
      await createRessource({
        typ: neuTyp,
        name: name.trim(),
        kennzeichen: neuTyp === 'maschine' ? kennzeichen.trim() || null : null,
        benoetigte_qualifikation_id: neuTyp === 'maschine' ? qualifikationId || null : null,
        kolonne_id: kolonneId || null,
        tages_soll_stunden: soll,
        arbeitstage: arbeitstage.length > 0 ? arbeitstage : null,
      });
      setNeuTyp(null);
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

  const EINGABE = 'min-h-[36px] rounded-md border border-ink-border px-2 text-sm';

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-1.5">
        <Button size="sm" variant="secondary" onClick={() => void sync()} isLoading={arbeitet}>
          <Users className="mr-1 h-4 w-4" aria-hidden="true" /> Mitarbeiter übernehmen
        </Button>
        <Button size="sm" variant="secondary" onClick={() => void neueOeffnen('maschine')}>
          <Plus className="mr-1 h-4 w-4" aria-hidden="true" /> Maschine
        </Button>
        <Button size="sm" variant="secondary" onClick={() => void neueOeffnen('extern')}>
          <Plus className="mr-1 h-4 w-4" aria-hidden="true" /> Externer
        </Button>
      </div>

      {neuTyp && (
        <div className="rounded-md border border-primary-200 bg-primary-50 p-2">
          <p className="text-xs font-semibold text-primary-900">Neue {RESSOURCE_TYP_LABEL[neuTyp]}-Ressource</p>
          <div className="mt-1 flex flex-wrap items-end gap-1.5">
            <label>
              <span className="block text-[11px] text-ink-muted">Name</span>
              <input value={name} onChange={(event) => setName(event.target.value)} className={EINGABE} />
            </label>
            {neuTyp === 'maschine' && (
              <>
                <label>
                  <span className="block text-[11px] text-ink-muted">Kennzeichen</span>
                  <input value={kennzeichen} onChange={(event) => setKennzeichen(event.target.value)} className={EINGABE} />
                </label>
                <label>
                  <span className="block text-[11px] text-ink-muted">Pflicht-Qualifikation</span>
                  <select value={qualifikationId} onChange={(event) => setQualifikationId(event.target.value)} className={`${EINGABE} bg-surface`}>
                    <option value="">Keine</option>
                    {qualifikationen.map((qualifikation) => (
                      <option key={qualifikation.id} value={qualifikation.id}>{qualifikation.code}</option>
                    ))}
                  </select>
                </label>
              </>
            )}
            <label>
              <span className="block text-[11px] text-ink-muted">Tages-Soll</span>
              <input value={tagesSoll} onChange={(event) => setTagesSoll(event.target.value)} className={`${EINGABE} w-20 tabular-nums`} />
            </label>
            <label>
              <span className="block text-[11px] text-ink-muted">Kolonne</span>
              <select value={kolonneId} onChange={(event) => setKolonneId(event.target.value)} className={`${EINGABE} bg-surface`}>
                <option value="">Keine</option>
                {kolonnen.map((kolonne) => (
                  <option key={kolonne.id} value={kolonne.id}>{kolonne.name}</option>
                ))}
              </select>
            </label>
          </div>
          <div className="mt-1 flex flex-wrap gap-1">
            {ARBEITSTAGE.map((tag: Arbeitstag) => (
              <label key={tag} className="inline-flex items-center gap-1 rounded border border-primary-200 bg-surface px-1.5 py-0.5 text-[11px]">
                <input
                  type="checkbox"
                  checked={arbeitstage.includes(tag)}
                  onChange={(event) =>
                    setArbeitstage((alt) =>
                      event.target.checked ? [...alt, tag] : alt.filter((wert) => wert !== tag)
                    )
                  }
                  className="h-3 w-3 rounded border-ink-border text-primary-600"
                />
                {ARBEITSTAG_LABEL[tag]}
              </label>
            ))}
          </div>
          <div className="mt-1.5 flex gap-1.5">
            <Button size="sm" variant="primary" onClick={() => void anlegen()} isLoading={arbeitet}>Anlegen</Button>
            <Button size="sm" variant="ghost" onClick={() => setNeuTyp(null)}>Abbrechen</Button>
          </div>
        </div>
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
            {ressourcen.map((ressource) => {
              const abgelaufen = zaehleAbgelaufene(ressource.qualifikationen);
              return (
                <tr
                  key={ressource.id}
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
                        className="h-4 w-4 shrink-0 text-primary-600"
                      />
                      <div>
                        <p className="font-medium text-ink">{ressource.name}</p>
                        {ressource.kennzeichen && <p className="text-[11px] text-ink-muted">{ressource.kennzeichen}</p>}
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
                      <span className="ml-1 inline-flex items-center gap-0.5 text-[11px] text-red-700">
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
            {ressourcen.length === 0 && (
              <tr>
                <td colSpan={6} className="py-4 text-sm text-ink-muted">
                  Keine Ressourcen. „Mitarbeiter übernehmen“ legt die Mitarbeiter an.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
