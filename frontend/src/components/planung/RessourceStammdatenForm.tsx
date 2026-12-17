/**
 * Ressourcen-Stammdaten: Bearbeiten von Name, Kennzeichen, Bedienpflicht,
 * Arbeitstagen, Tages-Soll und Aktivstatus (MS 9).
 */

import React, { useEffect, useState } from 'react';
import { Button } from '../common';
import type { Arbeitstag, PlanQualifikation, RessourceDetail } from '../../types';
import { getErrorMessage, patchRessource } from '../../services';
import {
  ARBEITSTAGE,
  ARBEITSTAG_LABEL,
  pruefeStammdaten,
  stammdatenAenderungen,
  stammdatenForm,
  type StammdatenForm,
} from '../../utils';

const EINGABE =
  'mt-1 min-h-[44px] w-full rounded-md border border-ink-border px-3 text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-100';

export interface RessourceStammdatenFormProps {
  detail: RessourceDetail;
  qualifikationen: PlanQualifikation[];
  onGeaendert: () => void;
  onFehler: (meldung: string | null) => void;
}

export const RessourceStammdatenForm: React.FC<RessourceStammdatenFormProps> = ({
  detail,
  qualifikationen,
  onGeaendert,
  onFehler,
}) => {
  const [form, setForm] = useState<StammdatenForm>(() => stammdatenForm(detail));
  const [speichert, setSpeichert] = useState(false);

  useEffect(() => setForm(stammdatenForm(detail)), [detail]);

  const setzen = <K extends keyof StammdatenForm>(feld: K, wert: StammdatenForm[K]) =>
    setForm((alt) => ({ ...alt, [feld]: wert }));

  const speichern = async () => {
    const fehler = pruefeStammdaten(detail.typ, form);
    if (fehler) {
      onFehler(fehler);
      return;
    }
    const aenderungen = stammdatenAenderungen(detail, form);
    if (!aenderungen) {
      onFehler(null);
      return;
    }
    setSpeichert(true);
    onFehler(null);
    try {
      await patchRessource(detail.id, aenderungen);
      onGeaendert();
    } catch (error) {
      onFehler(getErrorMessage(error));
    } finally {
      setSpeichert(false);
    }
  };

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {detail.typ !== 'mitarbeiter' && (
          <label>
            <span className="text-xs font-medium text-ink">Name</span>
            <input value={form.name} onChange={(event) => setzen('name', event.target.value)} className={EINGABE} />
          </label>
        )}
        {(detail.typ === 'maschine' || detail.typ === 'fahrzeug') && (
          <label>
            <span className="text-xs font-medium text-ink">
              {detail.typ === 'maschine' ? 'Kennzeichen / Inventar' : 'Kennzeichen'}
            </span>
            <input value={form.kennzeichen} onChange={(event) => setzen('kennzeichen', event.target.value)} className={EINGABE} />
          </label>
        )}
        {detail.typ === 'fahrzeug' && (
          <label>
            <span className="text-xs font-medium text-ink">Kategorie</span>
            <input value={form.kategorie} onChange={(event) => setzen('kategorie', event.target.value)} className={EINGABE} />
          </label>
        )}
        {detail.typ === 'maschine' && (
          <label>
            <span className="text-xs font-medium text-ink">Pflicht-Qualifikation (Bediener)</span>
            <select
              value={form.benoetigteQualifikationId}
              onChange={(event) => setzen('benoetigteQualifikationId', event.target.value)}
              className={`${EINGABE} bg-surface px-2`}
            >
              <option value="">Keine Bedienpflicht</option>
              {qualifikationen.filter((qualifikation) => qualifikation.ist_aktiv).map((qualifikation) => (
                <option key={qualifikation.id} value={qualifikation.id}>
                  {qualifikation.code} — {qualifikation.bezeichnung}
                </option>
              ))}
            </select>
          </label>
        )}
        <label>
          <span className="text-xs font-medium text-ink">Tages-Soll-Stunden</span>
          <input
            value={form.tagesSollStunden}
            onChange={(event) => setzen('tagesSollStunden', event.target.value)}
            placeholder="Mandantenkalender"
            className={`${EINGABE} tabular-nums`}
          />
        </label>
      </div>

      <div>
        <p className="text-xs font-medium text-ink">Arbeitstage (leer = Mandantenkalender)</p>
        <div className="mt-1 flex flex-wrap gap-1">
          {ARBEITSTAGE.map((tag: Arbeitstag) => (
            <label key={tag} className="inline-flex items-center gap-1 rounded-md border border-ink-border px-2 py-1 text-xs text-ink">
              <input
                type="checkbox"
                checked={form.arbeitstage.includes(tag)}
                onChange={(event) =>
                  setzen(
                    'arbeitstage',
                    event.target.checked
                      ? [...form.arbeitstage, tag]
                      : form.arbeitstage.filter((wert) => wert !== tag)
                  )
                }
                className="h-3.5 w-3.5 rounded border-ink-border text-primary-600"
              />
              {ARBEITSTAG_LABEL[tag]}
            </label>
          ))}
        </div>
      </div>

      <div className="flex items-center justify-between gap-2">
        <label className="flex items-center gap-2 text-sm text-ink">
          <input
            type="checkbox"
            checked={form.istAktiv}
            onChange={(event) => setzen('istAktiv', event.target.checked)}
            className="h-4 w-4 rounded border-ink-border text-primary-600"
          />
          Ressource aktiv (deaktivieren statt löschen)
        </label>
        <Button size="sm" variant="primary" onClick={() => void speichern()} isLoading={speichert}>
          Stammdaten speichern
        </Button>
      </div>
    </div>
  );
};
