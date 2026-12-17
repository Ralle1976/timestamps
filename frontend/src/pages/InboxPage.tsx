import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Inbox as InboxIcon,
  MessageSquare,
  RefreshCw,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { MainLayout } from '../layouts';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorBanner, Spinner } from '../components/common';
import { useAuth } from '../hooks';
import { useI18n } from '../i18n';
import { formatZeitDiff } from '../utils/formatZeitDiff';
import {
  approveNachbearbeitung,
  getErrorMessage,
  getInboxOverview,
  overrideAutoPauseWorkedThrough,
  rejectNachbearbeitung,
  remindAutoPauseEmployee,
  resolveAutoPauseBreak,
  type AutoPauseKonfliktDto,
  type InboxOverviewDto,
  type NachbearbeitungAntragDto,
} from '../services';

const OVERRIDE_OPTIONS = [
  { code: 'NOTFALL', label: 'Baustellen-Notfall / Havarie' },
  { code: 'BETONAGE', label: 'Betonage / ununterbrochener Guss' },
  { code: 'KUNDENBETRIEB', label: 'Laufender Kundenbetrieb' },
  { code: 'STOERUNGSDIENST', label: 'Störungs- & Sicherheitsdienst' },
];

export const InboxPage: React.FC = () => {
  const { user } = useAuth();
  const { t, translateErrorCode } = useI18n();
  const isReadonly = user?.rolle === 'pruefer_readonly';

  const [overview, setOverview] = useState<InboxOverviewDto | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'auto_pause' | 'nachbearbeitung'>('auto_pause');

  // Inline resolution states for Auto-Pause
  const [breakModalId, setBreakModalId] = useState<string | null>(null);
  const [breakStart, setBreakStart] = useState('12:00');
  const [breakEnd, setBreakEnd] = useState('12:30');
  const [breakReason, setBreakReason] = useState('');

  const [overrideModalId, setOverrideModalId] = useState<string | null>(null);
  const [overrideCode, setOverrideCode] = useState('NOTFALL');
  const [overrideReason, setOverrideReason] = useState('');

  // Inline reject reason for Nachbearbeitung
  const [rejectId, setRejectId] = useState<string | null>(null);
  const [rejectReason, setRejectReason] = useState('');
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getInboxOverview();
      setOverview(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleResolveBreak = async (item: AutoPauseKonfliktDto) => {
    if (breakReason.trim().length < 5) {
      toast.error('Bitte Begründung mit mindestens 5 Zeichen eingeben.');
      return;
    }
    setBusyId(item.id);
    const localToUtc = (dStr: string, hhmm: string): string => {
      const parsed = new Date(`${dStr}T${hhmm}:00`);
      return Number.isNaN(parsed.getTime()) ? `${dStr}T${hhmm}:00Z` : parsed.toISOString();
    };
    try {
      await resolveAutoPauseBreak(item.id, {
        break_start_utc: localToUtc(item.work_date, breakStart),
        break_end_utc: localToUtc(item.work_date, breakEnd),
        reason: breakReason.trim(),
      });
      toast.success('Echte Pause verbucht — Lohn und Auftrag synchronisiert.');
      setBreakModalId(null);
      setBreakReason('');
      await load();
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: { code?: string } } } })?.response?.data?.detail;
      toast.error(translateErrorCode(detail?.code || '', getErrorMessage(err)));
    } finally {
      setBusyId(null);
    }
  };

  const handleRemind = async (item: AutoPauseKonfliktDto) => {
    setBusyId(item.id);
    try {
      await remindAutoPauseEmployee(item.id);
      toast.success('Erinnerung an Mitarbeiter gesendet.');
      await load();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const handleOverride = async (item: AutoPauseKonfliktDto) => {
    if (overrideReason.trim().length < 5) {
      toast.error('Bitte dokumentierten BAG-Grund (mind. 5 Zeichen) angeben.');
      return;
    }
    setBusyId(item.id);
    try {
      await overrideAutoPauseWorkedThrough(item.id, {
        override_reason_code: overrideCode,
        reason: overrideReason.trim(),
      });
      toast.success('Durchgearbeitet bestätigt (Lohn wiederhergestellt, Auftrag unverfälscht).');
      setOverrideModalId(null);
      setOverrideReason('');
      await load();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const handleApproveEdit = async (item: NachbearbeitungAntragDto) => {
    setBusyId(item.id);
    try {
      await approveNachbearbeitung(item.id);
      toast.success('Nachbearbeitung genehmigt — R8-Blocker aufgehoben.');
      await load();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const handleRejectEdit = async (item: NachbearbeitungAntragDto) => {
    if (rejectReason.trim().length < 5) {
      toast.error('Ablehnung erfordert mindestens 5 Zeichen Begründung.');
      return;
    }
    setBusyId(item.id);
    try {
      await rejectNachbearbeitung(item.id, rejectReason.trim());
      toast.success('Nachbearbeitung abgelehnt.');
      setRejectId(null);
      setRejectReason('');
      await load();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const renderStateBadge = (state: AutoPauseKonfliktDto['state']) => {
    if (state === 'RESOLVED_REAL_BREAK') {
      return (
        <span className="inline-flex items-center gap-1 rounded border border-success-600/40 bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-900">
          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
          {t('d1.state.RESOLVED_REAL_BREAK')}
        </span>
      );
    }
    if (state === 'OVERRIDDEN_WORKED_THROUGH') {
      return (
        <span className="inline-flex items-center gap-1 rounded border border-primary-600/40 bg-primary-50 px-2 py-0.5 text-xs font-semibold text-primary-ink">
          <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
          {t('d1.state.OVERRIDDEN_WORKED_THROUGH')}
        </span>
      );
    }
    if (state === 'REMINDED_EMPLOYEE') {
      return (
        <span className="inline-flex items-center gap-1 rounded border border-warning-600/40 bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-900">
          <Clock className="h-3.5 w-3.5" aria-hidden="true" />
          {t('d1.state.REMINDED_EMPLOYEE')}
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 rounded border border-danger-600/40 bg-red-50 px-2 py-0.5 text-xs font-semibold text-red-900">
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        {t('d1.state.AUTO_BREAK_UNREVIEWED')}
      </span>
    );
  };

  const r8 = overview?.r8_summary;

  return (
    <MainLayout>
      <div className="mx-auto max-w-5xl space-y-6" data-testid="inbox-d1-page">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight text-ink sm:text-3xl">
              <InboxIcon className="h-6 w-6 text-primary-ink" aria-hidden="true" />
              <span>{t('d1.title')}</span>
            </h1>
            <p className="mt-1 text-sm text-ink-muted">{t('d1.subtitle')}</p>
          </div>
          <Button variant="secondary" size="sm" onClick={() => void load()} disabled={loading}>
            <RefreshCw className="me-1.5 h-4 w-4" aria-hidden="true" />
            {t('common.refresh')}
          </Button>
        </div>

        {/* R8 Export Gate Banner */}
        {r8 && (
          <div
            data-testid="d1-r8-gate-banner"
            className={
              r8.red_blockers === 0
                ? 'flex items-center gap-2 rounded-lg border border-success-600/40 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-900'
                : 'flex items-center gap-2 rounded-lg border border-danger-600/40 bg-red-50 px-4 py-3 text-sm font-medium text-red-900'
            }
          >
            {r8.red_blockers === 0 ? (
              <CheckCircle2 className="h-5 w-5 shrink-0" aria-hidden="true" />
            ) : (
              <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden="true" />
            )}
            <span className="tabular-nums">
              {r8.red_blockers === 0
                ? t('d1.r8Ok')
                : t('d1.r8Blocked', {
                    pending: r8.pending_approval,
                    conflicts: r8.auto_break_unreviewed,
                  })}
            </span>
          </div>
        )}

        {/* Section tabs */}
        <div className="flex flex-wrap gap-2 border-b border-ink-border pb-2" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'auto_pause'}
            onClick={() => setActiveTab('auto_pause')}
            className={`min-h-[44px] rounded-md px-4 py-2 text-sm font-medium transition-colors ${
              activeTab === 'auto_pause'
                ? 'bg-primary-600 text-primary-contrast'
                : 'bg-surface text-ink hover:bg-surface-sunken'
            }`}
          >
            {t('d1.autoPauseTab')} ({overview?.auto_pause_konflikte.length ?? 0})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'nachbearbeitung'}
            onClick={() => setActiveTab('nachbearbeitung')}
            className={`min-h-[44px] rounded-md px-4 py-2 text-sm font-medium transition-colors ${
              activeTab === 'nachbearbeitung'
                ? 'bg-primary-600 text-primary-contrast'
                : 'bg-surface text-ink hover:bg-surface-sunken'
            }`}
          >
            {t('d1.nachbearbeitungTab')} ({overview?.nachbearbeitungen.length ?? 0})
          </button>
        </div>

        <ErrorBanner message={error} />

        {loading && !overview ? (
          <Spinner size="lg" className="py-12" />
        ) : activeTab === 'auto_pause' ? (
          <div className="space-y-4">
            {(overview?.auto_pause_konflikte ?? []).length === 0 ? (
              <Card>
                <CardContent className="py-8 text-center text-sm text-ink-muted">
                  {t('common.noData')}
                </CardContent>
              </Card>
            ) : (
              overview?.auto_pause_konflikte.map((item) => {
                const isClosed =
                  item.state === 'RESOLVED_REAL_BREAK' ||
                  item.state === 'OVERRIDDEN_WORKED_THROUGH' ||
                  item.state === 'PERIOD_LOCKED';
                return (
                  <Card key={item.id}>
                    <CardHeader className="pb-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <CardTitle className="text-base">{item.user_name}</CardTitle>
                          <span className="font-mono text-xs tabular-nums text-ink-muted">
                            {item.work_date}
                          </span>
                          <span
                            className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-semibold tabular-nums ${
                              item.repeat_count_30d >= 3
                                ? 'border-danger-600/40 bg-red-50 text-red-900'
                                : 'border-ink-border bg-surface-sunken text-ink-muted'
                            }`}
                          >
                            {item.repeat_count_30d >= 3 && (
                              <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                            )}
                            {t('d1.repeat30d', { count: item.repeat_count_30d })}
                          </span>
                        </div>
                        {renderStateBadge(item.state)}
                      </div>
                    </CardHeader>
                    <CardContent className="space-y-3 text-xs">
                      <div className="grid grid-cols-2 gap-2 rounded-md border border-ink-border bg-surface-canvas p-3 sm:grid-cols-4">
                        <div>
                          <span className="text-ink-muted">{t('d1.rawGross')}</span>
                          <div className="font-semibold tabular-nums">
                            {item.raw_gross_min} {t('d1.minutesUnit')}
                          </div>
                        </div>
                        <div>
                          <span className="text-ink-muted">{t('d1.recordedBreak')}</span>
                          <div className="font-semibold tabular-nums">
                            {item.recorded_break_min} {t('d1.minutesUnit')}
                          </div>
                        </div>
                        <div>
                          <span className="text-ink-muted">{t('d1.autoDeduction')}</span>
                          <div className="font-semibold tabular-nums text-danger-600">
                            −{item.auto_break_min} {t('d1.minutesUnit')}
                          </div>
                        </div>
                        <div>
                          <span className="text-ink-muted">{t('d1.orderSyncPreview')}</span>
                          <div className="font-semibold tabular-nums">
                            {item.raw_order_min} → {item.effective_order_min} {t('d1.minutesUnit')}
                          </div>
                        </div>
                      </div>

                      {!isClosed && !isReadonly && (
                        <div className="flex flex-wrap gap-2">
                          <Button
                            size="sm"
                            variant="primary"
                            disabled={busyId === item.id}
                            onClick={() => {
                              setOverrideModalId(null);
                              setBreakModalId(breakModalId === item.id ? null : item.id);
                            }}
                          >
                            {t('d1.resolveBreak')}
                          </Button>
                          <Button
                            size="sm"
                            variant="secondary"
                            disabled={busyId === item.id}
                            onClick={() => void handleRemind(item)}
                          >
                            <MessageSquare className="me-1 h-3.5 w-3.5" aria-hidden="true" />
                            {t('d1.remind')} ({item.reminded_count})
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            disabled={busyId === item.id}
                            onClick={() => {
                              setBreakModalId(null);
                              setOverrideModalId(overrideModalId === item.id ? null : item.id);
                            }}
                          >
                            {t('d1.override')}
                          </Button>
                        </div>
                      )}

                      {breakModalId === item.id && (
                        <div className="space-y-2 rounded border border-primary-600/30 bg-surface p-3">
                          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                            <label className="flex flex-col gap-1">
                              <span>Pause Beginn (UTC)</span>
                              <input
                                type="time"
                                value={breakStart}
                                onChange={(e) => setBreakStart(e.target.value)}
                                className="min-h-[40px] rounded border border-ink-border px-2 tabular-nums"
                              />
                            </label>
                            <label className="flex flex-col gap-1">
                              <span>Pause Ende (UTC)</span>
                              <input
                                type="time"
                                value={breakEnd}
                                onChange={(e) => setBreakEnd(e.target.value)}
                                className="min-h-[40px] rounded border border-ink-border px-2 tabular-nums"
                              />
                            </label>
                            <label className="flex flex-col gap-1 sm:col-span-3">
                              <span>{t('common.reason')}</span>
                              <input
                                type="text"
                                minLength={5}
                                placeholder="z. B. Mittagspause auf Baustelle Nord gemeinsam bestätigt"
                                value={breakReason}
                                onChange={(e) => setBreakReason(e.target.value)}
                                className="min-h-[40px] rounded border border-ink-border px-2"
                              />
                            </label>
                          </div>
                          <div className="flex gap-2">
                            <Button
                              size="sm"
                              isLoading={busyId === item.id}
                              onClick={() => void handleResolveBreak(item)}
                            >
                              {t('common.save')}
                            </Button>
                            <Button size="sm" variant="ghost" onClick={() => setBreakModalId(null)}>
                              {t('common.cancel')}
                            </Button>
                          </div>
                        </div>
                      )}

                      {overrideModalId === item.id && (
                        <div className="space-y-2 rounded border border-warning-600/40 bg-amber-50/40 p-3">
                          <label className="flex flex-col gap-1">
                            <span className="font-medium text-ink-muted">Ausnahme-Kategorie</span>
                            <select
                              value={overrideCode}
                              onChange={(e) => setOverrideCode(e.target.value)}
                              className="mt-1 min-h-[40px] w-full rounded border border-ink-border bg-surface px-2"
                            >
                              {OVERRIDE_OPTIONS.map((o) => (
                                <option key={o.code} value={o.code}>
                                  {o.label}
                                </option>
                              ))}
                            </select>
                          </label>
                          <label className="flex flex-col gap-1">
                            <span>{t('common.reason')} (Pflicht für Arbeitszeit-Nachweis)</span>
                            <input
                              type="text"
                              minLength={5}
                              placeholder="z. B. Wasserrohrbruch durfte nicht unterbrochen werden"
                              value={overrideReason}
                              onChange={(e) => setOverrideReason(e.target.value)}
                              className="min-h-[40px] rounded border border-ink-border bg-surface px-2"
                            />
                          </label>
                          <div className="flex gap-2">
                            <Button
                              size="sm"
                              isLoading={busyId === item.id}
                              onClick={() => void handleOverride(item)}
                            >
                              Bestätigen
                            </Button>
                            <Button size="sm" variant="ghost" onClick={() => setOverrideModalId(null)}>
                              {t('common.cancel')}
                            </Button>
                          </div>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                );
              })
            )}
          </div>
        ) : (
          <div className="space-y-4">
            {(overview?.nachbearbeitungen ?? []).length === 0 ? (
              <Card>
                <CardContent className="py-8 text-center text-sm text-ink-muted">
                  {t('common.noData')}
                </CardContent>
              </Card>
            ) : (
              overview?.nachbearbeitungen.map((item) => (
                <Card key={item.id}>
                  <CardHeader className="pb-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <CardTitle className="text-base">
                          {item.user_name ?? 'Mitarbeiter'} ·{' '}
                          <span className="font-mono text-xs tabular-nums">{item.work_date}</span>
                        </CardTitle>
                        <p className="text-xs text-ink-muted">
                          {t(`m4.kinds.${item.edit_kind}`) !== `m4.kinds.${item.edit_kind}`
                            ? t(`m4.kinds.${item.edit_kind}`)
                            : item.edit_kind}
                        </p>
                      </div>
                      {item.status === 'APPROVED' ? (
                        <span className="inline-flex items-center gap-1 rounded border border-success-600/40 bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-900">
                          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                          {t('m4.status.APPROVED')}
                        </span>
                      ) : item.status === 'REJECTED' ? (
                        <span className="inline-flex items-center gap-1 rounded border border-danger-600/40 bg-red-50 px-2 py-0.5 text-xs font-semibold text-red-900">
                          <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                          {t('m4.status.REJECTED')}
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 rounded border border-warning-600/40 bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-900">
                          <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                          {t('m4.status.PENDING_APPROVAL')}
                        </span>
                      )}
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-3 text-xs">
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                      <div className="rounded border border-ink-border bg-red-50/50 p-2">
                        <strong>{t('audit.oldVal')}:</strong>
                        <p className="mt-1 tabular-nums text-ink">{formatZeitDiff(item.before_json)}</p>
                      </div>
                      <div className="rounded border border-ink-border bg-emerald-50/50 p-2">
                        <strong>{t('audit.newVal')}:</strong>
                        <p className="mt-1 tabular-nums text-ink">{formatZeitDiff(item.after_json)}</p>
                      </div>
                    </div>
                    <p>
                      <strong>{t('common.reason')}:</strong> {item.reason}
                    </p>
                    {item.status === 'PENDING_APPROVAL' && !isReadonly && (
                      <div className="flex flex-wrap items-center gap-2">
                        <Button
                          size="sm"
                          variant="success"
                          isLoading={busyId === item.id}
                          onClick={() => void handleApproveEdit(item)}
                        >
                          <CheckCircle2 className="me-1 h-3.5 w-3.5" aria-hidden="true" />
                          {t('d1.approve')}
                        </Button>
                        <Button
                          size="sm"
                          variant="danger"
                          disabled={busyId === item.id}
                          onClick={() => setRejectId(rejectId === item.id ? null : item.id)}
                        >
                          <XCircle className="me-1 h-3.5 w-3.5" aria-hidden="true" />
                          {t('d1.reject')}
                        </Button>
                      </div>
                    )}

                    {rejectId === item.id && (
                      <div className="flex flex-col gap-2 rounded border border-danger-600/30 bg-red-50/40 p-3">
                        <input
                          type="text"
                          minLength={5}
                          placeholder="Ablehnungsgrund (mind. 5 Zeichen)"
                          value={rejectReason}
                          onChange={(e) => setRejectReason(e.target.value)}
                          className="min-h-[40px] rounded border border-ink-border bg-surface px-2"
                        />
                        <div className="flex gap-2">
                          <Button
                            size="sm"
                            variant="danger"
                            isLoading={busyId === item.id}
                            onClick={() => void handleRejectEdit(item)}
                          >
                            Endgültig ablehnen
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => setRejectId(null)}>
                            {t('common.cancel')}
                          </Button>
                        </div>
                      </div>
                    )}
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        )}
      </div>
    </MainLayout>
  );
};
