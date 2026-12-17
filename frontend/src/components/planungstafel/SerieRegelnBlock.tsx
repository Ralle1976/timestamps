/**
 * SerieRegelnBlock (EinsatzDialog): Regeln des Serien-Drags —
 * Ausnahme-Checkboxen (Samstag/Sonntag/Feiertage), Feiertagsregel,
 * 1-Klick-Ersatzvorschlag und die clientseitige Konflikt-Vorschau.
 */
import type { ZeileOut } from '../../services/planungstafelService';
import type { FeiertagsRegel, SerieRegeln } from './serie';
import type { VorschauKonflikt } from './konfliktPreview';

interface Props {
  rVon: string;
  rBis: string;
  tage: string[];
  regeln: SerieRegeln;
  onRegeln: (regeln: SerieRegeln) => void;
  vorschau: VorschauKonflikt[];
  /** Zeile der Haupt-Ressource — ohne Zeile kein Ersatzvorschlag möglich. */
  vorschauZeile: ZeileOut | null;
  onErsatz: () => void;
}

export default function SerieRegelnBlock({
  rVon, rBis, tage, regeln, onRegeln, vorschau, vorschauZeile, onErsatz,
}: Props) {
  return (
    <div className="zr-schichtkante-akzent mt-3 rounded border border-ink-border bg-surface-sunken p-3 text-xs text-ink">
      <p className="mb-1 font-semibold">
        Serie: {rVon} – {rBis} ({tage.length} Tage werden geplant)
      </p>
      <div className="flex flex-wrap gap-3">
        <label className="flex items-center gap-1">
          <input type="checkbox" checked={regeln.samstag}
            onChange={(ev) => onRegeln({ ...regeln, samstag: ev.target.checked })} />
          Samstag planen
        </label>
        <label className="flex items-center gap-1">
          <input type="checkbox" checked={regeln.sonntag}
            onChange={(ev) => onRegeln({ ...regeln, sonntag: ev.target.checked })} />
          Sonntag planen
        </label>
        <label className="flex items-center gap-1">
          <input type="checkbox" checked={regeln.feiertageEinschliessen}
            onChange={(ev) => onRegeln({ ...regeln, feiertageEinschliessen: ev.target.checked })} />
          Feiertage einschließen
        </label>
      </div>
      <div className="mt-1 flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-1">
          Feiertagsregel:
          <select value={regeln.feiertagsRegel} className="rounded border border-ink-border px-1 py-0.5"
            onChange={(ev) => onRegeln({ ...regeln, feiertagsRegel: ev.target.value as FeiertagsRegel })}>
            <option value="auslassen">Auslassen</option>
            <option value="naechster_werktag">Nächster Werktag</option>
            <option value="trotzdem">Trotzdem planen</option>
          </select>
        </label>
        {vorschauZeile && (
          <button type="button" onClick={onErsatz}
            className="min-h-[44px] rounded border border-ink-strong bg-surface px-3 py-1.5 text-xs font-semibold text-primary-ink hover:bg-primary-50">
            1-Klick-Ersatzvorschlag
          </button>
        )}
      </div>
      {vorschau.length > 0 && (
        <ul className="mt-2 max-h-28 overflow-auto" aria-label="Konflikt-Vorschau">
          {vorschau.map((k, i) => (
            <li key={i} className={k.hart ? 'text-danger-600' : 'text-warning-600'}>
              {k.hart ? '⛔' : '⚠'} {k.regel}: {k.text}
            </li>
          ))}
        </ul>
      )}
      <p className="mt-1 text-[10px] text-ink-muted">
        Vorschau clientseitig — harte Prüfung beim Speichern serverseitig.
      </p>
    </div>
  );
}
