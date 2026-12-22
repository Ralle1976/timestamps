/**
 * MitarbeiterPage (/mitarbeiter)
 * Zentrale Mitarbeiter- & Rollenverwaltung (Admin):
 * - Mitarbeiter mit Rolle, Personalnummer, Abteilung, Kolonne und Stempelrecht
 * - Klarheit ueber die 2-seitige Verknuepfung:
 *   1) Mitarbeiter-Rolle (z. B. Kolonnenfuehrer vs. Mitarbeiter)
 *   2) Zuordnung als Fuehrer oder Mitglied in der jeweiligen Kolonne
 */
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  Camera,
  CheckCircle2,
  Filter,
  HelpCircle,
  LayoutGrid,
  Plus,
  Shield,
  SlidersHorizontal,
  Table2,
  Tag,
  UserCheck,
  Users,
  X,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { MainLayout } from '../layouts';
import { Button, Card, CardContent, CardHeader, CardTitle, EmployeeAvatar, ResizableMaximizeCanvas, Spinner } from '../components/common';
import {
  MitarbeiterDetailDrawer,
  type DrawerTab,
} from '../components/mitarbeiter/MitarbeiterDetailDrawer';
import { useAuth } from '../hooks';
import {
  createMitarbeiter,
  fetchQualifikationen,
  fetchZeitmodelle,
  getErrorMessage,
  getMitarbeiterListe,
  getMitarbeiterVoraussetzungen,
  getTeams,
  listMerkmalDefinitionen,
  listMerkmalWerte,
  updateMitarbeiter,
  uploadMitarbeiterFoto,
  type MerkmalDefinition,
  type MitarbeiterSummary,
  type VoraussetzungenResponse,
} from '../services';
import {
  ROLE_LABELS,
  type ErfassungsModus,
  type KolonneResponse,
  type Qualifikation,
  type UserRole,
  type Zeitmodell,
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
  const { user, isAdmin, isReadOnly } = useAuth();
  const readOnly = isReadOnly || user?.rolle === 'pruefer_readonly';
  const canViewPrivate = user?.rolle === 'admin' || user?.rolle === 'sachbearbeiter_lohn';
  const canBookAccounts = user?.rolle === 'admin' || user?.rolle === 'sachbearbeiter_lohn';

  const [rows, setRows] = useState<MitarbeiterSummary[]>([]);
  const [kolonnen, setKolonnen] = useState<KolonneResponse[]>([]);
  const [qualifikationen, setQualifikationen] = useState<Qualifikation[]>([]);
  const [zeitmodelle, setZeitmodelle] = useState<Zeitmodell[]>([]);
  const [voraussetzungen, setVoraussetzungen] = useState<VoraussetzungenResponse | null>(null);
  const [merkmalDefs, setMerkmalDefs] = useState<MerkmalDefinition[]>([]);
  const [merkmalWerteMap, setMerkmalWerteMap] = useState<
    Record<string, Record<string, string | boolean | null>>
  >({});

  const [loading, setLoading] = useState(true);
  const [includeInactive, setIncludeInactive] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [ansicht, setAnsicht] = useState<'karten' | 'tabelle'>('karten');

  // Filter & Spaltenauswahl
  const [suche, setSuche] = useState('');
  const [filterAbteilung, setFilterAbteilung] = useState('');
  const [filterRolle, setFilterRolle] = useState('');
  const [filterModus, setFilterModus] = useState('');
  const [merkmalFilter, setMerkmalFilter] = useState<Record<string, string>>({});
  const [extraSpalten, setExtraSpalten] = useState<string[]>(['namenskuerzel', 'qualifikation']);
  const [showSpaltenMenu, setShowSpaltenMenu] = useState(false);

  // Detail Drawer
  const [drawerEmployee, setDrawerEmployee] = useState<MitarbeiterSummary | null>(null);
  const [drawerTab, setDrawerTab] = useState<DrawerTab>('stammdaten');

  // Anlage-Formular (erweitert um Stammdaten & Voraussetzungs-Zuweisung)
  const [vorname, setVorname] = useState('');
  const [nachname, setNachname] = useState('');
  const [namenskuerzel, setNamenskuerzel] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [personalnummer, setPersonalnummer] = useState('');
  const [abteilung, setAbteilung] = useState('');
  const [stammabteilung, setStammabteilung] = useState('');
  const [telefon, setTelefon] = useState('');
  const [qualifikationId, setQualifikationId] = useState('');
  const [zeitmodellId, setZeitmodellId] = useState('');
  const [zeitmodellGueltigAb, setZeitmodellGueltigAb] = useState(
    () => new Date().toISOString().slice(0, 10)
  );
  const [eintrittsdatum, setEintrittsdatum] = useState(
    () => new Date().toISOString().slice(0, 10)
  );
  const [emailPrivat, setEmailPrivat] = useState('');
  const [telefonPrivat, setTelefonPrivat] = useState('');
  const [rolle, setRolle] = useState<UserRole>('mitarbeiter');
  const [erfassungsmodus, setErfassungsmodus] = useState<ErfassungsModus>('kommen_gehen');
  const [kolonneId, setKolonneId] = useState('');
  const [pendingFotoFile, setPendingFotoFile] = useState<File | null>(null);
  const [pendingFotoPreview, setPendingFotoPreview] = useState<string | null>(null);
  const [pendingFotoConsent, setPendingFotoConsent] = useState(true);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    if (!pendingFotoFile) {
      setPendingFotoPreview(null);
      return;
    }
    const url =
      typeof URL !== 'undefined' && typeof URL.createObjectURL === 'function'
        ? URL.createObjectURL(pendingFotoFile)
        : null;
    setPendingFotoPreview(url);
    return () => {
      if (url && typeof URL !== 'undefined' && typeof URL.revokeObjectURL === 'function') {
        URL.revokeObjectURL(url);
      }
    };
  }, [pendingFotoFile]);

  const ladeFolge = useRef(0);

  const loadData = useCallback(async () => {
    const folge = ++ladeFolge.current;
    setLoading(true);
    try {
      const [staff, teams, quals, zms, vor, defs, werte] = await Promise.all([
        getMitarbeiterListe(includeInactive),
        getTeams({ is_active: true }),
        fetchQualifikationen().catch(() => [] as Qualifikation[]),
        fetchZeitmodelle().catch(() => [] as Zeitmodell[]),
        getMitarbeiterVoraussetzungen().catch(() => null),
        listMerkmalDefinitionen({ ziel_typ: 'mitarbeiter' }).catch(() => [] as MerkmalDefinition[]),
        listMerkmalWerte('mitarbeiter').catch(() => []),
      ]);
      // A newer load started meanwhile: only its answers count.
      if (folge !== ladeFolge.current) return;
      setRows(staff);
      setKolonnen(teams);
      setQualifikationen(quals.filter((q) => q.is_active !== false));
      setZeitmodelle(zms.filter((z) => z.is_active));
      setVoraussetzungen(vor);
      setMerkmalDefs(defs);
      const valMap: Record<string, Record<string, string | boolean | null>> = {};
      for (const w of werte) {
        if (!valMap[w.entitaet_id]) valMap[w.entitaet_id] = {};
        valMap[w.entitaet_id][w.schluessel] =
          w.datentyp === 'boolean' ? Boolean(w.wert_bool) : w.wert_text ?? '';
      }
      setMerkmalWerteMap(valMap);
      setExtraSpalten((prev) => {
        const autoKeys = defs.filter((d) => d.vorne_anzeigen).map((d) => `m:${d.schluessel}`);
        const merged = new Set([...prev, ...autoKeys]);
        return Array.from(merged);
      });
    } catch (err) {
      if (folge === ladeFolge.current) toast.error(getErrorMessage(err));
    } finally {
      if (folge === ladeFolge.current) setLoading(false);
    }
  }, [includeInactive]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const kolonnenMap = useMemo(
    () => new Map(kolonnen.map((k) => [k.id, k.name])),
    [kolonnen]
  );
  const qualMap = useMemo(
    () => new Map(qualifikationen.map((q) => [q.id, q.name])),
    [qualifikationen]
  );
  const abteilungsListe = useMemo(() => {
    const set = new Set<string>();
    for (const r of rows) {
      if (r.abteilung) set.add(r.abteilung);
    }
    return Array.from(set).sort();
  }, [rows]);
  const filterbareMerkmale = useMemo(
    () => merkmalDefs.filter((d) => d.ist_filterrelevant && d.is_active),
    [merkmalDefs]
  );

  const gefilterteRows = useMemo(() => {
    const q = suche.trim().toLowerCase();
    return rows.filter((emp) => {
      if (q) {
        const hay = `${emp.name} ${emp.email} ${emp.personalnummer ?? ''} ${emp.namenskuerzel ?? ''} ${emp.abteilung ?? ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      if (filterAbteilung && emp.abteilung !== filterAbteilung) return false;
      if (filterRolle && emp.rolle !== filterRolle) return false;
      if (filterModus && (emp.erfassungsmodus ?? 'kommen_gehen') !== filterModus) return false;
      for (const def of filterbareMerkmale) {
        const fv = merkmalFilter[def.schluessel];
        if (!fv) continue;
        const empVals = merkmalWerteMap[emp.id] ?? {};
        const rawVal = empVals[def.schluessel];
        if (def.datentyp === 'boolean') {
          const expected = fv === 'true';
          if (Boolean(rawVal) !== expected) return false;
        } else if (def.datentyp === 'select') {
          if (String(rawVal ?? '') !== fv) return false;
        } else {
          if (!String(rawVal ?? '').toLowerCase().includes(fv.toLowerCase())) return false;
        }
      }
      return true;
    });
  }, [rows, suche, filterAbteilung, filterRolle, filterModus, filterbareMerkmale, merkmalFilter, merkmalWerteMap]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (creating) return;
    setCreating(true);
    const fotoToUpload = pendingFotoFile;
    const fotoConsentVal = pendingFotoConsent;
    try {
      const created = await createMitarbeiter({
        vorname: vorname.trim(),
        nachname: nachname.trim(),
        namenskuerzel: namenskuerzel.trim() || null,
        email: email.trim(),
        password,
        rolle,
        kolonne_id: kolonneId || null,
        qualifikation_id: qualifikationId || null,
        personalnummer: personalnummer.trim() || null,
        abteilung: abteilung.trim() || null,
        stammabteilung: stammabteilung.trim() || null,
        telefon: telefon.trim() || null,
        eintrittsdatum: eintrittsdatum || null,
        ...(canViewPrivate
          ? {
              email_privat: emailPrivat.trim() || null,
              telefon_privat: telefonPrivat.trim() || null,
            }
          : {}),
        zeitmodell_id: zeitmodellId || null,
        zeitmodell_gueltig_ab: zeitmodellId ? zeitmodellGueltigAb || undefined : undefined,
        erfasst_eigene_zeit: !BACKOFFICE_SET.has(rolle),
        erfassungsmodus,
      });
      if (fotoToUpload) {
        try {
          await uploadMitarbeiterFoto(created.id, fotoToUpload, fotoConsentVal);
          toast.success('Mitarbeiter inkl. Profilfoto angelegt');
        } catch (fotoErr) {
          toast.error(`Mitarbeiter angelegt, Foto-Upload fehlgeschlagen: ${getErrorMessage(fotoErr)}`);
        }
      } else {
        toast.success('Mitarbeiter angelegt');
      }
      setShowCreate(false);
      setPendingFotoFile(null);
      setPendingFotoConsent(true);
      setVorname('');
      setNachname('');
      setNamenskuerzel('');
      setEmail('');
      setPassword('');
      setPersonalnummer('');
      setAbteilung('');
      setStammabteilung('');
      setTelefon('');
      setQualifikationId('');
      setZeitmodellId('');
      setEmailPrivat('');
      setTelefonPrivat('');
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
            <div className="inline-flex overflow-hidden rounded-md border border-ink-border bg-surface">
              <button
                type="button"
                onClick={() => setAnsicht('karten')}
                className={
                  ansicht === 'karten'
                    ? 'inline-flex min-h-[44px] items-center gap-1.5 bg-primary-600 px-3 text-xs font-semibold text-primary-contrast'
                    : 'inline-flex min-h-[44px] items-center gap-1.5 px-3 text-xs font-medium text-ink hover:bg-surface-sunken'
                }
              >
                <LayoutGrid className="h-3.5 w-3.5" aria-hidden="true" />
                Karten
              </button>
              <button
                type="button"
                onClick={() => setAnsicht('tabelle')}
                className={
                  ansicht === 'tabelle'
                    ? 'inline-flex min-h-[44px] items-center gap-1.5 bg-primary-600 px-3 text-xs font-semibold text-primary-contrast'
                    : 'inline-flex min-h-[44px] items-center gap-1.5 px-3 text-xs font-medium text-ink hover:bg-surface-sunken'
                }
              >
                <Table2 className="h-3.5 w-3.5" aria-hidden="true" />
                Tabelle
              </button>
            </div>
            <label className="inline-flex min-h-[44px] cursor-pointer items-center gap-2 rounded-md border border-ink-border bg-surface px-3 py-2 text-xs font-medium text-ink">
              <input
                type="checkbox"
                checked={includeInactive}
                onChange={(e) => setIncludeInactive(e.target.checked)}
                className="h-4 w-4 rounded"
              />
              Inaktive zeigen
            </label>
            <Link
              to="/merkmale"
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-border bg-surface px-3 py-2 text-xs font-medium text-ink hover:bg-surface-sunken"
            >
              <Tag className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
              Merkmale
            </Link>
            {isAdmin && (
              <Button
                data-testid="new-mitarbeiter-btn"
                onClick={() => setShowCreate((v) => !v)}
              >
                <Plus className="me-1.5 h-4 w-4" aria-hidden="true" />
                Neuer Mitarbeiter
              </Button>
            )}
          </div>
        </div>

        {/* Voraussetzungs-Checkliste (Reihenfolge: Zeitmodell -> Qualifikation -> Mitarbeiter) */}
        {voraussetzungen && (
          <div
            data-testid="mitarbeiter-voraussetzungen-banner"
            className={
              voraussetzungen.bereit
                ? 'flex flex-wrap items-center justify-between gap-3 rounded-lg border border-success-600/40 bg-success-50 px-4 py-3 text-xs text-ink'
                : 'flex flex-wrap items-center justify-between gap-3 rounded-lg border border-warning-600/40 bg-warning-50 px-4 py-3 text-xs text-ink'
            }
          >
            <div className="flex items-center gap-2">
              {voraussetzungen.bereit ? (
                <CheckCircle2 className="h-4 w-4 shrink-0 text-success-600" aria-hidden="true" />
              ) : (
                <AlertCircle className="h-4 w-4 shrink-0 text-warning-600" aria-hidden="true" />
              )}
              <span>
                <strong>Voraussetzungen vor Mitarbeiteranlage:</strong>{' '}
                {voraussetzungen.zeitmodelle_count} Zeitmodelle · {voraussetzungen.qualifikationen_count}{' '}
                Qualifikationen · {voraussetzungen.kolonnen_count} Kolonnen
                {!voraussetzungen.bereit &&
                  ' — Bitte zuerst mindestens ein Zeitmodell anlegen.'}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Link to="/zeitmodelle" className="inline-flex min-h-[24px] items-center font-semibold underline">
                Zeitmodelle prüfen
              </Link>
              <Link to="/saetze" className="inline-flex min-h-[24px] items-center font-semibold underline">
                Qualifikationen
              </Link>
              <Link to="/merkmale" className="inline-flex min-h-[24px] items-center font-semibold underline">
                Merkmale verwalten
              </Link>
            </div>
          </div>
        )}

        {/* Rollen- & Kolonnen-Logik klar erklaert (auf Mobil kompakt eingeklappt) */}
        <Card variant="bordered" className="border-primary-600/25 bg-primary-50/40">
          <CardContent className="flex flex-col gap-2 py-3 text-xs text-ink sm:text-sm">
            <input id="kolonnen-hilfe-toggle" type="checkbox" className="peer sr-only" />
            <label
              htmlFor="kolonnen-hilfe-toggle"
              className="flex cursor-pointer items-center justify-between gap-2 font-semibold text-ink sm:cursor-default"
            >
              <span className="flex items-center gap-2">
                <HelpCircle className="h-4 w-4 shrink-0 text-primary-ink" aria-hidden="true" />
                <span>Wie wird jemand Kolonnenführer und wie wird jemand Mitglied einer Kolonne?</span>
              </span>
              <span className="shrink-0 text-xs font-medium text-primary-ink underline peer-checked:hidden sm:hidden">
                Details
              </span>
            </label>
            <ul className="hidden list-disc space-y-1 ps-5 text-xs text-ink-muted peer-checked:block sm:block">
              <li>
                <strong className="text-ink">Kolonnenführer:</strong> Hier die Rolle{' '}
                <code>Kolonnenführer</code> wählen <strong>und</strong> unter{' '}
                {readOnly ? (
                  <strong className="text-ink">Kolonnen &amp; Mitarbeiter</strong>
                ) : (
                  <Link to="/teams" className="font-medium text-primary-ink underline">
                    Kolonnen &amp; Mitarbeiter
                  </Link>
                )}{' '}
                als verantwortlichen Führer der Kolonne auswählen.
              </li>
              <li>
                <strong className="text-ink">Kolonnen-Mitglied:</strong> Entweder hier direkt die
                Haupt-Kolonne zuweisen oder unter{' '}
                {readOnly ? (
                  <strong className="text-ink">Kolonnen &amp; Mitarbeiter</strong>
                ) : (
                  <Link to="/teams" className="font-medium text-primary-ink underline">
                    Kolonnen &amp; Mitarbeiter
                  </Link>
                )}{' '}
                per Namensliste aufnehmen — beides hält die Mannschaftsliste automatisch synchron.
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
                    Startpasswort (mind. 8 Zeichen, Buchstaben + Zahlen) *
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
                    Aktuelle Abteilung
                  </label>
                  <input
                    id="ma-abt"
                    value={abteilung}
                    onChange={(e) => setAbteilung(e.target.value)}
                    placeholder="z. B. Hochbau, Tiefbau"
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="ma-stammabt" className="mb-1 block text-xs font-medium text-ink">
                    Stammabteilung
                  </label>
                  <input
                    id="ma-stammabt"
                    value={stammabteilung}
                    onChange={(e) => setStammabteilung(e.target.value)}
                    placeholder="z. B. Rohbau"
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="ma-kuerzel" className="mb-1 block text-xs font-medium text-ink">
                    Namenskürzel
                  </label>
                  <input
                    id="ma-kuerzel"
                    maxLength={16}
                    value={namenskuerzel}
                    onChange={(e) => setNamenskuerzel(e.target.value)}
                    placeholder="z. B. LB"
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="ma-qual" className="mb-1 block text-xs font-medium text-ink">
                    Qualifikation (optional)
                  </label>
                  <select
                    id="ma-qual"
                    value={qualifikationId}
                    onChange={(e) => setQualifikationId(e.target.value)}
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  >
                    <option value="">Keine Qualifikation</option>
                    {qualifikationen.map((q) => (
                      <option key={q.id} value={q.id}>
                        {q.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="ma-zeitmodell" className="mb-1 block text-xs font-medium text-ink">
                    Start-Zeitmodell (optional)
                  </label>
                  <select
                    id="ma-zeitmodell"
                    value={zeitmodellId}
                    onChange={(e) => setZeitmodellId(e.target.value)}
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  >
                    <option value="">Später zuweisen</option>
                    {zeitmodelle.map((z) => (
                      <option key={z.id} value={z.id}>
                        {z.name} ({z.typ})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="ma-zm-ab" className="mb-1 block text-xs font-medium text-ink">
                    Eintritt / gültig ab
                  </label>
                  <input
                    id="ma-zm-ab"
                    type="date"
                    value={zeitmodellId ? zeitmodellGueltigAb : eintrittsdatum}
                    onChange={(e) => {
                      setEintrittsdatum(e.target.value);
                      setZeitmodellGueltigAb(e.target.value);
                    }}
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="ma-tel" className="mb-1 block text-xs font-medium text-ink">
                    Telefon (Firma)
                  </label>
                  <input
                    id="ma-tel"
                    value={telefon}
                    onChange={(e) => setTelefon(e.target.value)}
                    className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                  />
                </div>
                {canViewPrivate && (
                  <>
                    <div>
                      <label htmlFor="ma-email-priv" className="mb-1 block text-xs font-medium text-ink">
                        E-Mail (Privat · nur Admin/Lohn)
                      </label>
                      <input
                        id="ma-email-priv"
                        type="email"
                        value={emailPrivat}
                        onChange={(e) => setEmailPrivat(e.target.value)}
                        className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                      />
                    </div>
                    <div>
                      <label htmlFor="ma-tel-priv" className="mb-1 block text-xs font-medium text-ink">
                        Telefon (Privat · nur Admin/Lohn)
                      </label>
                      <input
                        id="ma-tel-priv"
                        value={telefonPrivat}
                        onChange={(e) => setTelefonPrivat(e.target.value)}
                        className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-3 text-sm"
                      />
                    </div>
                  </>
                )}
                <div className="sm:col-span-2 lg:col-span-3 rounded-lg border border-ink-border bg-surface-canvas p-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-3">
                      {pendingFotoPreview ? (
                        <img
                          src={pendingFotoPreview}
                          alt="Profilfoto-Vorschau"
                          className="h-12 w-12 rounded-full border border-ink-border object-cover"
                        />
                      ) : (
                        <span className="inline-flex h-12 w-12 items-center justify-center rounded-full border border-ink-border bg-surface text-ink-muted">
                          <Camera className="h-5 w-5" aria-hidden="true" />
                        </span>
                      )}
                      <div>
                        <p className="text-xs font-semibold text-ink">
                          Profilfoto (optional · freiwillig gemäß Art. 6 Abs. 1 lit. a DSGVO)
                        </p>
                        <p className="text-[11px] text-ink-muted">
                          Keine Biometrie. JPEG/PNG/WebP bis 5 MB, EXIF/GPS werden serverseitig entfernt.
                        </p>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <label className="inline-flex min-h-[40px] cursor-pointer items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surface-sunken">
                        <Camera className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
                        <span>{pendingFotoFile ? 'Foto wechseln' : 'Foto wählen'}</span>
                        <input
                          type="file"
                          accept="image/jpeg,image/png,image/webp"
                          data-testid="create-ma-foto-input"
                          onChange={(e) => {
                            const f = e.target.files?.[0] ?? null;
                            e.target.value = '';
                            setPendingFotoFile(f);
                          }}
                          className="sr-only"
                        />
                      </label>
                      {pendingFotoFile && (
                        <button
                          type="button"
                          onClick={() => setPendingFotoFile(null)}
                          className="min-h-[40px] rounded-md border border-ink-border px-2.5 text-xs text-ink-muted hover:bg-surface"
                        >
                          Verwerfen
                        </button>
                      )}
                    </div>
                  </div>
                  {pendingFotoFile && (
                    <label className="mt-2 inline-flex cursor-pointer items-center gap-2 text-xs text-ink">
                      <input
                        type="checkbox"
                        checked={pendingFotoConsent}
                        onChange={(e) => setPendingFotoConsent(e.target.checked)}
                        className="h-3.5 w-3.5 accent-primary-600"
                      />
                      <span>Freiwillige Einwilligung des Mitarbeitenden zur Profilanzeige bestätigt</span>
                    </label>
                  )}
                </div>
                <div className="flex items-end sm:col-span-2 lg:col-span-3">
                  <Button type="submit" isLoading={creating} disabled={creating || (Boolean(pendingFotoFile) && !pendingFotoConsent)} className="w-full sm:w-auto">
                    Mitarbeiter speichern
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        )}

        {/* Such-, Filter- & Spaltenleiste */}
        <Card variant="bordered">
          <CardContent className="space-y-3 py-3">
            <div className="flex flex-wrap items-center gap-2.5">
              <input
                type="search"
                value={suche}
                onChange={(e) => setSuche(e.target.value)}
                placeholder="Suche nach Name, Kürzel, PNr., E-Mail..."
                className="min-h-[40px] flex-1 min-w-[200px] rounded-md border border-ink-border bg-surface px-3 text-sm text-ink"
              />
              <select
                aria-label="Nach Abteilung filtern"
                value={filterAbteilung}
                onChange={(e) => setFilterAbteilung(e.target.value)}
                className="min-h-[40px] rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              >
                <option value="">Alle Abteilungen</option>
                {abteilungsListe.map((abt) => (
                  <option key={abt} value={abt}>
                    {abt}
                  </option>
                ))}
              </select>
              <select
                aria-label="Nach Rolle filtern"
                value={filterRolle}
                onChange={(e) => setFilterRolle(e.target.value)}
                className="min-h-[40px] rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              >
                <option value="">Alle Rollen</option>
                {ROLLEN.map((r) => (
                  <option key={r} value={r}>
                    {ROLE_LABELS[r]}
                  </option>
                ))}
              </select>
              <select
                aria-label="Nach Erfassungsmodus filtern"
                value={filterModus}
                onChange={(e) => setFilterModus(e.target.value)}
                className="min-h-[40px] rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              >
                <option value="">Alle Stempelmodi</option>
                {ERFASSUNGSMODUS_OPTIONEN.map((m) => (
                  <option key={m} value={m}>
                    {ERFASSUNGSMODUS_LABELS[m]}
                  </option>
                ))}
              </select>
              <div className="relative">
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => setShowSpaltenMenu((v) => !v)}
                >
                  <SlidersHorizontal className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
                  Spalten ({extraSpalten.length})
                </Button>
                {showSpaltenMenu && (
                  <div className="absolute right-0 z-20 mt-1 w-60 rounded-lg border border-ink-border bg-surface p-3 shadow-lg">
                    <div className="mb-2 text-xs font-semibold text-ink">Tabellen-/Kartenspalten</div>
                    {[
                      { id: 'namenskuerzel', label: 'Namenskürzel' },
                      { id: 'stammabteilung', label: 'Stammabteilung' },
                      { id: 'qualifikation', label: 'Qualifikation' },
                      { id: 'telefon', label: 'Telefon (Firma)' },
                      ...merkmalDefs.map((d) => ({
                        id: `m:${d.schluessel}`,
                        label: d.bezeichnung,
                      })),
                    ].map((col) => (
                      <label
                        key={col.id}
                        className="flex min-h-[32px] cursor-pointer items-center gap-2 text-xs text-ink"
                      >
                        <input
                          type="checkbox"
                          checked={extraSpalten.includes(col.id)}
                          onChange={(e) => {
                            setExtraSpalten((prev) =>
                              e.target.checked ? [...prev, col.id] : prev.filter((x) => x !== col.id)
                            );
                          }}
                          className="h-3.5 w-3.5 accent-primary-600"
                        />
                        {col.label}
                      </label>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {filterbareMerkmale.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 border-t border-ink-border pt-2.5">
                <span className="inline-flex items-center gap-1 text-xs font-medium text-ink-muted">
                  <Filter className="h-3.5 w-3.5" aria-hidden="true" />
                  Merkmal-Filter:
                </span>
                {filterbareMerkmale.map((d) =>
                  d.datentyp === 'select' ? (
                    <select
                      key={d.id}
                      aria-label={`Filter ${d.bezeichnung}`}
                      value={merkmalFilter[d.schluessel] ?? ''}
                      onChange={(e) =>
                        setMerkmalFilter((prev) => ({ ...prev, [d.schluessel]: e.target.value }))
                      }
                      className="min-h-[36px] rounded-md border border-ink-border bg-surface px-2 text-xs text-ink"
                    >
                      <option value="">{d.bezeichnung}: Alle</option>
                      {(d.optionen || []).map((opt) => (
                        <option key={opt} value={opt}>
                          {d.bezeichnung}: {opt}
                        </option>
                      ))}
                    </select>
                  ) : d.datentyp === 'boolean' ? (
                    <select
                      key={d.id}
                      aria-label={`Filter ${d.bezeichnung}`}
                      value={merkmalFilter[d.schluessel] ?? ''}
                      onChange={(e) =>
                        setMerkmalFilter((prev) => ({ ...prev, [d.schluessel]: e.target.value }))
                      }
                      className="min-h-[36px] rounded-md border border-ink-border bg-surface px-2 text-xs text-ink"
                    >
                      <option value="">{d.bezeichnung}: Alle</option>
                      <option value="true">{d.bezeichnung}: Ja</option>
                      <option value="false">{d.bezeichnung}: Nein</option>
                    </select>
                  ) : (
                    <input
                      key={d.id}
                      type="text"
                      placeholder={`${d.bezeichnung} filtern`}
                      value={merkmalFilter[d.schluessel] ?? ''}
                      onChange={(e) =>
                        setMerkmalFilter((prev) => ({ ...prev, [d.schluessel]: e.target.value }))
                      }
                      className="min-h-[36px] w-40 rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
                    />
                  )
                )}
              </div>
            )}
          </CardContent>
        </Card>

        {loading ? (
          <div className="flex justify-center py-10">
            <Spinner />
          </div>
        ) : ansicht === 'tabelle' ? (
          <ResizableMaximizeCanvas
            storageKey="mitarbeiter-tabelle"
            title="Mitarbeitertabelle"
            subtitle={`${gefilterteRows.length} Mitarbeiter`}
            isPrimary
          >
            <div className="overflow-x-auto rounded-lg border border-ink-border bg-surface">
            <table className="min-w-full divide-y divide-ink-border text-sm">
              <thead className="bg-surface-sunken text-left text-xs font-semibold text-ink-muted">
                <tr>
                  <th className="px-3 py-2.5">Name</th>
                  {extraSpalten.includes('namenskuerzel') && <th className="px-3 py-2.5">Kürzel</th>}
                  <th className="px-3 py-2.5">PNr.</th>
                  <th className="px-3 py-2.5">Abteilung</th>
                  {extraSpalten.includes('stammabteilung') && <th className="px-3 py-2.5">Stammabt.</th>}
                  {extraSpalten.includes('qualifikation') && <th className="px-3 py-2.5">Qualifikation</th>}
                  <th className="px-3 py-2.5">Rolle &amp; Modus</th>
                  {extraSpalten.includes('telefon') && <th className="px-3 py-2.5">Telefon</th>}
                  {merkmalDefs
                    .filter((d) => extraSpalten.includes(`m:${d.schluessel}`))
                    .map((d) => (
                      <th key={d.id} className="px-3 py-2.5">
                        {d.bezeichnung}
                      </th>
                    ))}
                  <th className="px-3 py-2.5 text-right">Akte / Konten / Rechte</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-border">
                {gefilterteRows.map((emp) => {
                  const vals = merkmalWerteMap[emp.id] ?? {};
                  return (
                    <tr
                      key={emp.id}
                      className={!emp.is_active ? 'bg-surface-sunken/50 opacity-65' : 'hover:bg-surface-sunken/60'}
                    >
                      <td className="px-3 py-2.5">
                        <div className="flex items-center gap-2.5">
                          <EmployeeAvatar
                            mitarbeiterId={emp.id}
                            name={emp.name}
                            namenskuerzel={emp.namenskuerzel}
                            hatFoto={Boolean(emp.hat_foto)}
                            fotoVersion={emp.foto_einwilligung_am ?? String(Boolean(emp.hat_foto))}
                            size="sm"
                          />
                          <div>
                            <div className="font-semibold text-ink">{emp.name}</div>
                            <div className="text-xs text-ink-muted">{emp.email}</div>
                          </div>
                        </div>
                      </td>
                      {extraSpalten.includes('namenskuerzel') && (
                        <td className="px-3 py-2.5 font-mono text-xs text-ink">
                          {emp.namenskuerzel || '—'}
                        </td>
                      )}
                      <td className="px-3 py-2.5 font-mono text-xs text-ink">
                        {emp.personalnummer || '—'}
                      </td>
                      <td className="px-3 py-2.5 text-xs text-ink">{emp.abteilung || '—'}</td>
                      {extraSpalten.includes('stammabteilung') && (
                        <td className="px-3 py-2.5 text-xs text-ink">{emp.stammabteilung || '—'}</td>
                      )}
                      {extraSpalten.includes('qualifikation') && (
                        <td className="px-3 py-2.5 text-xs text-ink">
                          {(emp.qualifikation_id && qualMap.get(emp.qualifikation_id)) || '—'}
                        </td>
                      )}
                      <td className="px-3 py-2.5 text-xs text-ink">
                        <div>{ROLE_LABELS[emp.rolle] ?? emp.rolle}</div>
                        <div className="text-ink-muted">
                          {emp.erfasst_eigene_zeit
                            ? ERFASSUNGSMODUS_LABELS[emp.erfassungsmodus ?? 'kommen_gehen']
                            : 'Ohne Stempelkonto'}
                        </div>
                      </td>
                      {extraSpalten.includes('telefon') && (
                        <td className="px-3 py-2.5 text-xs text-ink">{emp.telefon || '—'}</td>
                      )}
                      {merkmalDefs
                        .filter((d) => extraSpalten.includes(`m:${d.schluessel}`))
                        .map((d) => (
                          <td key={d.id} className="px-3 py-2.5 text-xs text-ink">
                            {d.datentyp === 'boolean'
                              ? vals[d.schluessel]
                                ? 'Ja'
                                : 'Nein'
                              : String(vals[d.schluessel] || '—')}
                          </td>
                        ))}
                      <td className="px-3 py-2.5 text-right">
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => {
                            setDrawerTab('stammdaten');
                            setDrawerEmployee(emp);
                          }}
                        >
                          Details / Historie / Konten
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            </div>
          </ResizableMaximizeCanvas>
        ) : (
          <div className="grid grid-cols-1 gap-3">
            {gefilterteRows.map((emp) => {
              const busy = busyId === emp.id;
              const vals = merkmalWerteMap[emp.id] ?? {};
              return (
                <Card key={emp.id} variant="bordered" className={!emp.is_active ? 'opacity-65' : ''}>
                  <CardContent className="flex flex-col gap-3 py-4 lg:flex-row lg:items-center lg:justify-between">
                    <div className="flex min-w-0 items-start gap-3">
                      <EmployeeAvatar
                        mitarbeiterId={emp.id}
                        name={emp.name}
                        namenskuerzel={emp.namenskuerzel}
                        hatFoto={Boolean(emp.hat_foto)}
                        fotoVersion={emp.foto_einwilligung_am ?? String(Boolean(emp.hat_foto))}
                        size="md"
                      />
                      <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-base font-semibold text-ink">{emp.name}</span>
                        {emp.namenskuerzel && (
                          <span className="rounded bg-surface-sunken px-1.5 py-0.5 font-mono text-xs font-medium text-ink">
                            {emp.namenskuerzel}
                          </span>
                        )}
                        {emp.personalnummer && (
                          <span className="rounded bg-surface-sunken px-2 py-0.5 text-xs font-medium tabular-nums text-ink-muted">
                            #{emp.personalnummer}
                          </span>
                        )}
                        <span className="inline-flex items-center gap-1 rounded border border-ink-border bg-surface-canvas px-2 py-0.5 text-xs font-medium text-ink">
                          <Shield className="h-3 w-3 text-primary-ink" aria-hidden="true" />
                          {ROLE_LABELS[emp.rolle] ?? emp.rolle}
                        </span>
                        {emp.qualifikation_id && qualMap.has(emp.qualifikation_id) && (
                          <span className="rounded bg-surface-sunken px-2 py-0.5 text-xs text-ink">
                            {qualMap.get(emp.qualifikation_id)}
                          </span>
                        )}
                        {emp.kolonne_id && (
                          <span className="inline-flex items-center gap-1 rounded bg-primary-50 px-2 py-0.5 text-xs font-medium text-primary-ink">
                            <Users className="h-3 w-3" aria-hidden="true" />
                            {kolonnenMap.get(emp.kolonne_id) ?? 'Kolonne'}
                          </span>
                        )}
                        {emp.erfasst_eigene_zeit && (
                          <>
                            <span className="inline-flex items-center gap-1 rounded bg-success-50 px-2 py-0.5 text-xs font-medium text-success-600">
                              <UserCheck className="h-3 w-3" aria-hidden="true" />
                              Stempelt selbst
                            </span>
                            <span className="inline-flex items-center gap-1 rounded border border-primary-600/30 bg-primary-50 px-2 py-0.5 text-xs font-medium text-primary-ink">
                              {ERFASSUNGSMODUS_LABELS[emp.erfassungsmodus ?? 'kommen_gehen']}
                            </span>
                          </>
                        )}
                        {merkmalDefs
                          .filter((d) => extraSpalten.includes(`m:${d.schluessel}`) && vals[d.schluessel])
                          .map((d) => (
                            <span
                              key={d.id}
                              className="rounded border border-ink-border bg-surface-sunken px-2 py-0.5 text-xs text-ink"
                            >
                              {d.bezeichnung}:{' '}
                              {d.datentyp === 'boolean' ? 'Ja' : String(vals[d.schluessel])}
                            </span>
                          ))}
                      </div>
                      <p className="truncate text-xs text-ink-muted">
                        {emp.email}
                        {emp.abteilung ? ` · ${emp.abteilung}` : ''}
                        {emp.stammabteilung && emp.stammabteilung !== emp.abteilung
                          ? ` (Stamm: ${emp.stammabteilung})`
                          : ''}
                      </p>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => {
                          setDrawerTab('stammdaten');
                          setDrawerEmployee(emp);
                        }}
                      >
                        Details / Konten / Rechte
                      </Button>
                      {isAdmin && (
                        <>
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
                            variant="secondary"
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
                        </>
                      )}
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        )}
      </div>

      {drawerEmployee && (
        <MitarbeiterDetailDrawer
          employee={drawerEmployee}
          initialTab={drawerTab}
          qualifikationen={qualifikationen}
          canEdit={isAdmin}
          canViewPrivate={canViewPrivate}
          canEditPermissions={isAdmin}
          canBookAccounts={canBookAccounts}
          onClose={() => setDrawerEmployee(null)}
          onUpdated={(updated) => {
            setDrawerEmployee(updated);
            void loadData();
          }}
        />
      )}
    </MainLayout>
  );
};
