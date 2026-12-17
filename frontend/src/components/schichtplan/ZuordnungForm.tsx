/**
 * ZuordnungForm
 * Override-Zuordnung (manuell/Ausnahme) anlegen. Zeigt die Guard-Ergebnisse
 * der Antwort und fängt den 422-Guard-Block ab (HARD-Befunde + force-Hinweis).
 */

import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import type { AxiosError } from 'axios';
import {
  createZuordnung,
  type GuardDetailResponse,
  type GuardErgebnis,
  type SchichtDefinition,
} from '../../services/schichtplanService';
import { GuardList } from './GuardList';

interface ZuordnungFormProps {
  mitarbeiter: { id: string; name: string }[];
  mitarbeiterOhneKolonne?: { id: string; name: string }[];
  definitionen: SchichtDefinition[];
  defaultDatum: string;
  onSaved: () => void;
  isAdmin: boolean;
}

export const ZuordnungForm: React.FC<ZuordnungFormProps> = ({
  mitarbeiter,
  mitarbeiterOhneKolonne = [],
  definitionen,
  defaultDatum,
  onSaved,
  isAdmin,
}) => {
  const [userId, setUserId] = useState('');
  const [datum, setDatum] = useState(defaultDatum);
  const [definitionId, setDefinitionId] = useState('');
  const [typ, setTyp] = useState<'manuell' | 'ausnahme'>('manuell');
  const [grund, setGrund] = useState('');
  const [force, setForce] = useState(false);
  const [guards, setGuards] = useState<GuardErgebnis[]>([]);
  const [meldung, setMeldung] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    setGuards([]);
    setMeldung('');
    try {
      const result = await createZuordnung({
        user_id: userId,
        datum,
        schicht_definition_id: typ === 'ausnahme' ? null : definitionId,
        typ,
        grund: grund || null,
        force: force && isAdmin,
      });
      setGuards(result.guards ?? []);
      setMeldung('Zuordnung gespeichert.');
      onSaved();
    } catch (err) {
      const axiosErr = err as AxiosError<GuardDetailResponse>;
      const detail = axiosErr.response?.data;
      if (axiosErr.response?.status === 422 && detail?.guards) {
        setGuards(detail.guards);
        setMeldung('');
        setError(
          detail.meldung +
            (isAdmin ? ' — Mit „trotzdem zuordnen" (force) kann ein Admin freigeben (wird auditiert).' : ''),
        );
      } else {
        setError(detail ? String(detail) : 'Speichern fehlgeschlagen.');
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3 rounded-lg border border-ink-border p-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="text-sm">
          <span className="mb-1 block font-medium text-ink">Mitarbeiter</span>
          <select
            value={userId}
            onChange={(e) => setUserId(e.target.value)}
            required
            className="w-full rounded-lg border border-ink-border px-3 py-2"
          >
            <option value="" disabled>Bitte wählen…</option>
            {mitarbeiter.map((m) => (
              <option key={m.id} value={m.id}>{m.name}</option>
            ))}
          </select>
          {mitarbeiterOhneKolonne.length > 0 && (
            <span className="mt-1 block text-xs text-ink-muted">
              {mitarbeiterOhneKolonne.length} Mitarbeiter ohne Kolonne fehlen hier —{' '}
              <Link to="/teams" className="font-semibold text-primary-ink underline">
                unter /teams einer Kolonne zuordnen
              </Link>
              .
            </span>
          )}
        </label>
        <label className="text-sm">
          <span className="mb-1 block font-medium text-ink">Datum</span>
          <input
            type="date"
            value={datum}
            onChange={(e) => setDatum(e.target.value)}
            required
            className="w-full rounded-lg border border-ink-border px-3 py-2"
          />
        </label>
        <label className="text-sm">
          <span className="mb-1 block font-medium text-ink">Schicht</span>
          <select
            value={typ === 'ausnahme' ? '' : definitionId}
            onChange={(e) => setDefinitionId(e.target.value)}
            disabled={typ === 'ausnahme'}
            required={typ !== 'ausnahme'}
            className="w-full rounded-lg border border-ink-border px-3 py-2 disabled:bg-surface-sunken"
          >
            <option value="" disabled>Bitte wählen…</option>
            {definitionen.filter((d) => d.ist_aktiv).map((d) => (
              <option key={d.id} value={d.id}>
                {d.code} — {d.name} ({d.start_zeit.slice(0, 5)}–{d.ende_zeit.slice(0, 5)})
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          <span className="mb-1 block font-medium text-ink">Typ</span>
          <select
            value={typ}
            onChange={(e) => setTyp(e.target.value as 'manuell' | 'ausnahme')}
            className="w-full rounded-lg border border-ink-border px-3 py-2"
          >
            <option value="manuell">Manuell</option>
            <option value="ausnahme">Ausnahme (bewusst frei)</option>
          </select>
        </label>
      </div>
      <label className="block text-sm">
        <span className="mb-1 block font-medium text-ink">Grund (optional)</span>
        <input
          type="text"
          value={grund}
          onChange={(e) => setGrund(e.target.value)}
          placeholder="z. B. Krankheitsvertretung"
          className="w-full rounded-lg border border-ink-border px-3 py-2"
        />
      </label>

      {error && (
        <div className="rounded-lg bg-red-50 p-3 text-sm text-red-800" role="alert">
          <p className="flex items-start gap-2">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
            {error}
          </p>
        </div>
      )}
      <GuardList guards={guards} />
      {meldung && <p className="text-sm text-green-700">{meldung}</p>}

      <div className="flex items-center gap-4">
        <button
          type="submit"
          disabled={busy}
          className="rounded-lg bg-primary-600 px-4 py-2 text-sm font-medium text-primary-contrast hover:bg-primary-700 disabled:opacity-50"
        >
          {busy ? 'Speichert…' : 'Zuordnen'}
        </button>
        {isAdmin && (
          <label className="flex items-center gap-2 text-sm text-ink-muted">
            <input type="checkbox" checked={force} onChange={(e) => setForce(e.target.checked)} />
            Trotzdem zuordnen (force, auditiert)
          </label>
        )}
      </div>
    </form>
  );
};
