/**
 * UrlaubBewegungenSection (Wave 5)
 * GoBD-Ledger auf /urlaubskonto: +/- Tage (Auszahlung, Korrektur, Uebertrag, Verfall) & Gegenbuchung-Storno.
 */
import React, { useCallback, useEffect, useRef, useState } from 'react';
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
import {
  getBewegungPlaceholder,
  validateKontoBewegungInput,
} from '../../utils/kontoBewegungValidation';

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
  /** Vollständige Menge der user_ids mit Urlaubskonto im gewählten Jahr (undefined, falls ungefilterte Liste nicht vorliegt). */
  kontoUserIds?: ReadonlySet<string>;
  /** Nach einer Buchung oder einem Storno mit dessen Jahr – auch wenn die Auswahl inzwischen gewechselt ist:
   * Die Seite entscheidet, was sie davon zeigt. */
  onChanged?: (jahr: number) => void;
}

export interface UrlaubBewegungenTabelleProps {
  jahr: number;
  rows: KontoBewegung[];
  loading: boolean;
  ladeFehler: string | null;
  canBook: boolean;
  stornoId: string | null;
  stornoGrund: string;
  onStartStorno: (id: string) => void;
  onCancelStorno: () => void;
  onStornoGrundChange: (grund: string) => void;
  onConfirmStorno: (id: string, bewegungsJahr: number) => void;
}

