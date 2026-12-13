/**
 * Ressourcen-Details: zeitlich gültige Stundensätze und Sperrzeiten (MS 9).
 * Preise und Wartung/TÜV/Abwesenheit; Abwesenheiten tragen keinen Grund.
 */

import React, { useState } from 'react';
import { Trash2 } from 'lucide-react';
import { Button } from '../common';
import type { RessourceDetail, SperrzeitTyp } from '../../types';
import {
  addRessourceSperrzeit,
  addRessourceStundensatz,
  getErrorMessage,
  removeRessourceSperrzeit,
  removeRessourceStundensatz,
} from '../../services';
import {
  formatDate,
  formatEuro,
  GUELTIGKEIT_LABEL,
  parseDezimal,
  satzGueltigkeit,
  SPERRZEIT_TYP_LABEL,
  zeitraumText,
} from '../../utils';

export interface RessourceSaetzePanelProps {
  detail: RessourceDetail;
  onGeaendert: () => void;
  onFehler: (meldung: string | null) => void;
}

export const RessourceSaetzePanel: React.FC<RessourceSaetzePanelProps> = ({
  detail,
  onGeaendert,
  onFehler,
}) => {
  const [satz, setSatz] = useState('');
  const [satzVon, setSatzVon] = useState('');
  const [satzBis, setSatzBis] = useState('');
  const [sperrTyp, setSperrTyp] = useState<SperrzeitTyp>('wartung');
  const [sperrVon, setSperrVon] = useState('');
  const [sperrBis, setSperrBis] = useState('');
  const [bezeichnung, setBezeichnung] = useState('');
  const [arbeitet, setArbeitet] = useState(false);

  const satzHinzufuegen = async () => {
    const wert = parseDezimal(satz);
    if (wert === null || !satzVon) {
      onFehler('Bitte Satz und Gültigkeitsbeginn angeben.');
      return;
    }
    setArbeitet(true);
    onFehler(null);
    try {
      await addRessourceStundensatz(detail.id, {
        satz_eur: wert,
        gueltig_von: satzVon,
        gueltig_bis: satzBis || null,
      });
      setSatz('');
      setSatzVon('');
      setSatzBis('');
      onGeaendert();
    } catch (error) {
      onFehler(getErrorMessage(error));
    } finally {
      setArbeitet(false);
    }
  };

  const sperrzeitHinzufuegen = async () => {
    if (!sperrVon || !sperrBis) {
      onFehler('Bitte Von- und Bis-Datum der Sperrzeit angeben.');
      return;
    }
    if (sperrTyp === 'abwesenheit' && bezeichnung.trim()) {
      onFehler('Abwesenheiten tragen keine Bezeichnung (Art. 9 DSGVO).');
      return;
    }
    setArbeitet(true);
    onFehler(null);
    try {
      await addRessourceSperrzeit(detail.id, {
        typ: sperrTyp,
        von: sperrVon,
        bis: sperrBis,
        bezeichnung: sperrTyp === 'abwesenheit' ? null : bezeichnung.trim() || null,
      });
      setSperrVon('');
      setSperrBis('');
      setBezeichnung('');
      onGeaendert();
    } catch (error) {
      onFehler(getErrorMessage(error));
    } finally {
      setArbeitet(false);
    }
  };

  return (
    <div className="space-y-4">
      <section>
        <h4 className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Stundensätze</h4>
        <ul className="divide-y divide-gray-100">
          {detail.stundensaetze.map((eintrag) => (
            <li key={eintrag.id} className="flex items-center justify-between gap-2 py-1.5 text-sm">
              <div>
                <p className="font-medium text-ink tabular-nums">{formatEuro(eintrag.satz_eur)}</p>
                <p className="text-[11px] text-ink-muted tabular-nums">
                  {formatDate(eintrag.gueltig_von)} – {eintrag.gueltig_bis ? formatDate(eintrag.gueltig_bis) : 'offen'}
                  {' · '}
                  {GUELTIGKEIT_LABEL[satzGueltigkeit(eintrag)]}
                </p>
              </div>
              <button
                type="button"
                aria-label="Stundensatz entfernen"
                onClick={() =>
                  void removeRessourceStundensatz(detail.id, eintrag.id)
                    .then(onGeaendert)
                    .catch((error) => onFehler(getErrorMessage(error)))
                }
                className="rounded-md p-1.5 text-ink-muted hover:bg-red-50 hover:text-red-700"
              >
                <Trash2 className="h-4 w-4" aria-hidden="true" />
              </button>
            </li>
          ))}
          {detail.stundensaetze.length === 0 && <li className="py-1.5 text-sm text-ink-muted">Kein Satz hinterlegt.</li>}
        </ul>
        <div className="mt-1 flex flex-wrap items-end gap-1.5">
          <label>
            <span className="text-[11px] text-ink-muted">EUR/Std.</span>
            <input value={satz} onChange={(event) => setSatz(event.target.value)} placeholder="12,50" className="mt-0.5 min-h-[36px] w-24 rounded-md border border-ink-border px-2 text-sm tabular-nums" />
          </label>
          <label>
            <span className="text-[11px] text-ink-muted">von</span>
            <input type="date" value={satzVon} onChange={(event) => setSatzVon(event.target.value)} className="mt-0.5 min-h-[36px] rounded-md border border-ink-border px-2 text-sm tabular-nums" />
          </label>
          <label>
            <span className="text-[11px] text-ink-muted">bis</span>
            <input type="date" value={satzBis} onChange={(event) => setSatzBis(event.target.value)} className="mt-0.5 min-h-[36px] rounded-md border border-ink-border px-2 text-sm tabular-nums" />
          </label>
          <Button size="sm" variant="secondary" onClick={() => void satzHinzufuegen()} isLoading={arbeitet}>
            Satz anlegen
          </Button>
        </div>
      </section>

      <section>
        <h4 className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Sperrzeiten</h4>
        <ul className="divide-y divide-gray-100">
          {detail.sperrzeiten.map((eintrag) => (
            <li key={eintrag.id} className="flex items-center justify-between gap-2 py-1.5 text-sm">
              <div>
                <p className="text-ink">
                  {SPERRZEIT_TYP_LABEL[eintrag.typ]}
                  {eintrag.bezeichnung && ` · ${eintrag.bezeichnung}`}
                </p>
                <p className="text-[11px] text-ink-muted tabular-nums">{zeitraumText(eintrag.von, eintrag.bis)}</p>
              </div>
              <button
                type="button"
                aria-label="Sperrzeit entfernen"
                onClick={() =>
                  void removeRessourceSperrzeit(detail.id, eintrag.id)
                    .then(onGeaendert)
                    .catch((error) => onFehler(getErrorMessage(error)))
                }
                className="rounded-md p-1.5 text-ink-muted hover:bg-red-50 hover:text-red-700"
              >
                <Trash2 className="h-4 w-4" aria-hidden="true" />
              </button>
            </li>
          ))}
          {detail.sperrzeiten.length === 0 && <li className="py-1.5 text-sm text-ink-muted">Keine Sperrzeit.</li>}
        </ul>
        <div className="mt-1 flex flex-wrap items-end gap-1.5">
          <label>
            <span className="text-[11px] text-ink-muted">Art</span>
            <select value={sperrTyp} onChange={(event) => setSperrTyp(event.target.value as SperrzeitTyp)} className="mt-0.5 min-h-[36px] rounded-md border border-ink-border bg-surface px-2 text-sm">
              <option value="wartung">Wartung</option>
              <option value="tuev_uvv">TÜV/UVV</option>
              <option value="abwesenheit">Abwesenheit</option>
              <option value="sonstiges">Sonstiges</option>
            </select>
          </label>
          <label>
            <span className="text-[11px] text-ink-muted">von</span>
            <input type="date" value={sperrVon} onChange={(event) => setSperrVon(event.target.value)} className="mt-0.5 min-h-[36px] rounded-md border border-ink-border px-2 text-sm tabular-nums" />
          </label>
          <label>
            <span className="text-[11px] text-ink-muted">bis</span>
            <input type="date" value={sperrBis} onChange={(event) => setSperrBis(event.target.value)} className="mt-0.5 min-h-[36px] rounded-md border border-ink-border px-2 text-sm tabular-nums" />
          </label>
          {sperrTyp !== 'abwesenheit' && (
            <label>
              <span className="text-[11px] text-ink-muted">Bezeichnung</span>
              <input value={bezeichnung} onChange={(event) => setBezeichnung(event.target.value)} className="mt-0.5 min-h-[36px] w-36 rounded-md border border-ink-border px-2 text-sm" />
            </label>
          )}
          <Button size="sm" variant="secondary" onClick={() => void sperrzeitHinzufuegen()} isLoading={arbeitet}>
            Sperren
          </Button>
        </div>
      </section>
    </div>
  );
};
