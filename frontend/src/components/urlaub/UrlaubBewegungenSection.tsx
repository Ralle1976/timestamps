/**
 * UrlaubBewegungenSection (Wave 5)
 * GoBD-Ledger auf /urlaubskonto: +/- Tage (Auszahlung, Korrektur, Uebertrag, Verfall) & Gegenbuchung-Storno.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { PlusCircle, RotateCcw } from 'lucide-react';
import { Button, InlineAlert, Spinner } from '../common';
import {
  createUrlaubBewegung,
  getErrorMessage,
  listUrlaubBewegungen,
  stornoUrlaubBewegung,
  type KontoBewegung,
} from '../../services';
import { cn } from '../../utils';

const VORGANG_LABELS: Record<string, string> = {
  auszahlung: 'Auszahlung',
  korrektur: 'Korrektur',
  uebertrag: 'Übertrag',
  verfall: 'Verfall',
  storno: 'Storno',
};

function fmtDateDE(iso?: string | null): string {
  if (!iso) return '—';
  const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})/);
  return m ? `${m[3]}.${m[2]}.${m[1]}` : iso;
}

interface Props {
  jahr: number;
  mitarbeiter: { id: string; name: string }[];
  canBook: boolean;
  onChanged?: () => void;
}

export const UrlaubBewegungenSection: React.FC<Props> = ({
  jahr,
  mitarbeiter,
  canBook,
  onChanged,
}) => {
  const [selectedUserId, setSelectedUserId] = useState(mitarbeiter[0]?.id ?? '');
  const [rows, setRows] = useState<KontoBewegung[]>([]);
  const [loading, setLoading] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const [hinweis, setHinweis] = useState<string | null>(null);

  const [vorgangsart, setVorgangsart] = useState<'auszahlung' | 'korrektur' | 'uebertrag' | 'verfall'>('korrektur');
  const [betragStr, setBetragStr] = useState('2.0');
  const [gueltigAm, setGueltigAm] = useState(() => new Date().toISOString().slice(0, 10));
  const [grund, setGrund] = useState('');
  const [saving, setSaving] = useState(false);
  const [stornoId, setStornoId] = useState<string | null>(null);
  const [stornoGrund, setStornoGrund] = useState('');

  useEffect(() => {
    if (!selectedUserId && mitarbeiter.length > 0) {
      setSelectedUserId(mitarbeiter[0].id);
    }
  }, [mitarbeiter, selectedUserId]);

  const laden = useCallback(async () => {
    if (!selectedUserId) {
      setRows([]);
      return;
    }
    setLoading(true);
    setFehler(null);
    try {
      const list = await listUrlaubBewegungen({ user_id: selectedUserId, jahr });
      setRows(list);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [selectedUserId, jahr]);

  useEffect(() => {
    void laden();
  }, [laden]);

  const handleBook = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedUserId) return;
    const betrag = Number(betragStr.replace(',', '.'));
    if (!Number.isFinite(betrag) || betrag === 0) {
      setFehler('Betrag muss ungleich 0 sein (+ Tage Gutschrift / - Tage Auszahlung oder Verfall).');
      return;
    }
    if (grund.trim().length < 3) {
      setFehler('Bitte Begründung mit mindestens 3 Zeichen angeben.');
      return;
    }
    setSaving(true);
    setFehler(null);
    setHinweis(null);
    try {
      await createUrlaubBewegung({
        user_id: selectedUserId,
        vorgangsart,
        betrag,
        gueltig_am: gueltigAm,
        periode_jahr: jahr,
        grund: grund.trim(),
      });
      setGrund('');
      setHinweis('Urlaubskonto-Bewegung verbucht.');
      await laden();
      onChanged?.();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleStorno = async (id: string) => {
    if (stornoGrund.trim().length < 3) {
      setFehler('Stornogrund muss mindestens 3 Zeichen haben.');
      return;
    }
    setSaving(true);
    setFehler(null);
    try {
      await stornoUrlaubBewegung(id, stornoGrund.trim());
      setStornoId(null);
      setStornoGrund('');
      setHinweis('Gegenbuchung (Storno) angelegt.');
      await laden();
      onChanged?.();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const stornierte = new Set(rows.map((r) => r.storniert_bewegung_id).filter(Boolean));

  return (
    <section
      aria-labelledby="urlaub-ledger-heading"
      className="space-y-3 rounded-lg border border-ink-border bg-surface p-4 shadow-[0_1px_2px_rgba(0,0,0,0.04)] sm:p-5"
      data-testid="urlaubskonto-ledger-section"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id="urlaub-ledger-heading" className="text-lg font-semibold text-ink">
            Urlaubskonto-Bewegungen (+/- Tage &amp; GoBD-Storno)
          </h2>
          <p className="text-xs text-ink-muted">
            Abgelaufener Resturlaub, Auszahlungen (-) oder Sonderkorrekturen (+/-) lückenlos nachvollziehbar verbuchen.
          </p>
        </div>
        <label className="text-xs font-medium text-ink">
          Mitarbeiter:{' '}
          <select
            value={selectedUserId}
            onChange={(e) => setSelectedUserId(e.target.value)}
            className="ml-1 min-h-[40px] rounded border border-ink-border bg-surface px-2.5 text-sm text-ink"
          >
            {mitarbeiter.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </select>
        </label>
      </div>

      {fehler && <InlineAlert variant="danger" title="Fehler">{fehler}</InlineAlert>}
      {hinweis && <InlineAlert variant="success" title="Verbucht">{hinweis}</InlineAlert>}

      {canBook && selectedUserId && (
        <form onSubmit={handleBook} className="grid grid-cols-1 gap-3 rounded-md border border-ink-border bg-surface-canvas p-3.5 sm:grid-cols-5">
          <div>
            <label className="mb-1 block text-xs font-medium text-ink">Vorgangsart</label>
            <select
              value={vorgangsart}
              onChange={(e) => setVorgangsart(e.target.value as typeof vorgangsart)}
              className="w-full min-h-[40px] rounded border border-ink-border bg-surface px-2 text-xs text-ink"
            >
              <option value="korrektur">Korrektur (+/-)</option>
              <option value="auszahlung">Auszahlung (-)</option>
              <option value="uebertrag">Übertrag (+)</option>
              <option value="verfall">Verfall (-)</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-ink">Tage (+/-)</label>
            <input
              type="text"
              value={betragStr}
              onChange={(e) => setBetragStr(e.target.value)}
              className="w-full min-h-[40px] rounded border border-ink-border bg-surface px-2.5 font-mono text-sm text-ink"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-ink">Gültig am</label>
            <input
              type="date"
              value={gueltigAm}
              onChange={(e) => setGueltigAm(e.target.value)}
              className="w-full min-h-[40px] rounded border border-ink-border bg-surface px-2 text-xs text-ink"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-ink">Begründung *</label>
            <input
              type="text"
              required
              minLength={3}
              value={grund}
              onChange={(e) => setGrund(e.target.value)}
              placeholder="z. B. Abgeltung bei Austritt"
              className="w-full min-h-[40px] rounded border border-ink-border bg-surface px-2.5 text-xs text-ink"
            />
          </div>
          <div className="flex items-end">
            <Button type="submit" size="sm" isLoading={saving} className="w-full">
              <PlusCircle className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
              Buchen
            </Button>
          </div>
        </form>
      )}

      {loading ? (
        <Spinner size="sm" className="py-4" />
      ) : (
        <div className="overflow-x-auto rounded border border-ink-border">
          <table className="min-w-full divide-y divide-ink-border text-sm">
            <thead className="bg-surface-sunken text-left text-xs font-semibold text-ink-muted">
              <tr>
                <th className="px-3 py-2">Datum</th>
                <th className="px-3 py-2">Vorgang</th>
                <th className="px-3 py-2 text-right">Tage</th>
                <th className="px-3 py-2">Begründung</th>
                <th className="px-3 py-2 text-right">Storno</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-border">
              {rows.map((r) => {
                const isStorno = r.vorgangsart === 'storno';
                const alreadyRev = stornierte.has(r.id);
                return (
                  <tr key={r.id}>
                    <td className="px-3 py-2 font-mono text-xs">{fmtDateDE(r.gueltig_am)}</td>
                    <td className="px-3 py-2 text-xs font-semibold text-ink">
                      {VORGANG_LABELS[r.vorgangsart] ?? r.vorgangsart}
                    </td>
                    <td
                      className={cn(
                        'px-3 py-2 text-right font-mono font-semibold',
                        Number(r.betrag) >= 0 ? 'text-emerald-700' : 'text-red-700'
                      )}
                    >
                      {Number(r.betrag) >= 0 ? '+' : '-'}
                      {Math.abs(Number(r.betrag)).toFixed(2).replace('.', ',')} Tage
                    </td>
                    <td className="px-3 py-2 text-xs text-ink">{r.grund}</td>
                    <td className="px-3 py-2 text-right">
                      {canBook && !isStorno && !alreadyRev ? (
                        stornoId === r.id ? (
                          <span className="inline-flex items-center gap-1">
                            <input
                              type="text"
                              value={stornoGrund}
                              onChange={(e) => setStornoGrund(e.target.value)}
                              placeholder="Grund..."
                              className="w-28 rounded border border-ink-border px-2 py-1 text-xs"
                            />
                            <Button size="sm" variant="danger" onClick={() => void handleStorno(r.id)}>
                              OK
                            </Button>
                            <Button size="sm" variant="secondary" onClick={() => setStornoId(null)}>
                              ×
                            </Button>
                          </span>
                        ) : (
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => {
                              setStornoId(r.id);
                              setStornoGrund('');
                            }}
                          >
                            <RotateCcw className="mr-1 h-3 w-3" aria-hidden="true" />
                            Stornieren
                          </Button>
                        )
                      ) : (
                        <span className="text-xs text-ink-muted">
                          {isStorno ? 'Storno' : alreadyRev ? 'Storniert' : '—'}
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
              {rows.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-3 text-center text-xs text-ink-muted">
                    Keine Kontobewegungen im Jahr {jahr}.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
};
