/**
 * LeistungenPanel Component (MS 2)
 * CRUD der Tätigkeiten/Leistungen je Auftrag (Backend require_admin):
 * Einheit (h/stk/m/m2/pauschal), optionaler Stundensatz, Standard-Marke.
 */

import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { Button, ErrorBanner, Spinner } from '../common';
import { getErrorMessage } from '../../services/api';
import { deleteLeistung, getLeistungen, createLeistung, updateLeistung } from '../../services';
import type { Auftrag, AuftragLeistung, LeistungCreatePayload } from '../../types';

const FELD =
  'w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink focus:border-primary-600 focus:outline-none focus:ring-1 focus:ring-primary-600';

interface FormState {
  name: string;
  code: string;
  einheit: LeistungCreatePayload['einheit'];
  stundensatz: string;
  ist_produktiv: boolean;
  ist_bezahlt: boolean;
  ist_standard: boolean;
}

const LEER: FormState = {
  name: '',
  code: '',
  einheit: 'h',
  stundensatz: '',
  ist_produktiv: true,
  ist_bezahlt: true,
  ist_standard: false,
};

const EINHEITEN: { wert: FormState['einheit']; label: string }[] = [
  { wert: 'h', label: 'Stunden (h)' },
  { wert: 'stk', label: 'Stück (stk)' },
  { wert: 'm', label: 'Meter (m)' },
  { wert: 'm2', label: 'Quadratmeter (m²)' },
  { wert: 'pauschal', label: 'Pauschal' },
];

interface LeistungenPanelProps {
  auftrag: Auftrag;
  /** Leistungen anlegen/ändern/löschen ist Admin vorbehalten (Backend require_admin). */
  kannBearbeiten: boolean;
}

