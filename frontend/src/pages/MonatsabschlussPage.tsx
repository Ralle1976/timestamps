/**
 * MonatsabschlussPage — D6 Monatsabschluss, R8-Abschlussgate, Nachberechnungen,
 * Festgehalt-Doppelzahlungs-Schutz, DATEV LODAS/LuG & GoBD Z1/Z2/Z3 Archiv.
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import {
  AlertTriangle,
  Archive,
  CheckCircle2,
  Download,
  FileCheck,
  FileSpreadsheet,
  Lock,
  Plus,
  ShieldCheck,
} from 'lucide-react';
import { MainLayout } from '../layouts';
import { BereichsHistorieButton } from '../components/audit';
import {
  BereichsLeitfaden,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  ErrorBanner,
  ResizableMaximizeCanvas,
} from '../components/common';
import { useAuth, useJahrFeld } from '../hooks';
import { getErrorMessage, saveAnalyticsExport } from '../services';
import {
  ladeLaufDatei,
  ladeStandardIni,
  ladeVorschau,
  starteLauf,
} from '../services/integrationService';
import {
  downloadGobdZ1Z2Z3Zip,
  getCheckliste,
  getPeriodeCockpit,
  getStatus,
  patchFestgehalt,
  postFestschreibung,
  postFreigabe,
  postPruefung,
  postRetroDelta,
  type Checkliste,
  type MonatsStatus,
  type PeriodeStatus,
  type PeriodenCockpit,
  type PeriodenCockpitZeile,
} from '../services/monatsabschlussService';
import type { LohnExportVorschau } from '../types/integration';
import {
  arbzgZeilenKey,
  isArbzgZeileBestaetigt,
  setArbzgZeileBestaetigt,
  type ArbzgRowConfirmationMap,
} from './monatsabschlussUtils';

export interface CockpitRowActionsProps {
  zeile: PeriodenCockpitZeile;
  monat: number;
  canWriteLohn: boolean;
  inlineOffen: boolean;
  arbzgOkByRow: ArbzgRowConfirmationMap;
  busy: string | null;
  alignEnd?: boolean;
  prefix?: string;
  onToggleCheckliste: (zeile: PeriodenCockpitZeile) => void;
  onToggleArbzg: (userId: string, monat: number, checked: boolean) => void;
  onPruefen: (zeile: PeriodenCockpitZeile) => void;
  onFestschreiben: (zeile: PeriodenCockpitZeile) => void;
}

export const CockpitRowActions: React.FC<CockpitRowActionsProps> = ({
  zeile: z,
  monat,
  canWriteLohn,
  inlineOffen,
  arbzgOkByRow,
  busy,
  alignEnd = true,
  prefix = 'd6',
  onToggleCheckliste,
  onToggleArbzg,
  onPruefen,
  onFestschreiben,
}) => {
  const rowArbzgOk = isArbzgZeileBestaetigt(arbzgOkByRow, z.user_id, monat);
  const lockBlocked = z.r8_blocker_count > 0 || z.stufe !== 'vorgesetzt' || !canWriteLohn;
  const rowKey = arbzgZeilenKey(z.user_id, monat);
  return (
    <div className={`inline-flex flex-wrap items-center gap-1.5 ${alignEnd ? 'justify-end' : 'justify-start'}`}>
      {canWriteLohn && (
        <Button
          variant="ghost"
          size="sm"
          aria-expanded={inlineOffen}
          disabled={busy === `checkliste-${z.user_id}`}
          onClick={() => onToggleCheckliste(z)}
        >
          {inlineOffen ? 'Checkliste schließen' : 'Checkliste'}
        </Button>
      )}
      {canWriteLohn && z.stufe === 'mitarbeiter' && (
        <>
          <label className="inline-flex min-h-[36px] cursor-pointer items-center gap-1.5 rounded border border-ink-border bg-surface-canvas px-2 py-1 text-xs text-ink">
            <input
              type="checkbox"
              data-testid={`${prefix}-arbzg-check-${rowKey}`}
              checked={rowArbzgOk}
              onChange={(e) => onToggleArbzg(z.user_id, monat, e.target.checked)}
              className="h-6 w-6 shrink-0 accent-primary-600"
            />
            <span>ArbZG-Hinweise geprüft</span>
          </label>
          <Button
            variant="secondary"
            size="sm"
            data-testid={`${prefix}-pruefen-btn-${rowKey}`}
            disabled={busy === `pruefung-${z.user_id}` || !rowArbzgOk}
            title={
              !rowArbzgOk
                ? 'Bitte zuerst „ArbZG-Hinweise geprüft“ für diese Zeile bestätigen'
                : 'Vorgesetzten-Prüfung abschließen'
            }
            onClick={() => onPruefen(z)}
          >
            Prüfen
          </Button>
        </>
      )}
      {z.stufe !== 'lohn' && (
        <Button
          variant="success"
          size="sm"
          disabled={lockBlocked || busy === `fest-${z.user_id}`}
          title={
            z.r8_blocker_count > 0
              ? 'Blocker müssen zuerst geklärt werden'
              : z.stufe !== 'vorgesetzt'
                ? 'Erfordert Mitarbeiter-Freigabe & Vorgesetzten-Prüfung'
                : 'Monat GoBD-festschreiben'
          }
          onClick={() => onFestschreiben(z)}
        >
          Monat GoBD-festschreiben
        </Button>
      )}
    </div>
  );
};

const STUFE_LABEL: Record<string, string> = {
  keine: 'Offen',
  mitarbeiter: 'Mitarbeiter freigegeben',
  vorgesetzt: 'Vorgesetzt geprüft',
  lohn: 'GoBD festgeschrieben',
};

const PERIODE_BADGE: Record<PeriodeStatus, { label: string; cls: string }> = {
  OPEN: {
    label: 'Offen',
    cls: 'border-ink-border bg-surface-canvas text-ink-muted',
  },
  REVIEW_LOCKED: {
    label: 'Vorgesetzt geprüft',
    cls: 'border-warning-600/35 bg-warning-50 text-warning-600',
  },
  CLOSED_GOBD: {
    label: 'GoBD festgeschrieben',
    cls: 'border-success-600/40 bg-success-50 text-success-600',
  },
};

const BLOCKER_LINK: Record<string, { label: string; to: string }> = {
  auto_pause_ungeklaert: { label: 'Auto-Pause in Inbox klären', to: '/inbox' },
  offene_nachbearbeitung: { label: 'Nachbearbeitung in Inbox prüfen', to: '/inbox' },
  milog_unterschritten: { label: 'Tarifsatz / Mindestlohn prüfen', to: '/saetze' },
  offene_korrektur: { label: 'Korrekturen prüfen', to: '/korrekturen' },
  offener_antrag: { label: 'Anträge prüfen', to: '/antraege' },
};

const MONAT_NAMEN = [
  'Januar',
  'Februar',
  'März',
  'April',
  'Mai',
  'Juni',
  'Juli',
  'August',
  'September',
  'Oktober',
  'November',
  'Dezember',
];

function monatsgrenzenIso(jahr: number, monat: number): { von: string; bis: string } {
  const m = String(monat).padStart(2, '0');
  const letzter = new Date(jahr, monat, 0).getDate();
  return {
    von: `${jahr}-${m}-01`,
    bis: `${jahr}-${m}-${String(letzter).padStart(2, '0')}`,
  };
}

export const MonatsabschlussPage: React.FC = () => {
  const { user, canStampTime } = useAuth();
  const canViewCockpit = ['admin', 'sachbearbeiter_lohn', 'pruefer_readonly'].includes(
    user?.rolle ?? ''
  );
  const canWriteLohn = ['admin', 'sachbearbeiter_lohn'].includes(user?.rolle ?? '');

  const { jahr, jahrText, onJahrChange, onJahrBlur } = useJahrFeld();
  const [monat, setMonat] = useState(() => new Date().getMonth() + 1);
  const [status, setStatus] = useState<MonatsStatus | null>(null);
  const [cockpit, setCockpit] = useState<PeriodenCockpit | null>(null);
  const [checkliste, setCheckliste] = useState<Checkliste | null>(null);
  const [checklisteUserId, setChecklisteUserId] = useState<string | null>(null);
  const [checklisteName, setChecklisteName] = useState<string>('');
  const [vorschau, setVorschau] = useState<LohnExportVorschau | null>(null);
  const [vorschauAlle, setVorschauAlle] = useState(false);
  const [arbzgOkByRow, setArbzgOkByRow] = useState<ArbzgRowConfirmationMap>({});
  const [kommentar, setKommentar] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');

  // Nachberechnungs-Delta Formular
  const [showRetroForm, setShowRetroForm] = useState(false);
  const [retroUserId, setRetroUserId] = useState('');
  const [retroUrsprungJahr, setRetroUrsprungJahr] = useState(() => new Date().getFullYear());
  const [retroUrsprungMonat, setRetroUrsprungMonat] = useState(() =>
    Math.max(1, new Date().getMonth())
  );
  const [retroDatum, setRetroDatum] = useState(() => {
    const j = new Date().getFullYear();
    const m = String(Math.max(1, new Date().getMonth())).padStart(2, '0');
    return `${j}-${m}-15`;
  });
  const [retroLohnart, setRetroLohnart] = useState('1001');
  const [retroStunden, setRetroStunden] = useState('2.00');
  const [retroGrund, setRetroGrund] = useState('');

  const laden = useCallback(async () => {
    setError('');
    try {
      setStatus(await getStatus(jahr));
      if (canViewCockpit) {
        const cp = await getPeriodeCockpit(jahr, monat);
        setCockpit(cp);
        if (cp.zeilen.length > 0 && !retroUserId) {
          setRetroUserId(cp.zeilen[0].user_id);
        }
      }
    } catch (e) {
      setStatus(null);
      setCockpit(null);
      setError(getErrorMessage(e));
    }
  }, [jahr, monat, canViewCockpit, retroUserId]);

  useEffect(() => {
    void laden();
  }, [laden]);

  useEffect(() => {
    setArbzgOkByRow({});
  }, [jahr]);

  const metrics = useMemo(() => {
    const zeilen = cockpit?.zeilen ?? [];
    const openCount = zeilen.filter((z) => z.periode_status === 'OPEN').length;
    const reviewCount = zeilen.filter((z) => z.periode_status === 'REVIEW_LOCKED').length;
    const closedCount = zeilen.filter((z) => z.periode_status === 'CLOSED_GOBD').length;
    const totalBlockers = zeilen.reduce((acc, z) => acc + z.r8_blocker_count, 0);
    return {
      total: zeilen.length,
      openCount,
      reviewCount,
      closedCount,
      totalBlockers,
      gateReady: zeilen.length > 0 && totalBlockers === 0,
    };
  }, [cockpit]);

  const freigeben = useCallback(
    async (mon: number) => {
      setBusy(`freigabe-${mon}`);
      setError('');
      setInfo('');
      try {
        await postFreigabe(jahr, mon, kommentar || undefined);
        setKommentar('');
        setInfo(`Monat ${mon}/${jahr} freigegeben.`);
        await laden();
      } catch (e) {
        setError(getErrorMessage(e));
      } finally {
        setBusy(null);
      }
    },
    [jahr, kommentar, laden]
  );

  const checklisteZeigen = useCallback(
    async (zeile: PeriodenCockpitZeile) => {
      if (checklisteUserId === zeile.user_id && checkliste) {
        setChecklisteUserId(null);
        setCheckliste(null);
        return;
      }
      setBusy(`checkliste-${zeile.user_id}`);
      setError('');
      try {
        const cl = await getCheckliste(zeile.user_id, jahr, monat);
        setChecklisteUserId(zeile.user_id);
        setCheckliste(cl);
        setChecklisteName(zeile.name);
      } catch (e) {
        setError(getErrorMessage(e));
      } finally {
        setBusy(null);
      }
    },
    [checklisteUserId, checkliste, jahr, monat]
  );

  const pruefen = useCallback(
    async (zeile: PeriodenCockpitZeile) => {
      const rowArbzgOk = isArbzgZeileBestaetigt(arbzgOkByRow, zeile.user_id, monat);
      setBusy(`pruefung-${zeile.user_id}`);
      setError('');
      setInfo('');
      try {
        const aktiveCl =
          checklisteUserId === zeile.user_id && checkliste
            ? checkliste
            : await getCheckliste(zeile.user_id, jahr, monat);
        if (checklisteUserId !== zeile.user_id || !checkliste) {
          setChecklisteUserId(zeile.user_id);
          setCheckliste(aktiveCl);
          setChecklisteName(zeile.name);
        }
        if (!aktiveCl.ok || (aktiveCl.arbzg_anzahl > 0 && !rowArbzgOk)) {
          toast('Bitte prüfen und bestätigen Sie die offenen Hinweise direkt unter der Zeile.', {
            icon: 'ℹ️',
          });
          return;
        }
        await postPruefung(zeile.user_id, jahr, monat, rowArbzgOk);
        setInfo(`Vorgesetzten-Prüfung für ${zeile.name} abgeschlossen.`);
        setChecklisteUserId(null);
        setCheckliste(null);
        await laden();
      } catch (e) {
        setError(getErrorMessage(e));
      } finally {
        setBusy(null);
      }
    },
    [arbzgOkByRow, checklisteUserId, checkliste, jahr, monat, laden]
  );

  const festschreiben = useCallback(
    async (zeile: PeriodenCockpitZeile) => {
      setBusy(`fest-${zeile.user_id}`);
      setError('');
      setInfo('');
      try {
        await postFestschreibung(zeile.user_id, jahr, monat);
        setInfo(`Monat ${monat}/${jahr} für ${zeile.name} GoBD-festgeschrieben.`);
        await laden();
      } catch (e) {
        setError(getErrorMessage(e));
      } finally {
        setBusy(null);
      }
    },
    [jahr, monat, laden]
  );

  const toggleFestgehalt = useCallback(
    async (zeile: PeriodenCockpitZeile) => {
      setBusy(`festgehalt-${zeile.user_id}`);
      setError('');
      try {
        await patchFestgehalt(zeile.user_id, !zeile.ist_festgehalt);
        toast.success(
          `${zeile.name}: Festgehalt-Schutz ${!zeile.ist_festgehalt ? 'aktiviert' : 'deaktiviert'}.`
        );
        await laden();
      } catch (e) {
        toast.error(getErrorMessage(e));
      } finally {
        setBusy(null);
      }
    },
    [laden]
  );

  const handleVorschau = async (profil: 'DATEV_LODAS' | 'DATEV_LUG' | 'LEXWARE') => {
    setBusy(`vorschau-${profil}`);
    setError('');
    try {
      const { von } = monatsgrenzenIso(jahr, monat);
      const res = await ladeVorschau({
        profil,
        zeitraum: 'monat',
        stichtag: von,
        modus: 'DELTA',
        mit_abwesenheiten: true,
      });
      setVorschauAlle(false);
      setVorschau(res);
      toast.success(`Vorschau ${profil} geladen (${res.positionen.length} Positionen).`);
    } catch (e) {
      toast.error(getErrorMessage(e));
    } finally {
      setBusy(null);
    }
  };

  const handleExportDownload = async (profil: 'DATEV_LODAS' | 'DATEV_LUG' | 'LEXWARE') => {
    setBusy(`export-${profil}`);
    setError('');
    try {
      const { von } = monatsgrenzenIso(jahr, monat);
      const lauf = await starteLauf({
        profil,
        zeitraum: 'monat',
        stichtag: von,
        modus: 'DELTA',
        mit_abwesenheiten: true,
      });
      if (lauf.batch_id) {
        const fn = await ladeLaufDatei(lauf.batch_id);
        if (profil === 'DATEV_LUG') {
          await ladeStandardIni(lauf.batch_id);
        }
        toast.success(`Lohn-Export gespeichert: ${fn}`);
      } else {
        await saveAnalyticsExport('datev', {
          zeitraum: 'monat',
          stichtag: von,
        });
        toast.success('DATEV Lohnarten-CSV heruntergeladen.');
      }
    } catch (e) {
      toast.error(getErrorMessage(e));
    } finally {
      setBusy(null);
    }
  };

  const handleGobdZip = async () => {
    setBusy('gobd-zip');
    try {
      const { von, bis } = monatsgrenzenIso(jahr, monat);
      const fn = await downloadGobdZ1Z2Z3Zip(von, bis);
      toast.success(`Betriebsprüfungs-Paket gespeichert: ${fn}`);
    } catch (e) {
      toast.error(getErrorMessage(e));
    } finally {
      setBusy(null);
    }
  };

  const handleCreateRetroDelta = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!retroUserId || retroGrund.trim().length < 5) {
      toast.error('Bitte Mitarbeiter und Begründung (mind. 5 Zeichen) angeben.');
      return;
    }
    setBusy('retro-create');
    try {
      await postRetroDelta({
        user_id: retroUserId,
        ursprung_jahr: retroUrsprungJahr,
        ursprung_monat: retroUrsprungMonat,
        ziel_jahr: jahr,
        ziel_monat: monat,
        datum: retroDatum,
        lohnart: retroLohnart,
        stunden_delta: Number(retroStunden),
        grund: retroGrund.trim(),
      });
      toast.success('Nachberechnungs-Delta verbucht.');
      setRetroGrund('');
      setShowRetroForm(false);
      await laden();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const renderFestgehaltToggle = (z: PeriodenCockpitZeile) => (
    <button
      type="button"
      disabled={!canWriteLohn || busy === `festgehalt-${z.user_id}`}
      onClick={() => void toggleFestgehalt(z)}
      className={`inline-flex min-h-[44px] sm:min-h-[28px] items-center gap-1 rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${
        z.ist_festgehalt
          ? 'border-primary-300 bg-primary-50 text-primary-ink'
          : 'border-ink-border bg-surface text-ink-muted hover:bg-surface-canvas'
      } disabled:opacity-60`}
    >
      <ShieldCheck className="h-3 w-3" aria-hidden="true" />
      {z.ist_festgehalt ? 'Festgehalt-Schutz aktiv' : 'Stundenlohn'}
    </button>
  );

  const renderBlockerInfo = (z: PeriodenCockpitZeile) =>
    z.r8_blocker_count === 0 ? (
      <span className="text-xs font-medium text-success-600">0 Blocker</span>
    ) : (
      <div className="space-y-1">
        <span className="inline-flex items-center gap-1 text-xs font-semibold text-danger-600">
          <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
          {z.r8_blocker_count} offen
        </span>
        <div className="flex flex-wrap gap-1">
          {z.r8_blocker_codes.map((code) => {
            const target = BLOCKER_LINK[code];
            return target ? (
              <Link
                key={code}
                to={target.to}
                className="inline-flex min-h-[44px] sm:min-h-[24px] items-center rounded bg-danger-50 px-2 py-0.5 text-[11px] font-medium text-danger-600 underline"
              >
                {target.label}
              </Link>
            ) : null;
          })}
        </div>
      </div>
    );

  const renderRowActions = (z: PeriodenCockpitZeile, alignEnd = true, prefix = 'd6') => (
    <CockpitRowActions
      zeile={z}
      monat={monat}
      canWriteLohn={canWriteLohn}
      inlineOffen={checklisteUserId === z.user_id && checkliste !== null}
      arbzgOkByRow={arbzgOkByRow}
      busy={busy}
      alignEnd={alignEnd}
      prefix={prefix}
      onToggleCheckliste={(zeile) => void checklisteZeigen(zeile)}
      onToggleArbzg={(uid, m, checked) =>
        setArbzgOkByRow((prev) => setArbzgZeileBestaetigt(prev, uid, m, checked))
      }
      onPruefen={(zeile) => void pruefen(zeile)}
      onFestschreiben={(zeile) => void festschreiben(zeile)}
    />
  );

  const renderInlineCheckliste = (z: PeriodenCockpitZeile, testId: string) => {
    if (!(checklisteUserId === z.user_id && checkliste !== null)) return null;
    const rowArbzgOk = isArbzgZeileBestaetigt(arbzgOkByRow, z.user_id, monat);
    return (
      <div
        data-testid={testId}
        className="rounded border border-ink-border bg-surface p-3 text-sm"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="flex flex-wrap items-center gap-2 font-semibold text-ink">
            {checkliste.ok ? (
              <>
                <CheckCircle2 className="h-5 w-5 shrink-0 text-success-600" />
                <span>Keine Blocker für {checklisteName}</span>
              </>
            ) : (
              <>
                <AlertTriangle className="h-5 w-5 shrink-0 text-danger-600" />
                <span>Offene Blocker für {checklisteName}</span>
              </>
            )}
            <span className="text-xs font-normal text-ink-muted">
              · ArbZG-Warnungen: {checkliste.arbzg_anzahl}
            </span>
          </p>
          {canWriteLohn && z.stufe === 'mitarbeiter' && (
            <Button
              variant="secondary"
              size="sm"
              disabled={
                busy === `pruefung-${z.user_id}` ||
                !checkliste.ok ||
                (checkliste.arbzg_anzahl > 0 && !rowArbzgOk)
              }
              onClick={() => void pruefen(z)}
            >
              Stufe 2 abschließen
            </Button>
          )}
        </div>
        {checkliste.blocker.length > 0 && (
          <ul className="mt-2 list-disc space-y-1 ps-5 text-xs text-danger-600">
            {checkliste.blocker.map((b) => {
              const jump = BLOCKER_LINK[b.code];
              return (
                <li key={b.code}>
                  <span>{b.text}</span>
                  {b.details.length > 0 && (
                    <span className="text-ink-muted"> ({b.details.join('; ')})</span>
                  )}
                  {jump && (
                    <Link
                      to={jump.to}
                      className="ms-2 font-semibold text-primary-ink underline"
                    >
                      → {jump.label}
                    </Link>
                  )}
                </li>
              );
            })}
          </ul>
        )}
        {checkliste.arbzg_anzahl > 0 && (
          <label className="mt-2 flex min-h-[36px] items-center gap-2 text-xs text-ink">
            <input
              type="checkbox"
              checked={rowArbzgOk}
              onChange={(e) =>
                setArbzgOkByRow((prev) =>
                  setArbzgZeileBestaetigt(prev, z.user_id, monat, e.target.checked)
                )
              }
              className="h-6 w-6 shrink-0 accent-primary-600"
            />
            ArbZG-Hinweise zur Kenntnis genommen (Voraussetzung für Stufe 2)
          </label>
        )}
      </div>
    );
  };

  return (
    <MainLayout>
      <div className="mx-auto max-w-6xl space-y-6">
        {/* Seitenkopf */}
        <div className="flex flex-col gap-3 rounded-lg border border-ink-border border-l-[3px] border-l-primary-600 bg-surface px-4 py-4 shadow-sm sm:flex-row sm:items-center sm:justify-between sm:px-5">
          <div>
            <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
              <FileCheck className="h-6 w-6 text-primary-ink" aria-hidden="true" />
              Monatsabschluss &amp; DATEV-Übergabe
            </h1>
            <p className="mt-0.5 text-sm text-ink-muted">
              3-Stufen-Freigabe, Abschlussprüfung, Nachberechnungen, Festgehalt-Schutz und GoBD-Prüfpaket.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="monat-select" className="text-xs font-medium text-ink-muted">
              Periode:
            </label>
            <select
              id="monat-select"
              value={monat}
              onChange={(e) => setMonat(Number(e.target.value))}
              className="min-h-[38px] rounded border border-ink-strong/60 bg-surface px-2.5 py-1 text-xs font-semibold text-ink"
            >
              {MONAT_NAMEN.map((n, i) => (
                <option key={n} value={i + 1}>
                  {n}
                </option>
              ))}
            </select>
            <input
              id="jahr-input"
              aria-label="Jahr"
              type="number"
              min={2000}
              max={2100}
              value={jahrText}
              onChange={onJahrChange}
              onBlur={onJahrBlur}
              className="min-h-[38px] w-20 rounded border border-ink-strong/60 bg-surface px-2 py-1 text-xs font-semibold text-ink tabular-nums"
            />
            <BereichsHistorieButton bereich="auswertung" label="Historie" />
          </div>
        </div>

        <BereichsLeitfaden
          kurzbeschreibung="Der 3-Stufen-Monatsabschluss schützt Lohnbuchhaltung und GoBD vor nachträglichen Änderungen."
          schritte={[
            'Stufe 1 (Offen → Freigegeben): Mitarbeiter prüft seine Monatszeitkarte und gibt sie frei.',
            'Stufe 2 (Geprüft): Vorgesetzter räumt offene Auto-Pausen, Nachbearbeitungen und Mindestlohn-Prüfungen aus.',
            'Stufe 3 (GoBD festgeschrieben): Periode friert ein. Spätere Änderungen laufen ausschließlich als signiertes Nachberechnungs-Delta in den Folgemonat.',
          ]}
        />

        {error && <ErrorBanner message={error} />}
        {info && (
          <div className="rounded-lg border border-success-600/40 bg-success-50 px-4 py-2.5 text-sm font-medium text-success-600">
            {info}
          </div>
        )}

        {/* D6 3-Stufen-Stepper & R8-Gate + DATEV/GoBD-Export-Leiste */}
        {canViewCockpit && cockpit && (
          <>
            <section
              data-testid="d6-stepper"
              className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4"
            >
              <div className="rounded-lg border border-ink-border bg-surface px-4 py-3">
                <p className="text-xs font-medium text-ink-muted">Stufe 1 · Offen / Freigabe</p>
                <p className="mt-1 text-xl font-bold tabular-nums text-ink">
                  {metrics.openCount} / {metrics.total}
                </p>
              </div>
              <div className="rounded-lg border border-warning-600/35 bg-warning-50 px-4 py-3">
                <p className="text-xs font-medium text-warning-600">Stufe 2 · Vorgesetzt geprüft</p>
                <p className="mt-1 text-xl font-bold tabular-nums text-warning-600">
                  {metrics.reviewCount} / {metrics.total}
                </p>
              </div>
              <div className="rounded-lg border border-success-600/40 bg-success-50 px-4 py-3">
                <p className="text-xs font-medium text-success-600">Stufe 3 · GoBD festgeschrieben</p>
                <p className="mt-1 text-xl font-bold tabular-nums text-success-600">
                  {metrics.closedCount} / {metrics.total}
                </p>
              </div>
              <div
                data-testid="d6-export-gate"
                className={`rounded-lg border px-4 py-3 ${
                  metrics.gateReady
                    ? 'border-success-600 bg-success-50 text-success-600'
                    : 'border-danger-600/50 bg-danger-50 text-danger-600'
                }`}
              >
                <p className="text-xs font-semibold">Abschluss- &amp; Exportprüfung</p>
                <p className="mt-1 flex items-center gap-1.5 text-base font-bold">
                  {metrics.gateReady ? (
                    <>
                      <CheckCircle2 className="h-4 w-4" aria-hidden="true" /> Bereit für Export
                    </>
                  ) : (
                    <>
                      <AlertTriangle className="h-4 w-4" aria-hidden="true" /> {metrics.totalBlockers}{' '}
                      Blocker offen
                    </>
                  )}
                </p>
              </div>
            </section>

            {/* Festgehalt-Doppelzahlungs-Schutz Banner */}
            <div
              data-testid="d6-festgehalt-banner"
              className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-primary-300 bg-primary-50 px-4 py-3 text-xs text-primary-ink"
            >
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>
                  <strong>Festgehalt-Doppelzahlungs-Schutz:</strong> Für{' '}
                  <strong>{cockpit.festgehalt_schutz_anzahl} Festgehalt-Mitarbeiter</strong> werden im
                  DATEV-Export keine regulären Monats-/Urlaubs-/Krankheitsstunden als Stundenlohn
                  (Lohnart 1000) übergeben — nur Überstunden, SFN-Zuschläge und Nachberechnungen fließen ein.
                </span>
              </div>
            </div>

            {/* Lohn- & Betriebsprüfungs-Exporte */}
            <Card>
              <CardHeader>
                <CardTitle>
                  Lohnbuchhaltung &amp; Betriebsprüfung ({MONAT_NAMEN[monat - 1]} {jahr})
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex flex-wrap items-center gap-2">
                  {canWriteLohn && (
                    <>
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={busy !== null}
                        onClick={() => void handleVorschau('DATEV_LODAS')}
                      >
                        <FileSpreadsheet className="me-1.5 h-4 w-4" />
                        DATEV LODAS Vorschau
                      </Button>
                      <Button
                        variant="primary"
                        size="sm"
                        disabled={busy !== null}
                        onClick={() => void handleExportDownload('DATEV_LODAS')}
                      >
                        <Download className="me-1.5 h-4 w-4" />
                        DATEV LODAS
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={busy !== null}
                        onClick={() => void handleExportDownload('DATEV_LUG')}
                      >
                        <Download className="me-1.5 h-4 w-4" />
                        DATEV LuG (.dat + Standard.ini)
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={busy !== null}
                        onClick={() => void handleExportDownload('LEXWARE')}
                      >
                        <Download className="me-1.5 h-4 w-4" />
                        Lexware CSV
                      </Button>
                    </>
                  )}
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={busy !== null}
                    onClick={() => void handleGobdZip()}
                    data-testid="d6-gobd-zip-btn"
                  >
                    <Archive className="me-1.5 h-4 w-4 text-primary-ink" />
                    {busy === 'gobd-zip' ? 'Erzeuge ZIP…' : 'GoBD Z1/Z2/Z3 Prüfpaket (.zip)'}
                  </Button>
                </div>

                {vorschau && (
                  <div
                    data-testid="d6-datev-vorschau"
                    className="rounded-lg border border-ink-border bg-surface-canvas p-3 text-xs space-y-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 font-semibold text-ink">
                      <span>
                        Vorschau: {vorschau.profil} ({vorschau.zeitraum.label}) · Summe:{' '}
                        {vorschau.summe_wert} h
                      </span>
                      <button
                        type="button"
                        onClick={() => setVorschau(null)}
                        className="inline-flex min-h-[44px] sm:min-h-[28px] items-center text-ink-muted hover:underline"
                      >
                        Schließen
                      </button>
                    </div>
                    {vorschau.hinweise.length > 0 && (
                      <ul className="list-disc ps-5 text-primary-ink">
                        {vorschau.hinweise.map((h, i) => (
                          <li key={i}>{h}</li>
                        ))}
                      </ul>
                    )}
                    {vorschau.positionen.length > 0 && (
                      <div className="space-y-2">
                        <div className="overflow-x-auto rounded border border-ink-border bg-surface">
                          <table className="min-w-full text-xs">
                            <thead>
                              <tr className="border-b bg-surface-sunken text-left">
                                <th className="px-2.5 py-1.5">PNr</th>
                                <th className="px-2.5 py-1.5">Mitarbeiter</th>
                                <th className="px-2.5 py-1.5">Lohnart</th>
                                <th className="px-2.5 py-1.5">Bezeichnung</th>
                                <th className="px-2.5 py-1.5 text-right">Wert</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y">
                              {(vorschauAlle
                                ? vorschau.positionen
                                : vorschau.positionen.slice(0, 20)
                              ).map((p, idx) => (
                                <tr key={`${p.personalnummer}-${p.lohnart}-${idx}`}>
                                  <td className="px-2.5 py-1.5 tabular-nums">{p.personalnummer}</td>
                                  <td className="px-2.5 py-1.5 font-medium">{p.name}</td>
                                  <td className="px-2.5 py-1.5 tabular-nums">{p.lohnart}</td>
                                  <td className="px-2.5 py-1.5">{p.bezeichnung}</td>
                                  <td className="px-2.5 py-1.5 text-right font-semibold tabular-nums">
                                    {p.wert}
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                        {vorschau.positionen.length > 20 && (
                          <div
                            data-testid="d6-vorschau-limit-hinweis"
                            className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted"
                          >
                            <span>
                              {vorschauAlle
                                ? `Alle ${vorschau.positionen.length} Positionen angezeigt.`
                                : `Vorschau zeigt die ersten 20 von ${vorschau.positionen.length} Positionen — der Export enthält alle Positionen.`}
                            </span>
                            <button
                              type="button"
                              onClick={() => setVorschauAlle((v) => !v)}
                              className="inline-flex min-h-[44px] sm:min-h-[28px] items-center font-semibold text-primary-ink hover:underline"
                            >
                              {vorschauAlle
                                ? 'Auf 20 Zeilen kürzen'
                                : `Alle ${vorschau.positionen.length} Positionen anzeigen`}
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Mitarbeiter-Perioden-Cockpit */}
            <ResizableMaximizeCanvas
              storageKey="monatsabschluss-cockpit"
              title={`Mitarbeiter-Abschlussstatus (${MONAT_NAMEN[monat - 1]} ${jahr})`}
              subtitle={`${cockpit.zeilen.length} Mitarbeiter`}
              isPrimary
            >
              <div className="space-y-4">
                {/* Mobile Kartenansicht (kein horizontaler Tabellen-Overflow) */}
                <div className="space-y-3 md:hidden" data-testid="d6-cockpit-mobil">
                  {cockpit.zeilen.map((z) => {
                    const pBadge = PERIODE_BADGE[z.periode_status];
                    return (
                      <div
                        key={z.user_id}
                        className="space-y-2.5 rounded-lg border border-ink-border bg-surface p-3"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div>
                            <div className="font-semibold text-ink">{z.name}</div>
                            <Link
                              to={`/zeitkarten/${z.user_id}/${jahr}-${String(monat).padStart(2, '0')}`}
                              className="inline-flex min-h-[44px] sm:min-h-[28px] items-center text-xs text-primary-ink hover:underline"
                            >
                              Zeitkarte öffnen
                            </Link>
                          </div>
                          <span
                            className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-semibold ${pBadge.cls}`}
                          >
                            {z.periode_status === 'CLOSED_GOBD' && (
                              <Lock className="h-3 w-3" aria-hidden="true" />
                            )}
                            {pBadge.label}
                          </span>
                        </div>
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          {renderFestgehaltToggle(z)}
                          {renderBlockerInfo(z)}
                        </div>
                        <div>{renderRowActions(z, false, 'd6-mobil')}</div>
                        {renderInlineCheckliste(z, 'd6-inline-checkliste-mobil')}
                      </div>
                    );
                  })}
                </div>

                {/* Desktop-Tabelle */}
                <div className="hidden overflow-x-auto md:block">
                  <table className="min-w-full text-sm">
                    <thead>
                      <tr className="border-b text-left text-xs font-semibold text-ink-muted">
                        <th className="py-2 pe-3">Mitarbeiter</th>
                        <th className="py-2 pe-3">Vergütung / Schutz</th>
                        <th className="py-2 pe-3">Status</th>
                        <th className="py-2 pe-3">Blocker</th>
                        <th className="py-2 text-right">Aktionen</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y">
                      {cockpit.zeilen.map((z) => {
                        const pBadge = PERIODE_BADGE[z.periode_status];
                        const inlineOffen = checklisteUserId === z.user_id && checkliste !== null;
                        return (
                          <React.Fragment key={z.user_id}>
                            <tr className="align-middle">
                              <td className="py-2.5 pe-3">
                                <div className="font-medium text-ink">{z.name}</div>
                                <Link
                                  to={`/zeitkarten/${z.user_id}/${jahr}-${String(monat).padStart(2, '0')}`}
                                  className="inline-flex min-h-[44px] sm:min-h-[28px] items-center text-xs text-primary-ink hover:underline"
                                >
                                  Zeitkarte öffnen
                                </Link>
                              </td>
                              <td className="py-2.5 pe-3">{renderFestgehaltToggle(z)}</td>
                              <td className="py-2.5 pe-3">
                                <span
                                  className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-semibold ${pBadge.cls}`}
                                >
                                  {z.periode_status === 'CLOSED_GOBD' && (
                                    <Lock className="h-3 w-3" aria-hidden="true" />
                                  )}
                                  {pBadge.label}
                                </span>
                              </td>
                              <td className="py-2.5 pe-3">{renderBlockerInfo(z)}</td>
                              <td className="py-2.5 text-right">{renderRowActions(z, true, 'd6')}</td>
                            </tr>
                            {inlineOffen && checkliste && (
                              <tr className="bg-surface-canvas/70">
                                <td colSpan={5} className="p-3">
                                  {renderInlineCheckliste(z, 'd6-inline-checkliste')}
                                </td>
                              </tr>
                            )}
                          </React.Fragment>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </ResizableMaximizeCanvas>

            {/* Nachberechnungs-Deltas aus bereits festgeschriebenen Vormonaten */}
            <Card>
              <CardHeader className="flex flex-row items-center justify-between gap-2">
                <CardTitle>
                  Nachberechnungs-Deltas (Korrekturen aus festgeschriebenen Vormonaten → {monat}/{jahr})
                </CardTitle>
                {canWriteLohn && (
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => setShowRetroForm((prev) => !prev)}
                  >
                    <Plus className="me-1 h-4 w-4" />
                    Nachberechnung erfassen
                  </Button>
                )}
              </CardHeader>
              <CardContent className="space-y-4">
                {showRetroForm && canWriteLohn && (
                  <form
                    onSubmit={(e) => void handleCreateRetroDelta(e)}
                    className="grid grid-cols-1 gap-3 rounded-lg border border-ink-border bg-surface-canvas p-4 sm:grid-cols-3"
                  >
                    <div>
                      <label className="block text-xs font-medium text-ink-muted">Mitarbeiter</label>
                      <select
                        value={retroUserId}
                        onChange={(e) => setRetroUserId(e.target.value)}
                        className="mt-1 w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm"
                      >
                        {cockpit.zeilen.map((z) => (
                          <option key={z.user_id} value={z.user_id}>
                            {z.name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="flex gap-2">
                      <div className="flex-1">
                        <label className="block text-xs font-medium text-ink-muted">Ursprung Monat</label>
                        <input
                          type="number"
                          min={1}
                          max={12}
                          value={retroUrsprungMonat}
                          onChange={(e) => setRetroUrsprungMonat(Number(e.target.value))}
                          className="mt-1 w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm"
                        />
                      </div>
                      <div className="flex-1">
                        <label className="block text-xs font-medium text-ink-muted">Ursprung Jahr</label>
                        <input
                          type="number"
                          min={2000}
                          max={2100}
                          value={retroUrsprungJahr}
                          onChange={(e) => setRetroUrsprungJahr(Number(e.target.value))}
                          className="mt-1 w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm"
                        />
                      </div>
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-ink-muted">Belegdatum im Ursprungsmonat</label>
                      <input
                        type="date"
                        value={retroDatum}
                        onChange={(e) => setRetroDatum(e.target.value)}
                        className="mt-1 w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-ink-muted">Lohnart</label>
                      <input
                        type="text"
                        value={retroLohnart}
                        onChange={(e) => setRetroLohnart(e.target.value)}
                        className="mt-1 w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-ink-muted">Stunden-Delta (+/-)</label>
                      <input
                        type="number"
                        step="0.25"
                        value={retroStunden}
                        onChange={(e) => setRetroStunden(e.target.value)}
                        className="mt-1 w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-ink-muted">Begründung (GoBD)</label>
                      <input
                        type="text"
                        value={retroGrund}
                        onChange={(e) => setRetroGrund(e.target.value)}
                        placeholder="z.B. Vergessener Baustelleneinsatz"
                        className="mt-1 w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-1.5 text-sm"
                      />
                    </div>
                    <div className="sm:col-span-3 flex justify-end gap-2">
                      <Button variant="ghost" size="sm" onClick={() => setShowRetroForm(false)}>
                        Abbrechen
                      </Button>
                      <Button type="submit" size="sm" disabled={busy === 'retro-create'}>
                        Delta buchen
                      </Button>
                    </div>
                  </form>
                )}

                {cockpit.retro_deltas.length === 0 ? (
                  <p className="text-sm text-ink-muted">
                    Keine Nachberechnungs-Deltas für {MONAT_NAMEN[monat - 1]} {jahr}.
                  </p>
                ) : (
                  <ResizableMaximizeCanvas
                    storageKey="monatsabschluss-retro"
                    title="Nachberechnungs-Deltas"
                    subtitle={`${cockpit.retro_deltas.length} Einträge`}
                  >
                    <div className="overflow-x-auto">
                      <table className="min-w-full text-sm">
                      <thead>
                        <tr className="border-b text-left text-xs font-semibold text-ink-muted">
                          <th className="py-2 pe-3">Mitarbeiter</th>
                          <th className="py-2 pe-3">Ursprungsmonat</th>
                          <th className="py-2 pe-3">Datum</th>
                          <th className="py-2 pe-3">Lohnart</th>
                          <th className="py-2 pe-3 text-right">Delta (h)</th>
                          <th className="py-2">Begründung</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y">
                        {cockpit.retro_deltas.map((d) => (
                          <tr key={d.id}>
                            <td className="py-2 pe-3 font-medium">{d.mitarbeiter_name}</td>
                            <td className="py-2 pe-3 tabular-nums">
                              {d.ursprung_jahr}-{String(d.ursprung_monat).padStart(2, '0')}
                            </td>
                            <td className="py-2 pe-3 tabular-nums">{d.datum}</td>
                            <td className="py-2 pe-3 tabular-nums">{d.lohnart}</td>
                            <td className="py-2 pe-3 text-right font-semibold tabular-nums text-success-600">
                              {d.stunden_delta > 0
                                ? `+${d.stunden_delta.toFixed(2)}`
                                : d.stunden_delta.toFixed(2)}
                            </td>
                            <td className="py-2 text-ink-muted">{d.grund}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    </div>
                  </ResizableMaximizeCanvas>
                )}
              </CardContent>
            </Card>
          </>
        )}

        {/* Persönliche 12-Monats-Freigabe — nur für stempelberechtigte Konten */}
        {canStampTime && (
          <Card data-testid="d6-meine-monate">
            <CardHeader>
              <CardTitle>Meine Monate {jahr}</CardTitle>
            </CardHeader>
            <CardContent>
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-ink-muted">
                    <th className="py-2">Monat</th>
                    <th className="py-2">Status</th>
                    <th className="py-2 text-right">Aktion</th>
                  </tr>
                </thead>
                <tbody>
                  {(status?.monate ?? []).map((z) => (
                    <tr key={z.monat} className="border-b last:border-0">
                      <td className="py-2">{MONAT_NAMEN[z.monat - 1]}</td>
                      <td className={`py-2 ${z.festgeschrieben ? 'text-success-600' : ''}`}>
                        <span className="inline-flex items-center">
                          {z.festgeschrieben && <Lock className="me-1 h-4 w-4 shrink-0" />}
                          <bdi dir="auto">{STUFE_LABEL[z.stufe] ?? z.stufe}</bdi>
                        </span>
                      </td>
                      <td className="py-2 text-right">
                        {z.stufe === 'keine' && (
                          <Button
                            variant="secondary"
                            disabled={busy === `freigabe-${z.monat}`}
                            onClick={() => void freigeben(z.monat)}
                          >
                            Freigeben
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <input
                type="text"
                placeholder="Optionaler Kommentar zur Freigabe"
                value={kommentar}
                onChange={(e) => setKommentar(e.target.value)}
                className="mt-3 w-full rounded border border-ink-border px-3 py-2 text-sm"
              />
            </CardContent>
          </Card>
        )}
      </div>
    </MainLayout>
  );
};
