/**
 * KolonnenStempelPanel Component
 * Kolonnen-Sammelstempeln fuer Kolonnenfuehrer & Admins:
 * - Einzelne Mitglieder oder gesamte Mannschaft einstempeln ("Kommen")
 * - Einzelnen Mitarbeiter, Auswahl oder gesamte Kolonne in Feierabend schicken ("Gehen")
 * - Optional mit Auftrag verknuepfen; eigene Stempel bleiben direkt daneben.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { CheckSquare, LogIn, LogOut, Square, Users } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle, Spinner } from '../common';
import { useAuth, useTimeEntry } from '../../hooks';
import {
  getActiveTeams,
  getAuftraege,
  getErrorMessage,
  getTeamMembers,
  kolonneStempeln,
} from '../../services';
import type {
  Auftrag,
  KolonneMember,
  KolonneResponse,
  KolonneStempelResponse,
  TimeEntryType,
} from '../../types';

function resolveMemberId(m: KolonneMember): string {
  return m.user_id ?? m.mitarbeiter_id ?? m.id ?? '';
}

export const KolonnenStempelPanel: React.FC = () => {
  const { user, isAdmin, isKolonnenführer } = useAuth();
  const { refresh } = useTimeEntry();
  const [kolonnen, setKolonnen] = useState<KolonneResponse[]>([]);
  const [kolonneId, setKolonneId] = useState<string>('');
  const [members, setMembers] = useState<KolonneMember[]>([]);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [auftraege, setAuftraege] = useState<Auftrag[]>([]);
  const [auftragId, setAuftragId] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [lastResult, setLastResult] = useState<KolonneStempelResponse | null>(null);

  const loadBase = useCallback(async () => {
    setLoading(true);
    try {
      const [teams, orders] = await Promise.all([getActiveTeams(), getAuftraege()]);
      const ownOrAll =
        isKolonnenführer && !isAdmin && user
          ? teams.filter((t) => t.kolonnenführer_id === user.id || t.id === user.kolonne_id)
          : teams;
      setKolonnen(ownOrAll);
      setAuftraege(orders.filter((o) => o.is_active && o.typ !== 'intern'));
      if (ownOrAll.length > 0 && !kolonneId) {
        setKolonneId(ownOrAll[0].id);
      }
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [isAdmin, isKolonnenführer, kolonneId, user]);

  useEffect(() => {
    if (isAdmin || isKolonnenführer) {
      void loadBase();
    }
  }, [isAdmin, isKolonnenführer, loadBase]);

  useEffect(() => {
    if (!kolonneId) {
      setMembers([]);
      setSelectedIds(new Set());
      return;
    }
    let active = true;
    void getTeamMembers(kolonneId)
      .then((list) => {
        if (!active) return;
        setMembers(list);
        setSelectedIds(new Set(list.map(resolveMemberId).filter(Boolean)));
      })
      .catch(() => {
        if (active) setMembers([]);
      });
    return () => {
      active = false;
    };
  }, [kolonneId]);

  if (!isAdmin && !isKolonnenführer) return null;

  const toggleMember = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const runBatch = async (
    typ: TimeEntryType,
    opts?: { alle?: boolean; singleMemberId?: string }
  ) => {
    if (!kolonneId || busy) return;
    const ids = opts?.singleMemberId
      ? [opts.singleMemberId]
      : opts?.alle
        ? undefined
        : Array.from(selectedIds);
    if (!opts?.alle && (!ids || ids.length === 0)) {
      toast.error('Bitte mindestens ein Mitglied auswählen.');
      return;
    }
    setBusy(true);
    try {
      const res = await kolonneStempeln({
        kolonne_id: kolonneId,
        typ,
        mitglieder_ids: ids,
        alle_mitglieder: Boolean(opts?.alle),
        auftrag_id: auftragId || undefined,
      });
      setLastResult(res);
      toast.success(
        `Kolonne (${typ}): ${res.gebucht_anzahl} gebucht, ${res.uebersprungen_anzahl} übersprungen`
      );
      await refresh();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card variant="bordered" data-testid="kolonnen-stempel-panel">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Users className="h-5 w-5 text-primary-600" aria-hidden="true" />
            <CardTitle>Kolonne geschlossen stempeln</CardTitle>
          </div>
          <span className="text-xs text-ink-muted">
            Mannschaft starten, einzeln oder komplett in Feierabend schicken
          </span>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {loading ? (
          <Spinner size="sm" />
        ) : kolonnen.length === 0 ? (
          <p className="text-sm text-ink-muted">
            Keine aktive Kolonne zugewiesen. In der Kolonnenverwaltung einen Kolonnenführer
            hinterlegen.
          </p>
        ) : (
          <>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="kol-stempel-team" className="mb-1 block text-xs font-medium text-ink">
                  Kolonne
                </label>
                <select
                  id="kol-stempel-team"
                  value={kolonneId}
                  onChange={(e) => setKolonneId(e.target.value)}
                  className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                >
                  {kolonnen.map((k) => (
                    <option key={k.id} value={k.id}>
                      {k.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="kol-stempel-auftrag" className="mb-1 block text-xs font-medium text-ink">
                  Auftrag (optional)
                </label>
                <select
                  id="kol-stempel-auftrag"
                  value={auftragId}
                  onChange={(e) => setAuftragId(e.target.value)}
                  className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                >
                  <option value="">Ohne Auftragsbezug</option>
                  {auftraege.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.name} ({a.nummer})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {members.length === 0 ? (
              <p className="rounded-md bg-surface-sunken p-3 text-xs text-ink-muted">
                Diese Kolonne hat aktuell keine zugewiesenen Mitglieder.
              </p>
            ) : (
              <div className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="font-medium text-ink">
                    Mitglieder ({selectedIds.size}/{members.length} gewählt)
                  </span>
                  <button
                    type="button"
                    onClick={() =>
                      setSelectedIds(
                        selectedIds.size === members.length
                          ? new Set()
                          : new Set(members.map(resolveMemberId).filter(Boolean))
                      )
                    }
                    className="min-h-[36px] font-medium text-primary-700 hover:underline"
                  >
                    {selectedIds.size === members.length ? 'Auswahl aufheben' : 'Alle wählen'}
                  </button>
                </div>

                <ul className="space-y-1.5">
                  {members.map((m) => {
                    const id = resolveMemberId(m);
                    if (!id) return null;
                    const checked = selectedIds.has(id);
                    return (
                      <li
                        key={id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-ink-border bg-surface px-3 py-2"
                      >
                        <button
                          type="button"
                          onClick={() => toggleMember(id)}
                          aria-pressed={checked}
                          className="flex min-h-[40px] flex-1 items-center gap-2 text-start text-sm font-medium text-ink"
                        >
                          {checked ? (
                            <CheckSquare className="h-4 w-4 shrink-0 text-primary-600" />
                          ) : (
                            <Square className="h-4 w-4 shrink-0 text-ink-muted" />
                          )}
                          <span>{m.name ?? m.email ?? id.slice(0, 8)}</span>
                          {m.rolle === 'fuehrer' && (
                            <span className="rounded bg-primary-50 px-1.5 py-0.5 text-[11px] font-semibold text-primary-700">
                              Führer
                            </span>
                          )}
                        </button>
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={busy}
                          onClick={() => void runBatch('gehen', { singleMemberId: id })}
                        >
                          <LogOut className="mr-1 h-3.5 w-3.5 text-danger-600" />
                          Einzeln Feierabend
                        </Button>
                      </li>
                    );
                  })}
                </ul>
              </div>
            )}

            <div className="flex flex-wrap gap-2">
              <Button
                disabled={busy || selectedIds.size === 0}
                isLoading={busy}
                onClick={() => void runBatch('kommen')}
              >
                <LogIn className="mr-1.5 h-4 w-4" />
                Auswahl einstempeln
              </Button>
              <Button
                variant="secondary"
                disabled={busy || selectedIds.size === 0}
                onClick={() => void runBatch('gehen')}
              >
                <LogOut className="mr-1.5 h-4 w-4" />
                Auswahl Feierabend
              </Button>
              <Button
                variant="danger"
                disabled={busy || members.length === 0}
                onClick={() => void runBatch('gehen', { alle: true })}
              >
                <LogOut className="mr-1.5 h-4 w-4" />
                Ganze Kolonne Feierabend
              </Button>
            </div>

            {lastResult && (
              <div className="rounded-md border border-ink-border bg-surface-sunken p-3 text-xs">
                <p className="font-semibold text-ink">
                  Ergebnis ({lastResult.typ}): {lastResult.gebucht_anzahl} gebucht ·{' '}
                  {lastResult.uebersprungen_anzahl} übersprungen ·{' '}
                  {lastResult.abgelehnt_anzahl} abgelehnt
                </p>
                <ul className="mt-1 space-y-0.5 text-ink-muted">
                  {lastResult.details.map((d) => (
                    <li key={d.mitarbeiter_id}>
                      {d.name}: <strong>{d.ergebnis}</strong>
                      {d.grund ? ` — ${d.grund}` : ''}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
};