export const LeistungenPanel: React.FC<LeistungenPanelProps> = ({ auftrag, kannBearbeiten }) => {
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [liste, setListe] = useState<AuftragLeistung[]>([]);
  const [editId, setEditId] = useState<string | null>(null); // null = neu, sonst Id
  const [form, setForm] = useState<FormState>(LEER);
  const [busy, setBusy] = useState(false);
  const [deleteId, setDeleteId] = useState<string | null>(null);

  const lade = useCallback(async () => {
    try {
      setError(null);
      // nur_aktive=false: Admin sieht auch deaktivierte (gelöschte) Leistungen.
      setListe(await getLeistungen(auftrag.id, kannBearbeiten ? false : true));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, [auftrag.id, kannBearbeiten]);

  useEffect(() => {
    setIsLoading(true);
    setForm(LEER);
    setEditId(null);
    setDeleteId(null);
    void lade();
  }, [lade]);

  const starteNeu = () => {
    setForm(LEER);
    setEditId(null);
  };

  const starteEdit = (l: AuftragLeistung) => {
    setForm({
      name: l.name,
      code: l.code ?? '',
      einheit: l.einheit,
      stundensatz: l.stundensatz != null ? String(l.stundensatz) : '',
      ist_produktiv: l.ist_produktiv ?? true,
      ist_bezahlt: l.ist_bezahlt ?? true,
      ist_standard: l.ist_standard,
    });
    setEditId(l.id);
  };

  const speichere = async () => {
    if (!form.name.trim()) {
      toast.error('Name ist Pflichtfeld.');
      return;
    }
    const daten: LeistungCreatePayload = {
      name: form.name.trim(),
      einheit: form.einheit,
      ist_produktiv: form.ist_produktiv,
      ist_bezahlt: form.ist_bezahlt,
      ist_standard: form.ist_standard,
      code: form.code.trim() || undefined,
      stundensatz: form.stundensatz ? Number(form.stundensatz) : undefined,
    };
    setBusy(true);
    try {
      if (editId) {
        await updateLeistung(editId, daten);
        toast.success('Leistung gespeichert.');
      } else {
        await createLeistung(auftrag.id, daten);
        toast.success('Leistung angelegt.');
      }
      starteNeu();
      await lade();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const loesche = async (id: string) => {
    setBusy(true);
    try {
      await deleteLeistung(id);
      toast.success('Leistung entfernt.');
      setDeleteId(null);
      if (editId === id) starteNeu();
      await lade();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (isLoading) return <Spinner size="sm" />;

  return (
    <div>
      <ErrorBanner message={error} className="mb-4" />

      <div className="divide-y divide-ink-border">
        {liste.length === 0 ? (
          <p className="py-2 text-sm text-ink-muted">Noch keine Leistungen erfasst.</p>
        ) : (
          liste.map((l) => (
            <div key={l.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <div className="min-w-0">
                <p className="flex flex-wrap items-center gap-1.5 truncate text-sm font-medium text-ink">
                  <span>
                    {l.name}
                    {l.ist_standard ? ' ★' : ''}
                  </span>
                  <span
                    className={
                      l.ist_produktiv !== false
                        ? l.ist_bezahlt !== false
                          ? 'rounded bg-emerald-100 px-1.5 py-0.5 text-[11px] font-semibold text-emerald-900'
                          : 'rounded bg-sky-100 px-1.5 py-0.5 text-[11px] font-semibold text-sky-900'
                        : l.ist_bezahlt !== false
                          ? 'rounded bg-amber-100 px-1.5 py-0.5 text-[11px] font-semibold text-amber-900'
                          : 'rounded bg-red-100 px-1.5 py-0.5 text-[11px] font-semibold text-red-900'
                    }
                  >
                    {l.ist_produktiv !== false ? 'Produktiv' : 'Unproduktiv'} ·{' '}
                    {l.ist_bezahlt !== false ? 'Bezahlt' : 'Unbezahlt'}
                  </span>
                  {!l.is_active && (
                    <span className="rounded bg-surface-sunken px-1.5 py-0.5 text-xs text-ink-muted">
                      deaktiviert
                    </span>
                  )}
                </p>
                <p className="text-xs text-ink-muted">
                  {l.code ? l.code + ' · ' : ''}
                  {l.einheit === 'm2' ? 'm²' : l.einheit}
                  {l.stundensatz != null ? ' · ' + l.stundensatz.toFixed(2).replace('.', ',') + ' €/h' : ''}
                </p>
              </div>
              {kannBearbeiten && (
                <div className="flex gap-1">
                  {deleteId === l.id ? (
                    <>
                      <Button variant="danger" size="sm" onClick={() => void loesche(l.id)} disabled={busy}>
                        Wirklich löschen
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => setDeleteId(null)} disabled={busy}>
                        Nein
                      </Button>
                    </>
                  ) : (
                    <>
                      <Button variant="secondary" size="sm" onClick={() => starteEdit(l)}>
                        Bearbeiten
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => setDeleteId(l.id)}>
                        Löschen
                      </Button>
                    </>
                  )}
                </div>
              )}
            </div>
          ))
        )}
      </div>

      {kannBearbeiten && (
        <div className="mt-4 rounded-md border border-ink-border bg-surface-canvas p-3">
          <p className="text-sm font-medium text-ink">
            {editId ? 'Leistung bearbeiten' : 'Neue Leistung'}
          </p>
          <div className="mt-2 grid grid-cols-2 gap-2">
            <div className="col-span-2">
              <input type="text" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })}
                maxLength={200} placeholder="Tätigkeit, z.B. Erdarbeiten" className={FELD} />
            </div>
            <input type="text" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })}
              maxLength={50} placeholder="Code (optional)" className={FELD} />
            <select value={form.einheit} onChange={(e) => setForm({ ...form, einheit: e.target.value as FormState['einheit'] })}
              className={FELD} aria-label="Einheit">
              {EINHEITEN.map((e) => (
                <option key={e.wert} value={e.wert}>{e.label}</option>
              ))}
            </select>
            <input type="number" min="0" step="0.01" value={form.stundensatz}
              onChange={(e) => setForm({ ...form, stundensatz: e.target.value })}
              placeholder="Stundensatz € (optional)" className={FELD} />
            <div className="col-span-2 grid grid-cols-1 gap-2 rounded border border-ink-border bg-surface p-2 sm:grid-cols-2">
              <label className="flex items-center gap-2 text-xs font-medium text-ink">
                <input
                  type="checkbox"
                  className="h-4 w-4 accent-primary-600"
                  checked={form.ist_produktiv}
                  onChange={(e) => setForm({ ...form, ist_produktiv: e.target.checked })}
                />
                Produktiv (Wertschöpfung)
              </label>
              <label className="flex items-center gap-2 text-xs font-medium text-ink">
                <input
                  type="checkbox"
                  className="h-4 w-4 accent-primary-600"
                  checked={form.ist_bezahlt}
                  onChange={(e) => setForm({ ...form, ist_bezahlt: e.target.checked })}
                />
                Bezahlt (Vergütet)
              </label>
              <div className="sm:col-span-2 text-[11px] text-ink-muted">
                Quadrant:{' '}
                <strong>
                  {form.ist_produktiv
                    ? form.ist_bezahlt
                      ? 'Produktiv & bezahlt (z. B. Montage / Hinfahrt)'
                      : 'Produktiv & unbezahlt (z. B. Nacharbeit / Kulanz)'
                    : form.ist_bezahlt
                      ? 'Unproduktiv & bezahlt (z. B. Baustellenwartezeit)'
                      : 'Unproduktiv & unbezahlt (z. B. unvergütete Rückfahrt)'}
                </strong>{' '}
                · Hinweis: Gesetzliche Pflichtpausen gehören in Schicht A („Pause“).
              </div>
            </div>
            <label className="flex items-center gap-2 text-sm text-ink">
              <input type="checkbox" className="h-4 w-4" checked={form.ist_standard}
                onChange={(e) => setForm({ ...form, ist_standard: e.target.checked })} />
              Standard-Tätigkeit ★
            </label>
          </div>
          <div className="mt-3 flex gap-2">
            <Button size="sm" onClick={speichere} isLoading={busy}>
              {editId ? 'Speichern' : 'Hinzufügen'}
            </Button>
            {editId && (
              <Button variant="ghost" size="sm" onClick={starteNeu} disabled={busy}>
                Abbrechen
              </Button>
            )}
          </div>
        </div>
      )}
      {!kannBearbeiten && (
        <p className="mt-3 text-xs text-ink-muted">
          Leistungen pflegen ist Admins vorbehalten (Backend-Regel require_admin).
        </p>
      )}
    </div>
  );
};
