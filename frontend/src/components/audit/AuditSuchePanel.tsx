import React, { useCallback, useEffect, useState } from 'react';
import { Archive, Calendar, Clock, Search } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorBanner, Spinner } from '../common';
import { downloadGobdZ1Z2Z3Zip } from '../../services/monatsabschlussService';
import { getErrorMessage, sucheAuditEintraege, type AuditSucheEintrag } from '../../services';
import { formatDateTime } from '../../utils';
import { heuteString, verschiebeTag } from '../../utils/planung';

const PRESETS = [
  { label: 'Alle Änderungen', entitaet_typ: '', q: '' },
  { label: 'Zeitmodelle', entitaet_typ: 'zeitmodell', q: '' },
  { label: 'Zeiteinträge & Stempel', entitaet_typ: 'zeiteintrag', q: '' },
  { label: 'Mitarbeiter & Rollen', entitaet_typ: 'mitarbeiter', q: '' },
  { label: 'Sätze & Nachkalk.', entitaet_typ: 'tarif_rate', q: '' },
];

export const AuditSuchePanel: React.FC = () => {
  const [von, setVon] = useState(() => verschiebeTag(heuteString(), -30));
  const [bis, setBis] = useState(() => heuteString());
  const [entitaetTyp, setEntitaetTyp] = useState('');
  const [q, setQ] = useState('');
  const [items, setItems] = useState<AuditSucheEintrag[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [gobdBusy, setGobdBusy] = useState(false);

  const suchen = useCallback(async (overrideTyp?: string) => {
    setLoading(true);
    setError(null);
    const typ = overrideTyp !== undefined ? overrideTyp : entitaetTyp;
    try {
      const res = await sucheAuditEintraege({
        von: von || undefined,
        bis: bis || undefined,
        entitaet_typ: typ || undefined,
        q: q.trim() || undefined,
        limit: 100,
      });
      setItems(res.items);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [von, bis, entitaetTyp, q]);

  useEffect(() => {
    void suchen();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const downloadGobd = async () => {
    setGobdBusy(true);
    try {
      await downloadGobdZ1Z2Z3Zip(von, bis);
      toast.success('GoBD Z1/Z2/Z3 Prüf-Archiv heruntergeladen');
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setGobdBusy(false);
    }
  };

  return (
    <Card variant="elevated" data-testid="audit-suche-panel">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2">
            <Search className="h-5 w-5 text-primary-ink" aria-hidden="true" />
            Ereignis- &amp; Zeitbereichs-Suche + GoBD-Auszug
          </CardTitle>
          <Button
            size="sm"
            variant="secondary"
            disabled={gobdBusy}
            isLoading={gobdBusy}
            onClick={() => void downloadGobd()}
            data-testid="audit-gobd-zip-btn"
          >
            <Archive className="me-1.5 h-4 w-4 text-primary-ink" aria-hidden="true" />
            GoBD Z1/Z2/Z3 Auszug (.zip)
          </Button>
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-wrap gap-1.5">
          {PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              onClick={() => {
                setEntitaetTyp(p.entitaet_typ);
                void suchen(p.entitaet_typ);
              }}
              className={`rounded-full border px-2.5 py-1 text-xs font-medium transition-colors ${
                entitaetTyp === p.entitaet_typ
                  ? 'border-primary-600 bg-primary-50 text-primary-ink'
                  : 'border-ink-border bg-surface text-ink-muted hover:bg-surface-sunken'
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>

        <form
          className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-5"
          onSubmit={(e) => {
            e.preventDefault();
            void suchen();
          }}
        >
          <div>
            <label htmlFor="audit-suche-von" className="mb-1 inline-flex items-center text-xs font-medium text-ink-muted">
              <Calendar className="me-1 h-3 w-3 shrink-0" />
              <bdi dir="auto">Von Datum</bdi>
            </label>
            <input
              id="audit-suche-von"
              type="date"
              value={von}
              onChange={(e) => setVon(e.target.value)}
              className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
            />
          </div>
          <div>
            <label htmlFor="audit-suche-bis" className="mb-1 inline-flex items-center text-xs font-medium text-ink-muted">
              <Calendar className="me-1 h-3 w-3 shrink-0" />
              <bdi dir="auto">Bis Datum</bdi>
            </label>
            <input
              id="audit-suche-bis"
              type="date"
              value={bis}
              onChange={(e) => setBis(e.target.value)}
              className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
            />
          </div>
          <div>
            <label htmlFor="audit-suche-typ" className="mb-1 block text-xs font-medium text-ink-muted">
              Bereich / Typ
            </label>
            <input
              id="audit-suche-typ"
              value={entitaetTyp}
              onChange={(e) => setEntitaetTyp(e.target.value)}
              placeholder="z. B. zeitmodell, zeiteintrag"
              className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
            />
          </div>
          <div>
            <label htmlFor="audit-suche-q" className="mb-1 block text-xs font-medium text-ink-muted">
              Volltext (Bearbeiter / Wert / Grund)
            </label>
            <input
              id="audit-suche-q"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Name, Sollstunden, Storno..."
              className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
            />
          </div>
          <div className="flex items-end">
            <Button type="submit" size="sm" isLoading={loading} className="min-h-[42px] w-full">
              <Search className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
              Zeitraum durchsuchen
            </Button>
          </div>
        </form>

        <ErrorBanner message={error} />

        {loading && items.length === 0 ? (
          <Spinner size="sm" />
        ) : items.length === 0 ? (
          <p className="py-4 text-center text-xs text-ink-muted">
            Keine Änderungen im gewählten Zeitraum gefunden.
          </p>
        ) : (
          <div className="max-h-96 overflow-y-auto rounded-md border border-ink-border">
            <table className="min-w-full text-xs">
              <thead className="sticky top-0 bg-surface-sunken text-[11px] uppercase text-ink-muted">
                <tr>
                  <th className="px-2 py-2 text-left">Zeitpunkt</th>
                  <th className="px-2 py-2 text-left">Objekttyp</th>
                  <th className="px-2 py-2 text-left">Aktion</th>
                  <th className="px-2 py-2 text-left">Bearbeiter</th>
                  <th className="px-2 py-2 text-left">Änderung / Details</th>
                </tr>
              </thead>
              <tbody>
                {items.map((it) => (
                  <tr key={`${it.quelle}-${it.id}`} className="border-t border-ink-border/60">
                    <td className="whitespace-nowrap px-2 py-1.5 text-ink">
                      <span className="inline-flex items-center">
                        <Clock className="me-1 h-3 w-3 shrink-0 text-ink-muted" />
                        <bdi dir="auto">{formatDateTime(it.zeitpunkt)}</bdi>
                      </span>
                    </td>
                    <td className="px-2 py-1.5 font-mono text-[11px] text-ink">{it.entitaet_typ}</td>
                    <td className="px-2 py-1.5">
                      <span className="rounded bg-primary-50 px-1.5 py-0.5 text-[11px] font-semibold text-primary-ink">
                        {it.aktion}
                      </span>
                    </td>
                    <td className="px-2 py-1.5 text-ink">{it.user_name ?? 'System'}</td>
                    <td className="max-w-xs truncate px-2 py-1.5 text-[11px] text-ink-muted">
                      {it.grund ||
                        (it.changed_fields?.length ? `Felder: ${it.changed_fields.join(', ')}` : '') ||
                        (it.neuer_wert ? JSON.stringify(it.neuer_wert).slice(0, 90) : '—')}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
};
