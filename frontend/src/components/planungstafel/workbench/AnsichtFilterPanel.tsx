/**
 * Filter und Ansichten (Planer 2.0): Board-Filter, Farbmodus, Feiertags-
 * Bundesland und gespeicherte Ansichten — eingeklappt, bis sie gebraucht
 * werden, damit die Tafel den Platz bekommt.
 */
import { useState } from 'react';
import { Filter, Trash2 } from 'lucide-react';
import type { Ansicht, BoardFilter, BoardOptionen } from '../../../services/planungstafelService';
import { Button, Input, Select } from '../../common';
import { BUNDESLAENDER, BUNDESLAND_LABEL, type Bundesland } from '../feiertage';
import { FARBMODI, type Farbmodus } from './farben';
import { KNOPF } from './Werkzeugleiste';

type TextFilter = 'abteilung' | 'kolonne_id' | 'qualifikation_id' | 'maschine_id' | 'auftrag_id' | 'status';
const FILTER: { key: TextFilter; label: string; optionen(o: BoardOptionen): { id: string; name: string }[] }[] = [
  { key: 'abteilung', label: 'Abteilung', optionen: (o) => o.abteilungen.map((a) => ({ id: a, name: a })) },
  { key: 'kolonne_id', label: 'Kolonne', optionen: (o) => o.kolonnen },
  { key: 'qualifikation_id', label: 'Qualifikation', optionen: (o) => o.qualifikationen },
  { key: 'maschine_id', label: 'Maschine', optionen: (o) => o.maschinen },
  { key: 'auftrag_id', label: 'Auftrag', optionen: (o) => o.auftraege },
];
// Abwesenheiten sind kein Einsatz-Status — sie zeigt die Fehlzeiten-Zeitachse (Legende).
const STATUS = ['geplant', 'bestaetigt', 'abgesagt'];
const FELD = 'flex flex-col gap-1 text-xs font-medium text-ink';
const TITEL = 'text-[11px] font-semibold uppercase tracking-wide text-ink-muted';

interface AnsichtProps {
  ansichten: Ansicht[];
  onLaden(a: Ansicht): void;
  onSpeichern(name: string): Promise<void>;
  onLoeschen(id: string): Promise<void>;
}

interface Props extends AnsichtProps {
  optionen: BoardOptionen;
  filter: BoardFilter;
  onFilter(f: BoardFilter): void;
  farbmodus: Farbmodus;
  onFarbmodus(m: Farbmodus): void;
  land: Bundesland;
  onLand(l: Bundesland): void;
}

export function FilterKnopf({ filter, offen, onToggle }: { filter: BoardFilter; offen: boolean; onToggle(): void }) {
  const aktiv = FILTER.filter((f) => filter[f.key]).length + (filter.nur_konflikte ? 1 : 0);
  return (
    <button
      type="button"
      aria-expanded={offen}
      onClick={onToggle}
      data-testid="planer-filter"
      className={`${KNOPF} ${offen ? 'border-primary-600' : ''} ${aktiv > 0 ? 'font-semibold text-primary-ink' : ''}`}
    >
      <Filter className="h-3.5 w-3.5" aria-hidden="true" />
      Filter &amp; Ansicht
      {aktiv > 0 && (
        <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-primary-600 px-1 text-[11px] text-primary-contrast">
          {aktiv}
        </span>
      )}
    </button>
  );
}

