/**
 * MitarbeiterPage (/mitarbeiter)
 * Zentrale Mitarbeiter- & Rollenverwaltung (Admin):
 * - Mitarbeiter mit Rolle, Personalnummer, Abteilung, Kolonne und Stempelrecht
 * - Klarheit ueber die 2-seitige Verknuepfung:
 *   1) Mitarbeiter-Rolle (z. B. Kolonnenfuehrer vs. Mitarbeiter)
 *   2) Zuordnung als Fuehrer oder Mitglied in der jeweiligen Kolonne
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { HelpCircle, Plus, Shield, UserCheck, Users, X } from 'lucide-react';
import toast from 'react-hot-toast';
import { MainLayout } from '../layouts';
import { Button, Card, CardContent, CardHeader, CardTitle, Spinner } from '../components/common';
import { useAuth } from '../hooks';
import {
  createMitarbeiter,
  getErrorMessage,
  getMitarbeiterListe,
  getTeams,
  updateMitarbeiter,
  type MitarbeiterSummary,
} from '../services';
import {
  ROLE_LABELS,
  type ErfassungsModus,
  type KolonneResponse,
  type UserRole,
} from '../types';

const ERFASSUNGSMODUS_LABELS: Record<ErfassungsModus, string> = {
  kommen_gehen: 'Kommen / Gehen',
  auftragsbezogen: 'Auftragsbezogen',
  kolonne: 'Kolonne',
  multikolonne: 'Multikolonne',
};

const ERFASSUNGSMODUS_OPTIONEN: ErfassungsModus[] = [
  'kommen_gehen',
  'auftragsbezogen',
  'kolonne',
  'multikolonne',
];

const ROLLEN: UserRole[] = [
  'mitarbeiter',
  'kolonnenführer',
  'disponent',
  'projektleiter',
  'sachbearbeiter_lohn',
  'admin',
  'pruefer_readonly',
];

const BACKOFFICE_SET = new Set<UserRole>([
  'admin',
  'disponent',
  'projektleiter',
  'sachbearbeiter_lohn',
  'pruefer_readonly',
]);

export const MitarbeiterPage: React.FC = () => {
  const { isAdmin } = useAuth();
  const [rows, setRows] = useState<MitarbeiterSummary[]>([]);
  const [kolonnen, setKolonnen] = useState<KolonneResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [includeInactive, setIncludeInactive] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);

  const [vorname, setVorname] = useState('');
  const [nachname, setNachname] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [personalnummer, setPersonalnummer] = useState('');
  const [abteilung, setAbteilung] = useState('');
  const [rolle, setRolle] = useState<UserRole>('mitarbeiter');
  const [erfassungsmodus, setErfassungsmodus] = useState<ErfassungsModus>('kommen_gehen');
  const [kolonneId, setKolonneId] = useState('');
  const [creating, setCreating] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [staff, teams] = await Promise.all([
        getMitarbeiterListe(includeInactive),
        getTeams({ is_active: true }),
      ]);
      setRows(staff);
      setKolonnen(teams);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [includeInactive]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const kolonnenMap = useMemo(
    () => new Map(kolonnen.map((k) => [k.id, k.name])),
    [kolonnen]
  );

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (creating) return;
    setCreating(true);
    try {
      await createMitarbeiter({
        vorname: vorname.trim(),
        nachname: nachname.trim(),
        email: email.trim(),
        password,
        rolle,
        kolonne_id: kolonneId || null,
        personalnummer: personalnummer.trim() || null,
        abteilung: abteilung.trim() || null,
        erfasst_eigene_zeit: !BACKOFFICE_SET.has(rolle),
        erfassungsmodus,
      });
      toast.success('Mitarbeiter angelegt');
      setShowCreate(false);
      setVorname('');
      setNachname('');
      setEmail('');
      setPassword('');
      setPersonalnummer('');
      setAbteilung('');
      setRolle('mitarbeiter');
      setErfassungsmodus('kommen_gehen');
      setKolonneId('');
      await loadData();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setCreating(false);
    }
  };

  const handlePatch = async (
    emp: MitarbeiterSummary,
    patch: Parameters<typeof updateMitarbeiter>[1],
    msg: string
  ) => {
    setBusyId(emp.id);
    try {
      await updateMitarbeiter(emp.id, patch);
      toast.success(msg);
      await loadData();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <MainLayout>
      <div className="space-y-6" data-testid="mitarbeiter-page">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
              Mitarbeiter &amp; Rollen
            </h1>
            <p className="mt-1 text-sm text-ink-muted">
              Verwalten Sie Mitarbeitende, Zugriffsrollen (Admin, Kolonnenführer, Mitarbeiter)
              und Kolonnen-Zugehörigkeit zentral — ganz ohne ID-Kopieren.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="inline-flex min-h-[44px] cursor-pointer items-center gap-2 rounded-md border border-ink-border bg-surface px-3 py-2 text-xs font-medium text-ink">
              <input
                type="checkbox"
                checked={includeInactive}
                onChange={(e) => setIncludeInactive(e.target.checked)}
                className="h-4 w-4 rounded"
              />
              Inaktive zeigen
            </label>
            {isAdmin && (
              <Button
                data-testid="new-mitarbeiter-btn"
                onClick={() => setShowCreate((v) => !v)}
              >
                <Plus className="mr-1.5 h-4 w-4" aria-hidden="true" />
                Neuer Mitarbeiter
              </Button>
            )}
          </div>
        </div>

        {/* Rollen- & Kolonnen-Logik klar erklaert */}
        <Card variant="bordered" className="border-primary-600/25 bg-primary-50/40">
          <CardContent className="flex flex-col gap-2 py-3 text-xs text-ink sm:text-sm">
            <div className="flex items-center gap-2 font-semibold text-ink">
              <HelpCircle className="h-4 w-4 shrink-0 text-primary-700" aria-hidden="true" />
              <span>Wie wird jemand Kolonnenführer und wie wird jemand Mitglied einer Kolonne?</span>
            </div>
            <ul className="list-disc space-y-1 ps-5 text-xs text-ink-muted">
              <li>
                <strong className="text-ink">Kolonnenführer:</strong> Hier die Rolle{' '}
                <code>Kolonnenführer</code> wählen <strong>und</strong> unter{' '}
                <Link to="/teams" className="font-medium text-primary-700 underline">
                  Kolonnen (/teams)
                </Link>{' '}
                als verantwortlichen Führer der Kolonne auswählen.
              </li>
              <li>
                <strong className="text-ink">Kolonnen-Mitglied:</strong> Entweder hier direkt die
                Haupt-Kolonne zuweisen oder unter <code>Kolonnen (/teams)</code> per Namensliste
                aufnehmen — beides hält die Mannschaftsliste automatisch synchron.
              </li>
              <li>
                <strong className="text-ink">Admin vs. Stempelkonten:</strong> Verwaltungsrollen
                (Admin, Prüfer) stempeln aus Revisionsgründen nicht im selben Konto; für
                Kolonnenführer ist das Selbst-Stempeln aktiv.
              </li>
            </ul>
          </CardContent>
        </Card>

        {showCreate && isAdmin && (
          <Card variant="elevated">
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>Neuen Mitarbeiter anlegen</CardTitle>
              <button
                type="button"
                aria-label="Formular schließen"
                onClick={() => setShowCreate(false)}
                className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-md text-ink-muted hover:bg-surface-sunken"
              >
                <X className="h-4 w-4" />
              </button>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleCreate} className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                <div>
                  <label htmlFor="ma-vorname" className="mb-1 block text-xs font-medium text-ink">
                    Vorname *
                  </label>
                  <input
                    id="ma-vorname"
                    required
                    value={vorname}
                    onChange={(e) => setVorname(e.target.value)}
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="ma-nachname" className="mb-1 block text-xs font-medium text-ink">
                    Nachname *
                  </label>
                  <input
                    id="ma-nachname"
                    required
                    value={nachname}
                    onChange={(e) => setNachname(e.target.value)}
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="ma-email" className="mb-1 block text-xs font-medium text-ink">
                    E-Mail *
                  </label>
                  <input
                    id="ma-email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="ma-pw" className="mb-1 block text-xs font-medium text-ink">
                    Startpasswort (min. 8 Zeichen) *
                  </label>
                  <input
                    id="ma-pw"
                    type="password"
                    required
                    minLength={8}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="ma-rolle" className="mb-1 block text-xs font-medium text-ink">
                    Rolle *
                  </label>
                  <select
                    id="ma-rolle"
                    value={rolle}
                    onChange={(e) => {
                      const nextRole = e.target.value as UserRole;
                      setRolle(nextRole);
                      if (nextRole === 'kolonnenführer') {
                        setErfassungsmodus('kolonne');
                      } else if (erfassungsmodus === 'kolonne' || erfassungsmodus === 'multikolonne') {
                        setErfassungsmodus('kommen_gehen');
                      }
                    }}
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  >
                    {ROLLEN.map((r) => (
                      <option key={r} value={r}>
                        {ROLE_LABELS[r]}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="ma-modus" className="mb-1 block text-xs font-medium text-ink">
                    Erfassungsmodus *
                  </label>
                  <select
                    id="ma-modus"
                    value={erfassungsmodus}
                    onChange={(e) => setErfassungsmodus(e.target.value as ErfassungsModus)}
                    disabled={BACKOFFICE_SET.has(rolle)}
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm disabled:opacity-60"
                  >
                    {ERFASSUNGSMODUS_OPTIONEN.filter(
                      (m) =>
                        rolle === 'kolonnenführer' ||
                        (m !== 'kolonne' && m !== 'multikolonne')
                    ).map((m) => (
                      <option key={m} value={m}>
                        {ERFASSUNGSMODUS_LABELS[m]}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="ma-kolonne" className="mb-1 block text-xs font-medium text-ink">
                    Kolonne (optional)
                  </label>
                  <select
                    id="ma-kolonne"
                    value={kolonneId}
                    onChange={(e) => setKolonneId(e.target.value)}
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  >
                    <option value="">Keine Kolonne</option>
                    {kolonnen.map((k) => (
                      <option key={k.id} value={k.id}>
                        {k.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="ma-pnr" className="mb-1 block text-xs font-medium text-ink">
                    Personalnummer
                  </label>
                  <input
                    id="ma-pnr"
                    value={personalnummer}
                    onChange={(e) => setPersonalnummer(e.target.value)}
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="ma-abt" className="mb-1 block text-xs font-medium text-ink">
                    Abteilung
                  </label>
                  <input
                    id="ma-abt"
                    value={abteilung}
                    onChange={(e) => setAbteilung(e.target.value)}
                    placeholder="z. B. Hochbau, Tiefbau"
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  />
                </div>
                <div className="flex items-end sm:col-span-2 lg:col-span-1">
                  <Button type="submit" isLoading={creating} disabled={creating} className="w-full">
                    Mitarbeiter speichern
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        )}

        {loading ? (
          <div className="flex justify-center py-10">
            <Spinner />
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-3">
            {rows.map((emp) => {
              const busy = busyId === emp.id;
              return (
                <Card key={emp.id} variant="bordered" className={!emp.is_active ? 'opacity-65' : ''}>
                  <CardContent className="flex flex-col gap-3 py-4 lg:flex-row lg:items-center lg:justify-between">
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-base font-semibold text-ink">{emp.name}</span>
                        {emp.personalnummer && (
                          <span className="rounded bg-surface-sunken px-2 py-0.5 text-xs font-medium tabular-nums text-ink-muted">
                            #{emp.personalnummer}
                          </span>
                        )}
                        <span className="inline-flex items-center gap-1 rounded border border-ink-border bg-surface-canvas px-2 py-0.5 text-xs font-medium text-ink">
                          <Shield className="h-3 w-3 text-primary-700" aria-hidden="true" />
                          {ROLE_LABELS[emp.rolle] ?? emp.rolle}
                        </span>
                        {emp.kolonne_id && (
                          <span className="inline-flex items-center gap-1 rounded bg-primary-50 px-2 py-0.5 text-xs font-medium text-primary-700">
                            <Users className="h-3 w-3" aria-hidden="true" />
                            {kolonnenMap.get(emp.kolonne_id) ?? 'Kolonne'}
                          </span>
                        )}
                        {emp.erfasst_eigene_zeit && (
                          <>
                            <span className="inline-flex items-center gap-1 rounded bg-success-50 px-2 py-0.5 text-xs font-medium text-success-700">
                              <UserCheck className="h-3 w-3" aria-hidden="true" />
                              Stempelt selbst
                            </span>
                            <span className="inline-flex items-center gap-1 rounded border border-primary-600/30 bg-primary-50 px-2 py-0.5 text-xs font-medium text-primary-800">
                              {ERFASSUNGSMODUS_LABELS[emp.erfassungsmodus ?? 'kommen_gehen']}
                            </span>
                          </>
                        )}
                      </div>
                      <p className="truncate text-xs text-ink-muted">
                        {emp.email}
                        {emp.abteilung ? ` · ${emp.abteilung}` : ''}
                      </p>
                    </div>

                    {isAdmin && (
                      <div className="flex flex-wrap items-center gap-2">
                        <select
                          aria-label={`Rolle für ${emp.name}`}
                          disabled={busy}
                          value={emp.rolle}
                          onChange={(e) =>
                            void handlePatch(
                              emp,
                              { rolle: e.target.value as UserRole },
                              `Rolle für ${emp.name} aktualisiert`
                            )
                          }
                          className="min-h-[44px] rounded-md border border-ink-border bg-surface px-2.5 text-xs font-medium text-ink"
                        >
                          {ROLLEN.map((r) => (
                            <option key={r} value={r}>
                              {ROLE_LABELS[r]}
                            </option>
                          ))}
                        </select>

                        {emp.erfasst_eigene_zeit && (
                          <select
                            aria-label={`Erfassungsmodus für ${emp.name}`}
                            disabled={busy}
                            value={emp.erfassungsmodus ?? 'kommen_gehen'}
                            onChange={(e) =>
                              void handlePatch(
                                emp,
                                { erfassungsmodus: e.target.value as ErfassungsModus },
                                `Erfassungsmodus für ${emp.name} aktualisiert`
                              )
                            }
                            className="min-h-[44px] rounded-md border border-ink-border bg-surface px-2.5 text-xs font-medium text-ink"
                          >
                            {ERFASSUNGSMODUS_OPTIONEN.filter(
                              (m) =>
                                emp.rolle === 'kolonnenführer' ||
                                (m !== 'kolonne' && m !== 'multikolonne')
                            ).map((m) => (
                              <option key={m} value={m}>
                                {ERFASSUNGSMODUS_LABELS[m]}
                              </option>
                            ))}
                          </select>
                        )}

                        <select
                          aria-label={`Kolonne für ${emp.name}`}
                          disabled={busy}
                          value={emp.kolonne_id ?? ''}
                          onChange={(e) => {
                            const val = e.target.value;
                            void handlePatch(
                              emp,
                              val ? { kolonne_id: val } : { clear_kolonne: true },
                              `Kolonne für ${emp.name} aktualisiert`
                            );
                          }}
                          className="min-h-[44px] rounded-md border border-ink-border bg-surface px-2.5 text-xs font-medium text-ink"
                        >
                          <option value="">Ohne Kolonne</option>
                          {kolonnen.map((k) => (
                            <option key={k.id} value={k.id}>
                              {k.name}
                            </option>
                          ))}
                        </select>

                        <Button
                          size="sm"
                          variant={emp.is_active ? 'ghost' : 'secondary'}
                          disabled={busy}
                          onClick={() =>
                            void handlePatch(
                              emp,
                              { is_active: !emp.is_active },
                              emp.is_active ? `${emp.name} deaktiviert` : `${emp.name} aktiviert`
                            )
                          }
                        >
                          {emp.is_active ? 'Deaktivieren' : 'Aktivieren'}
                        </Button>
                      </div>
                    )}
                  </CardContent>
                </Card>
              );
            })}
          </div>
        )}
      </div>
    </MainLayout>
  );
};
