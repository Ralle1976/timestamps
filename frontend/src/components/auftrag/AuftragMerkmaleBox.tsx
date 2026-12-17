/**
 * AuftragMerkmaleBox (Wave 5)
 * Inline-Editor fuer individuelle Auftragsmerkmale auf der Auftragsdetailkarte.
 */
import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Tag } from 'lucide-react';
import { Button, InlineAlert } from '../common';
import {
  getErrorMessage,
  listMerkmalDefinitionen,
  listMerkmalWerte,
  upsertMerkmalWerte,
  type MerkmalDefinition,
} from '../../services';

interface Props {
  auftragId: string;
  canEdit: boolean;
  onUpdated?: () => void;
}

export const AuftragMerkmaleBox: React.FC<Props> = ({ auftragId, canEdit, onUpdated }) => {
  const [defs, setDefs] = useState<MerkmalDefinition[]>([]);
  const [values, setValues] = useState<Record<string, string | boolean | null>>({});
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      listMerkmalDefinitionen({ ziel_typ: 'auftrag' }),
      listMerkmalWerte('auftrag', auftragId),
    ])
      .then(([dList, wList]) => {
        if (cancelled) return;
        setDefs(dList);
        const map: Record<string, string | boolean | null> = {};
        for (const d of dList) map[d.schluessel] = d.datentyp === 'boolean' ? false : '';
        for (const w of wList) {
          map[w.schluessel] = w.datentyp === 'boolean' ? Boolean(w.wert_bool) : w.wert_text ?? '';
        }
        setValues(map);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [auftragId]);

  const handleSave = async () => {
    setSaving(true);
    setMsg(null);
    setErr(null);
    try {
      const payload: Record<string, string | boolean | null> = {};
      for (const d of defs) {
        const v = values[d.schluessel];
        payload[d.schluessel] =
          d.datentyp === 'boolean' ? Boolean(v) : (typeof v === 'string' && v.trim() ? v.trim() : null);
      }
      await upsertMerkmalWerte('auftrag', auftragId, payload);
      setMsg('Auftragsmerkmale gespeichert.');
      onUpdated?.();
    } catch (e) {
      setErr(getErrorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  if (defs.length === 0) return null;

  return (
    <div className="mt-4 rounded-md border border-ink-border bg-surface-canvas p-3">
      <div className="mb-2 flex items-center justify-between">
        <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink">
          <Tag className="h-4 w-4 text-primary-ink" aria-hidden="true" />
          Auftragsmerkmale
        </span>
        {canEdit && (
          <Link to="/merkmale" className="text-xs text-primary-ink underline">
            Merkmale konfigurieren
          </Link>
        )}
      </div>
      {err && <InlineAlert variant="danger" className="mb-2">{err}</InlineAlert>}
      {msg && <InlineAlert variant="success" className="mb-2">{msg}</InlineAlert>}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {defs.map((d) => (
          <div key={d.id}>
            <label className="mb-1 block text-xs font-medium text-ink">{d.bezeichnung}</label>
            {d.datentyp === 'boolean' ? (
              <label className="inline-flex min-h-[38px] items-center gap-2 text-sm text-ink">
                <input
                  type="checkbox"
                  disabled={!canEdit}
                  checked={Boolean(values[d.schluessel])}
                  onChange={(e) => setValues((p) => ({ ...p, [d.schluessel]: e.target.checked }))}
                  className="h-4 w-4 accent-primary-600"
                />
                Ja / Zutreffend
              </label>
            ) : d.datentyp === 'select' ? (
              <select
                disabled={!canEdit}
                value={typeof values[d.schluessel] === 'string' ? String(values[d.schluessel]) : ''}
                onChange={(e) => setValues((p) => ({ ...p, [d.schluessel]: e.target.value }))}
                className="w-full min-h-[38px] rounded border border-ink-border bg-surface px-2.5 text-sm"
              >
                <option value="">— Auswählen —</option>
                {(d.optionen || []).map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            ) : (
              <input
                type="text"
                disabled={!canEdit}
                value={typeof values[d.schluessel] === 'string' ? String(values[d.schluessel]) : ''}
                onChange={(e) => setValues((p) => ({ ...p, [d.schluessel]: e.target.value }))}
                className="w-full min-h-[38px] rounded border border-ink-border bg-surface px-2.5 text-sm"
              />
            )}
          </div>
        ))}
      </div>
      {canEdit && (
        <div className="mt-3 flex justify-end">
          <Button size="sm" isLoading={saving} onClick={() => void handleSave()}>
            Auftragsmerkmale speichern
          </Button>
        </div>
      )}
    </div>
  );
};
