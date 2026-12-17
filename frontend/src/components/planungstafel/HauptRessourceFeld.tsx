/**
 * HauptRessourceFeld (EinsatzDialog): Wahl der Haupt-Ressource eines
 * Einsatzes — Typ (Mitarbeiter/Fahrzeug/Maschine) + Auswahl der Zeile,
 * bei Fahrzeug/Maschine mit Inline-Anlage direkt im Dialog. Die frisch
 * angelegte Ressource bleibt als Fallback-Option sichtbar, bis das
 * Board neu geladen ist.
 */
import { useMemo, useState } from 'react';
import type {
  HauptRessourceTyp, PlanerRessourceOut, ZeileOut,
} from '../../services/planungstafelService';
import { MachineIcon, VehicleIcon, WorkerIcon } from './ResourceIcons';
import { hauptRessourceId } from './hauptRessource';

const FIELD = 'min-h-[44px] w-full rounded border border-ink-strong bg-surface px-2.5 py-1.5 text-sm text-ink';
const LBL = 'block text-xs font-semibold text-ink-muted mb-0.5';

const TYP_OPTIONEN: Array<{ wert: HauptRessourceTyp; label: string; Icon: typeof WorkerIcon }> = [
  { wert: 'mitarbeiter', label: 'Mitarbeiter', Icon: WorkerIcon },
  { wert: 'fahrzeug', label: 'Fahrzeug', Icon: VehicleIcon },
  { wert: 'maschine', label: 'Maschine', Icon: MachineIcon },
];

const KATEGORIE_VORSCHLAEGE = [
  'Transportfahrzeug', 'Kipper', 'Pritschenwagen', 'Kran', 'Bus', 'Anhänger',
];

export interface RessourceAnlegenData {
  typ: 'fahrzeug' | 'maschine';
  name: string;
  kennzeichen?: string | null;
  kategorie?: string | null;
}

interface Props {
  typ: HauptRessourceTyp;
  onTyp: (typ: HauptRessourceTyp) => void;
  id: string;
  onId: (id: string) => void;
  mitarbeiterZeilen: ZeileOut[];
  ressourcenZeilen: ZeileOut[];
  neuRessource: PlanerRessourceOut | null;
  onAnlegen: (data: RessourceAnlegenData) => Promise<PlanerRessourceOut>;
}