export default function AnsichtFilterPanel(p: Props) {
  const [name, setName] = useState('');
  const [gewaehlt, setGewaehlt] = useState('');
  const [meldung, setMeldung] = useState('');
  const set = (teil: BoardFilter) => p.onFilter({ ...p.filter, ...teil });
  const wahl = (key: TextFilter, wert: string) => set({ [key]: wert || undefined } as BoardFilter);

  async function ausfuehren(aktion: () => Promise<void>, ok: string) {
    setMeldung('');
    try {
      await aktion();
      setMeldung(ok);
    } catch (err) {
      setMeldung(err instanceof Error ? err.message : 'Nicht gespeichert');
    }
  }

  return (
    <div
      role="region"
      aria-label="Filter und Ansichten"
      data-testid="planer-filter-panel"
      className="grid gap-x-6 gap-y-4 rounded-lg border border-ink-border bg-surface px-4 py-3 sm:grid-cols-2 xl:grid-cols-3"
    >
      <fieldset className="min-w-0">
        <legend className={TITEL}>Filter</legend>
        <div className="mt-1.5 grid grid-cols-2 gap-2">
          {FILTER.map(({ key, label, optionen }) => (
            <label key={key} className={FELD}>
              <span>{label}</span>
              <Select value={p.filter[key] ?? ''} onChange={(e) => wahl(key, e.target.value)} aria-label={`Filter ${label}`}>
                <option value="">Alle</option>
                {optionen(p.optionen).map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
              </Select>
            </label>
          ))}
          <label className={FELD}>
            <span>Status</span>
            <Select value={p.filter.status ?? ''} onChange={(e) => wahl('status', e.target.value)} aria-label="Filter Status">
              <option value="">Alle Status</option>
              {STATUS.map((s) => <option key={s} value={s}>{s}</option>)}
            </Select>
          </label>
        </div>
        <label className="mt-2 flex min-h-[44px] items-center gap-2 text-xs font-medium text-ink">
          <input
            type="checkbox"
            checked={p.filter.nur_konflikte ?? false}
            onChange={(e) => set({ nur_konflikte: e.target.checked || undefined })}
            className="h-4 w-4 accent-primary-600"
          />
          Nur Ressourcen mit Konflikten
        </label>
        <Button variant="ghost" size="sm" onClick={() => p.onFilter({})} className="mt-1">
          Filter zurücksetzen
        </Button>
        <p className="mt-1.5 text-[11px] leading-snug text-ink-muted">
          Hinweis: „Auftrag“, „Maschine“ und „Status“ zeigen nur Ressourcen, die im Zeitraum bereits passende Einsätze haben.
        </p>
      </fieldset>

      <div className="min-w-0">
        <h3 className={TITEL}>Darstellung</h3>
        <div className="mt-1.5 grid gap-2">
          <label className={FELD}>
            <span>Farbe der Einsätze nach</span>
            <Select value={p.farbmodus} onChange={(e) => p.onFarbmodus(e.target.value as Farbmodus)} aria-label="Farbmodus">
              {FARBMODI.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
            </Select>
          </label>
          <label className={FELD}>
            <span>Feiertage für</span>
            <Select value={p.land} onChange={(e) => p.onLand(e.target.value as Bundesland)} aria-label="Bundesland der Feiertage">
              {BUNDESLAENDER.map((b) => <option key={b} value={b}>{BUNDESLAND_LABEL[b]}</option>)}
            </Select>
          </label>
        </div>
      </div>

      <Ansichten {...p} name={name} setName={setName} gewaehlt={gewaehlt} setGewaehlt={setGewaehlt} meldung={meldung} ausfuehren={ausfuehren} />
    </div>
  );
}

function Ansichten({
  ansichten, onLaden, onSpeichern, onLoeschen, name, setName, gewaehlt, setGewaehlt, meldung, ausfuehren,
}: AnsichtProps & {
  name: string; setName(n: string): void; gewaehlt: string; setGewaehlt(id: string): void;
  meldung: string; ausfuehren(a: () => Promise<void>, ok: string): Promise<void>;
}) {
  return (
    <div className="min-w-0">
      <h3 className={TITEL}>Gespeicherte Ansichten</h3>
      <div className="mt-1.5 grid gap-2">
        <Select
          value={gewaehlt}
          onChange={(e) => {
            setGewaehlt(e.target.value);
            const a = ansichten.find((x) => x.id === e.target.value);
            if (a) onLaden(a);
          }}
          aria-label="Gespeicherte Ansicht laden"
          data-testid="planer-ansicht-laden"
        >
          <option value="">Ansicht laden …</option>
          {ansichten.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
        </Select>
        <div className="flex items-center gap-2">
          <Input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Name für diese Ansicht"
            aria-label="Name der Ansicht"
            maxLength={80}
            className="min-w-0 flex-1"
          />
          <Button
            size="sm"
            variant="secondary"
            disabled={!name.trim()}
            onClick={() => ausfuehren(async () => {
              await onSpeichern(name.trim());
              setName('');
            }, 'Ansicht gespeichert')}
          >
            Speichern
          </Button>
          <button
            type="button"
            aria-label="Gewählte Ansicht löschen"
            title="Ansicht löschen"
            disabled={!gewaehlt}
            onClick={() => ausfuehren(async () => {
              await onLoeschen(gewaehlt);
              setGewaehlt('');
            }, 'Ansicht gelöscht')}
            className="flex h-11 w-11 items-center justify-center rounded-md border border-ink-strong text-ink-muted hover:bg-surface-sunken disabled:opacity-50"
          >
            <Trash2 className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        <p role="status" className="min-h-4 text-xs text-ink-muted">{meldung}</p>
      </div>
    </div>
  );
}
