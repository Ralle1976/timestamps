/**
 * RessourceAnlegenForm: Neuanlage einer Ressource (Fahrzeug/Maschine/
 * Extern) mit Typwahl am Anfang. Für Mitarbeiter erklärt das Formular,
 * dass diese aus dem Mitarbeiterstamm übernommen werden (Sync-Aktion).
 */

import React, { useState } from 'react';
import { Users } from 'lucide-react';
import { Button } from '../common';
import type { Arbeitstag, PlanQualifikation, RessourceTyp } from '../../types';
import { ARBEITSTAGE, ARBEITSTAG_LABEL, RESSOURCE_TYP_LABEL } from '../../utils';

const EINGABE = 'min-h-[36px] rounded-md border border-ink-border px-2 text-sm';

export interface RessourceAnlegenWerte {
  typ: Exclude<RessourceTyp, 'mitarbeiter'>;
  name: string;
  kennzeichen: string;
  kategorie: string;
  benoetigteQualifikationId: string;
  tagesSoll: string;
  arbeitstage: Arbeitstag[];
  kolonneId: string;
}

interface Props {
  qualifikationen: PlanQualifikation[];
  kolonnen: { id: string; name: string }[];
  arbeitet: boolean;
  onAnlegen: (werte: RessourceAnlegenWerte) => void;
  onAbbrechen: () => void;
  onMitarbeiterSync: () => void;
}

const WAHLBARE_TYPEN: Exclude<RessourceTyp, 'mitarbeiter'>[] = ['fahrzeug', 'maschine', 'extern'];

export const RessourceAnlegenForm: React.FC<Props> = ({
  qualifikationen,
  kolonnen,
  arbeitet,
  onAnlegen,
  onAbbrechen,
  onMitarbeiterSync,
}) => {
  const [typ, setTyp] = useState<RessourceTyp>('fahrzeug');
  const [name, setName] = useState('');
  const [kennzeichen, setKennzeichen] = useState('');
  const [kategorie, setKategorie] = useState('');
  const [qualifikationId, setQualifikationId] = useState('');
  const [tagesSoll, setTagesSoll] = useState('');
  const [arbeitstage, setArbeitstage] = useState<Arbeitstag[]>([]);
  const [kolonneId, setKolonneId] = useState('');

  const mitKennzeichen = typ === 'fahrzeug' || typ === 'maschine';

  return (
    <div className="rounded-md border border-primary-200 bg-primary-50 p-2">
      <div
        role="radiogroup"
        aria-label="Ressourcentyp"
        data-testid="ressource-form-typ"
        className="inline-flex overflow-hidden rounded-md border border-ink-strong bg-surface"
      >
        {(['mitarbeiter', ...WAHLBARE_TYPEN] as RessourceTyp[]).map((wert) => (
          <button
            key={wert}
            type="button"
            role="radio"
            aria-checked={typ === wert}
            data-testid={`ressource-form-typ-${wert}`}
            onClick={() => setTyp(wert)}
            className={
              typ === wert
                ? 'min-h-[36px] bg-primary-600 px-2.5 py-1 text-xs font-semibold text-primary-contrast'
                : 'min-h-[36px] bg-surface px-2.5 py-1 text-xs font-medium text-ink hover:bg-surface-sunken'
            }
          >
            {RESSOURCE_TYP_LABEL[wert]}
          </button>
        ))}
      </div>

      {typ === 'mitarbeiter' ? (
        <div className="mt-2 space-y-1.5 text-sm text-ink">
          <p className="text-xs font-semibold text-primary-ink">Mitarbeiter-Ressourcen</p>
          <p className="text-xs text-ink-muted">
            Mitarbeiter werden aus dem Mitarbeiterstamm übernommen — je Mitarbeiter ohne Ressource
            legt die Synchronisation eine an. Eine manuelle Neuanlage ist nicht nötig.
          </p>
          <Button size="sm" variant="secondary" onClick={onMitarbeiterSync} isLoading={arbeitet}>
            <Users className="mr-1 h-4 w-4" aria-hidden="true" /> Mitarbeiter übernehmen
          </Button>
        </div>
      ) : (
        <>
          <div className="mt-2 flex flex-wrap items-end gap-1.5">
            <label>
              <span className="block text-[11px] text-ink-muted">Name</span>
              <input
                value={name}
                onChange={(event) => setName(event.target.value)}
                className={EINGABE}
                data-testid="ressource-form-name"
              />
            </label>
            {mitKennzeichen && (
              <label>
                <span className="block text-[11px] text-ink-muted">Kennzeichen</span>
                <input
                  value={kennzeichen}
                  onChange={(event) => setKennzeichen(event.target.value)}
                  className={EINGABE}
                  data-testid="ressource-form-kennzeichen"
                />
              </label>
            )}
            {typ === 'fahrzeug' && (
              <label>
                <span className="block text-[11px] text-ink-muted">Kategorie</span>
                <input
                  value={kategorie}
                  onChange={(event) => setKategorie(event.target.value)}
                  className={EINGABE}
                  data-testid="ressource-form-kategorie"
                  list="ressource-form-kategorien"
                />
                <datalist id="ressource-form-kategorien">
                  {['Transportfahrzeug', 'Kipper', 'Pritschenwagen', 'Kran', 'Bus', 'Anhänger'].map((k) => (
                    <option key={k} value={k} />
                  ))}
                </datalist>
              </label>
            )}
            {typ === 'maschine' && (
              <label>
                <span className="block text-[11px] text-ink-muted">Pflicht-Qualifikation</span>
                <select
                  value={qualifikationId}
                  onChange={(event) => setQualifikationId(event.target.value)}
                  className={`${EINGABE} bg-surface`}
                  data-testid="ressource-form-qualifikation"
                >
                  <option value="">Keine</option>
                  {qualifikationen.map((qualifikation) => (
                    <option key={qualifikation.id} value={qualifikation.id}>{qualifikation.code}</option>
                  ))}
                </select>
              </label>
            )}
            <label>
              <span className="block text-[11px] text-ink-muted">Tages-Soll</span>
              <input
                value={tagesSoll}
                onChange={(event) => setTagesSoll(event.target.value)}
                className={`${EINGABE} w-20 tabular-nums`}
              />
            </label>
            <label>
              <span className="block text-[11px] text-ink-muted">Kolonne</span>
              <select
                value={kolonneId}
                onChange={(event) => setKolonneId(event.target.value)}
                className={`${EINGABE} bg-surface`}
              >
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
        </>
      )}

      <div className="mt-1.5 flex gap-1.5">
        {typ !== 'mitarbeiter' && (
          <Button
            size="sm"
            variant="primary"
            data-testid="ressource-form-anlegen"
            onClick={() =>
              onAnlegen({
                typ: typ as Exclude<RessourceTyp, 'mitarbeiter'>,
                name: name.trim(),
                kennzeichen: kennzeichen.trim(),
                kategorie: kategorie.trim(),
                benoetigteQualifikationId: qualifikationId,
                tagesSoll,
                arbeitstage,
                kolonneId,
              })
            }
          >
            Anlegen
          </Button>
        )}
        <Button size="sm" variant="ghost" onClick={onAbbrechen}>Abbrechen</Button>
      </div>
    </div>
  );
};