export default function HauptRessourceFeld({
  typ, onTyp, id, onId, mitarbeiterZeilen, ressourcenZeilen, neuRessource, onAnlegen,
}: Props) {
  const [formOffen, setFormOffen] = useState(false);
  const [name, setName] = useState('');
  const [kennzeichen, setKennzeichen] = useState('');
  const [kategorie, setKategorie] = useState('');
  const [busy, setBusy] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  const istRessource = typ !== 'mitarbeiter';
  const liste = useMemo(
    () => (typ === 'mitarbeiter' ? mitarbeiterZeilen : ressourcenZeilen.filter((z) => z.ressource_typ === typ)),
    [typ, mitarbeiterZeilen, ressourcenZeilen],
  );
  // Leere Liste: Anlege-Formular bleibt solange offen (abgeleitet, kein Effekt)
  const formSichtbar = formOffen || (istRessource && liste.length === 0);

  const typLabel = typ === 'fahrzeug' ? 'Fahrzeug' : 'Maschine';

  const anlegen = async () => {
    if (typ === 'mitarbeiter') return;
    if (!name.trim()) {
      setFehler('Bitte einen Namen angeben.');
      return;
    }
    setBusy(true);
    setFehler(null);
    try {
      const res = await onAnlegen({
        typ,
        name: name.trim(),
        kennzeichen: kennzeichen.trim() || null,
        kategorie: typ === 'fahrzeug' ? kategorie.trim() || null : undefined,
      });
      onId(res.id);
      setFormOffen(false);
      setName('');
      setKennzeichen('');
      setKategorie('');
    } catch (err) {
      setFehler(err instanceof Error ? err.message : 'Anlegen fehlgeschlagen');
    } finally {
      setBusy(false);
    }
  };

  return (
    <fieldset>
      <legend className={LBL}>Haupt-Ressource</legend>
      <div
        role="radiogroup"
        aria-label="Ressourcentyp"
        data-testid="einsatz-haupttyp"
        className="mb-1.5 inline-flex overflow-hidden rounded-md border border-ink-strong bg-surface"
      >
        {TYP_OPTIONEN.map(({ wert, label, Icon }) => (
          <button
            key={wert}
            type="button"
            role="radio"
            aria-checked={typ === wert}
            data-testid={`einsatz-haupttyp-${wert}`}
            onClick={() => { onTyp(wert); onId(''); setFormOffen(false); }}
            className={
              typ === wert
                ? 'inline-flex min-h-[44px] items-center gap-1.5 bg-primary-600 px-3 py-1.5 text-xs font-semibold text-primary-contrast'
                : 'inline-flex min-h-[44px] items-center gap-1.5 bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken'
            }
          >
            <Icon className="h-3.5 w-3.5" aria-hidden="true" />
            {label}
          </button>
        ))}
      </div>
      <div className="flex flex-wrap items-start gap-2">
        <div className="min-w-[12rem] flex-1">
          <select
            className={FIELD}
            data-testid="einsatz-ressource"
            value={id}
            onChange={(ev) => onId(ev.target.value)}
          >
            <option value="">— keine —</option>
            {liste.map((z) => (
              <option key={z.zeile_id} value={hauptRessourceId(z)}>{z.name}</option>
            ))}
            {neuRessource && id === neuRessource.id && !liste.some((z) => z.zeile_id === neuRessource.id) && (
              <option value={neuRessource.id}>{neuRessource.name}</option>
            )}
          </select>
          {istRessource && liste.length === 0 && (
            <p className="mt-1 text-xs text-ink-muted">
              Noch keine {typLabel === 'Fahrzeug' ? 'Fahrzeuge' : 'Maschinen'} vorhanden — unten direkt anlegen.
            </p>
          )}
        </div>
        {istRessource && (
          <button
            type="button"
            data-testid="einsatz-ressource-neu"
            onClick={() => setFormOffen((offen) => !offen)}
            className="min-h-[44px] rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-semibold text-primary-ink hover:bg-primary-50"
          >
            + {typLabel} anlegen
          </button>
        )}
      </div>
      {istRessource && formSichtbar && (
        <div className="mt-2 rounded border border-ink-border bg-surface-sunken/60 p-2">
          <div className="grid grid-cols-2 gap-2">
            <label className="col-span-2 sm:col-span-1">
              <span className={LBL}>Name</span>
              <input
                className={FIELD}
                data-testid="einsatz-ressource-name"
                value={name}
                onChange={(ev) => setName(ev.target.value)}
                maxLength={200}
              />
            </label>
            <label className="col-span-2 sm:col-span-1">
              <span className={LBL}>Kennzeichen</span>
              <input
                className={FIELD}
                data-testid="einsatz-ressource-kennzeichen"
                value={kennzeichen}
                onChange={(ev) => setKennzeichen(ev.target.value)}
                maxLength={50}
              />
            </label>
            {typ === 'fahrzeug' && (
              <label className="col-span-2">
                <span className={LBL}>Kategorie</span>
                <input
                  className={FIELD}
                  data-testid="einsatz-ressource-kategorie"
                  value={kategorie}
                  onChange={(ev) => setKategorie(ev.target.value)}
                  list="einsatz-ressource-kategorien"
                  maxLength={100}
                />
                <datalist id="einsatz-ressource-kategorien">
                  {KATEGORIE_VORSCHLAEGE.map((k) => <option key={k} value={k} />)}
                </datalist>
              </label>
            )}
          </div>
          {fehler && <p role="alert" className="mt-1 text-xs text-danger-600">{fehler}</p>}
          <button
            type="button"
            data-testid="einsatz-ressource-anlegen"
            disabled={busy}
            onClick={() => void anlegen()}
            className="mt-2 min-h-[44px] rounded-md bg-primary-600 px-4 py-2 text-xs font-semibold text-primary-contrast hover:bg-primary-700 disabled:opacity-40"
          >
            Anlegen
          </button>
        </div>
      )}
    </fieldset>
  );
}