export const UrlaubBewegungenTabelle: React.FC<UrlaubBewegungenTabelleProps> = ({
  jahr,
  rows,
  loading,
  ladeFehler,
  canBook,
  stornoId,
  stornoGrund,
  onStartStorno,
  onCancelStorno,
  onStornoGrundChange,
  onConfirmStorno,
}) => {
  if (loading) {
    return <Spinner size="sm" className="py-4" />;
  }
  // #273: Fehlerzustand und Leerzustand trennen — bei gescheitertem Laden keine leere Tabelle oder „Keine Kontobewegungen“ zeigen.
  if (ladeFehler && rows.length === 0) {
    return null;
  }

  const stornierte = new Set(rows.map((r) => r.storniert_bewegung_id).filter(Boolean));

  return (
    <div
      tabIndex={0}
      role="region"
      aria-label="Urlaubskonto-Bewegungen"
      className="overflow-x-auto rounded border border-ink-border"
    >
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
                          aria-label="Stornogrund"
                          value={stornoGrund}
                          onChange={(e) => onStornoGrundChange(e.target.value)}
                          placeholder="Grund..."
                          className="w-28 rounded border border-ink-border px-2 py-1 text-xs"
                        />
                        <Button size="sm" variant="danger" onClick={() => onConfirmStorno(r.id, r.periode_jahr)}>
                          OK
                        </Button>
                        <Button size="sm" variant="secondary" onClick={onCancelStorno}>
                          ×
                        </Button>
                      </span>
                    ) : (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => onStartStorno(r.id)}
                      >
                        <RotateCcw className="me-1 h-3 w-3" aria-hidden="true" />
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
          {rows.length === 0 && !ladeFehler && (
            <tr>
              <td colSpan={5} className="px-4 py-3 text-center text-xs text-ink-muted">
                Keine Kontobewegungen im Jahr {jahr}.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
};

export const UrlaubBewegungenSection: React.FC<Props> = ({
  jahr,
  mitarbeiter,
  canBook,
  kontoUserIds,
  onChanged,
}) => {
  const [selectedUserId, setSelectedUserId] = useState(mitarbeiter[0]?.id ?? '');
  const [rows, setRows] = useState<KontoBewegung[]>([]);
  const [loading, setLoading] = useState(false);
  const [ladeFehler, setLadeFehler] = useState<string | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  const [hinweis, setHinweis] = useState<string | null>(null);

  const [vorgangsart, setVorgangsart] = useState<'auszahlung' | 'korrektur' | 'uebertrag' | 'verfall'>('korrektur');
  const [betragStr, setBetragStr] = useState('');
  const [gueltigAm, setGueltigAm] = useState(() => {
    // Gültig-am-Vorbelegung: heute (lokaler Kalendertag) im gewählten Jahr,
    // sonst der letzte Tag des gewählten Jahres (#271).
    const heute = new Date().toLocaleDateString('sv-SE');
    return jahr === Number(heute.slice(0, 4)) ? heute : `${jahr}-12-31`;
  });
  const [grund, setGrund] = useState('');
  const [saving, setSaving] = useState(false);
  const [stornoId, setStornoId] = useState<string | null>(null);
  const [stornoGrund, setStornoGrund] = useState('');
  const ladeFolge = useRef(0);

  useEffect(() => {
    if (!selectedUserId && mitarbeiter.length > 0) {
      setSelectedUserId(mitarbeiter[0].id);
    }
  }, [mitarbeiter, selectedUserId]);

  useEffect(() => {
    setFehler(null);
    setHinweis(null);
  }, [selectedUserId, jahr]);

  const laden = useCallback(async () => {
    if (!selectedUserId) {
      setRows([]);
      setLadeFehler(null);
      return;
    }
    const folge = ++ladeFolge.current;
    setLoading(true);
    setLadeFehler(null);
    try {
      const list = await listUrlaubBewegungen({ user_id: selectedUserId, jahr });
      if (folge !== ladeFolge.current) return;
      setRows(list);
    } catch (err) {
      if (folge !== ladeFolge.current) return;
      setRows([]);
      setLadeFehler(getErrorMessage(err));
    } finally {
      if (folge === ladeFolge.current) setLoading(false);
    }
  }, [selectedUserId, jahr]);

  const selectedMitarbeiter = mitarbeiter.find((m) => m.id === selectedUserId);
  const kontoVorhanden =
    kontoUserIds !== undefined && selectedUserId ? kontoUserIds.has(selectedUserId) : null;

  // Antworten kommen an, auch wenn inzwischen Jahr oder Mitarbeiter gewechselt wurden: Nachladen,
  // Meldung und Fehler gelten nur für die Auswahl, die noch getroffen ist (#223). Was durch ist, gilt für
  // alle: Buchung und Storno melden ihr Jahr der Seite (#221).
  const aktuell = useRef({ mitarbeiter: selectedUserId, jahr, laden });
  aktuell.current = { mitarbeiter: selectedUserId, jahr, laden };
  // Die Handler fragen nach ihrem await in der Auswahl ihres Abschickens nach.
  const auswahlGleich = () =>
    aktuell.current.mitarbeiter === selectedUserId && aktuell.current.jahr === jahr;

  useEffect(() => {
    void laden();
  }, [laden]);

  const handleBook = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedUserId) return;
    if (kontoVorhanden === false) {
      setHinweis(null);
      setFehler(
        `Für ${selectedMitarbeiter?.name ?? 'diesen Mitarbeiter'} ist im Jahr ${jahr} kein Urlaubskonto vorhanden. Bitte zuerst ein Urlaubskonto anlegen.`,
      );
      return;
    }
    const betrag = Number(betragStr.trim().replace(',', '.'));
    const validationError = validateKontoBewegungInput({
      vorgangsart,
      betragNum: betrag,
      kontoTyp: 'urlaub',
    });
    if (validationError) {
      setFehler(validationError);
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
      onChanged?.(jahr);
      if (!auswahlGleich()) return;
      setBetragStr('');
      setGrund('');
      setHinweis('Urlaubskonto-Bewegung verbucht.');
      await aktuell.current.laden();
    } catch (err) {
      if (auswahlGleich()) setFehler(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  // Das Jahr kommt aus der Zeile: Bis zum Nachladen nach einem Jahreswechsel zeigt die Tabelle noch die
  // Bewegungen des alten Jahres.
  const handleStorno = async (id: string, bewegungsJahr: number) => {
    if (stornoGrund.trim().length < 3) {
      setFehler('Stornogrund muss mindestens 3 Zeichen haben.');
      return;
    }
    setSaving(true);
    setFehler(null);
    try {
      await stornoUrlaubBewegung(id, stornoGrund.trim());
      onChanged?.(bewegungsJahr);
      if (!auswahlGleich()) return;
      setStornoId(null);
      setStornoGrund('');
      setHinweis('Gegenbuchung (Storno) angelegt.');
      await aktuell.current.laden();
    } catch (err) {
      if (auswahlGleich()) setFehler(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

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
            className="ms-1 min-h-[40px] rounded border border-ink-border bg-surface px-2.5 text-sm text-ink"
          >
            {mitarbeiter.map((m) => (
              <option key={m.id} value={m.id}>
                {kontoUserIds && !kontoUserIds.has(m.id) ? `${m.name} (kein Konto)` : m.name}
              </option>
            ))}
          </select>
        </label>
      </div>

      {ladeFehler && (
        <InlineAlert
          variant="danger"
          title="Fehler"
          actionLabel="Erneut laden"
          onAction={() => void laden()}
        >
          {ladeFehler}
        </InlineAlert>
      )}
      {fehler && <InlineAlert variant="danger" title="Fehler">{fehler}</InlineAlert>}
      {hinweis && <InlineAlert variant="success" title="Verbucht">{hinweis}</InlineAlert>}
      {canBook && selectedUserId && kontoVorhanden === false && (
        <InlineAlert variant="warning" title="Kein Urlaubskonto">
          Für {selectedMitarbeiter?.name ?? 'diesen Mitarbeiter'} ist im Jahr {jahr} kein Urlaubskonto vorhanden. Buchungen sind erst nach Anlage eines Urlaubskontos möglich.
        </InlineAlert>
      )}

      {canBook && selectedUserId && (
        <form onSubmit={handleBook} className="grid grid-cols-1 gap-3 rounded-md border border-ink-border bg-surface-canvas p-3.5 sm:grid-cols-5">
          <div>
            <label htmlFor="urlaub-bewegung-vorgangsart" className="mb-1 block text-xs font-medium text-ink">Vorgangsart</label>
            <select
              id="urlaub-bewegung-vorgangsart"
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
            <label htmlFor="urlaub-bewegung-tage" className="mb-1 block text-xs font-medium text-ink">Tage (+/-)</label>
            <input
              id="urlaub-bewegung-tage"
              type="text"
              required
              value={betragStr}
              onChange={(e) => setBetragStr(e.target.value)}
              placeholder={getBewegungPlaceholder(vorgangsart, 'urlaub')}
              className="w-full min-h-[40px] rounded border border-ink-border bg-surface px-2.5 font-mono text-sm text-ink"
            />
          </div>
          <div>
            <label htmlFor="urlaub-bewegung-gueltig-am" className="mb-1 block text-xs font-medium text-ink">Gültig am</label>
            <input
              id="urlaub-bewegung-gueltig-am"
              type="date"
              value={gueltigAm}
              onChange={(e) => setGueltigAm(e.target.value)}
              className="w-full min-h-[40px] rounded border border-ink-border bg-surface px-2 text-xs text-ink"
            />
          </div>
          <div>
            <label htmlFor="urlaub-bewegung-grund" className="mb-1 block text-xs font-medium text-ink">Begründung *</label>
            <input
              id="urlaub-bewegung-grund"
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
              <PlusCircle className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
              Buchen
            </Button>
          </div>
        </form>
      )}

      <UrlaubBewegungenTabelle
        jahr={jahr}
        rows={rows}
        loading={loading}
        ladeFehler={ladeFehler}
        canBook={canBook}
        stornoId={stornoId}
        stornoGrund={stornoGrund}
        onStartStorno={(id) => {
          setStornoId(id);
          setStornoGrund('');
        }}
        onCancelStorno={() => setStornoId(null)}
        onStornoGrundChange={setStornoGrund}
        onConfirmStorno={(id, bewegungsJahr) => void handleStorno(id, bewegungsJahr)}
      />
    </section>
  );
};
