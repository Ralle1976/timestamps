/**
 * DemoBanner Component (§ 10.4 Per-Session Demo-Sandbox)
 * Zeigt bei aktivem DEMO_MODE=true die isolierte Sandbox-Laufzeit (60 Min.),
 * den Datenschutz-Hinweis, Wiki/Tour-Links sowie 1-Klick-Start & -Reset der eigenen Sandbox.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  BookOpen,
  ChevronDown,
  Compass,
  ExternalLink,
  FlaskConical,
  ListChecks,
  Loader2,
  PlayCircle,
  RotateCcw,
  ShieldCheck,
} from 'lucide-react';
import toast from 'react-hot-toast';
import {
  demoLogin as demoLoginApi,
  fetchDemoStatus,
  resetDemoSandbox,
  startDemoSandbox,
  type DemoRolle,
  type DemoStatus,
} from '../../services/authService';
import { getErrorMessage } from '../../services/api';
import { setTokens } from '../../services/tokenStorage';
import { useAuthStore } from '../../store';
import { darfStempeln, startrouteFor } from '../../types';
import { InfoTooltip } from '../common';
import { useI18n } from '../../i18n';
import {
  DEMO_SCENARIO_EVENT,
  DEMO_TOUR_EVENT,
  WIKI_HANDBOOK_URL,
  fetchDemoStatusDeduped,
  getCachedDemoMode,
  getCachedSharedTenantName,
  needsDemoRoleSwitch,
  setCachedDemoMode,
  setCachedSharedTenantName,
} from './demoUtils';

// Mitarbeiter/Auftrag and Kolonnenführer/Multikolonne share one role each and differ
// only in the erfassungsmodus.
const DEMO_SWITCH_ROLES: ReadonlyArray<{ rolle: DemoRolle; label: string; testId: string }> = [
  { rolle: 'mitarbeiter', label: 'Mitarbeiter', testId: 'demo-switch-mitarbeiter' },
  { rolle: 'mitarbeiter_auftrag', label: 'Auftrag', testId: 'demo-switch-mitarbeiter_auftrag' },
  { rolle: 'kolonnenfuehrer', label: 'Kolonnenführer', testId: 'demo-switch-kolonnenführer' },
  { rolle: 'kolonnenfuehrer_multi', label: 'Multikolonne', testId: 'demo-switch-kolonnenfuehrer_multi' },
  { rolle: 'admin', label: 'Admin', testId: 'demo-switch-admin' },
];

export const DemoBanner: React.FC = () => {
  const { t } = useI18n();
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const setUser = useAuthStore((s) => s.setUser);
  const [status, setStatus] = useState<DemoStatus | null>(
    getCachedDemoMode()
      ? {
          demo_mode: true,
          reset_interval: '60 Min. (private Sandbox)',
          shared_tenant_name: getCachedSharedTenantName(),
        }
      : null
  );
  const [busyAction, setBusyAction] = useState<'start' | 'reset' | 'switch' | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const busy = busyAction !== null;

  const ladeStatus = useCallback(async () => {
    const res = await fetchDemoStatus();
    setCachedDemoMode(res.demo_mode);
    setCachedSharedTenantName(res.shared_tenant_name);
    setStatus(res);
  }, []);

  useEffect(() => {
    let active = true;
    void fetchDemoStatusDeduped().then((res) => {
      if (!active) return;
      setCachedDemoMode(res.demo_mode);
      setCachedSharedTenantName(res.shared_tenant_name);
      setStatus(res);
    });
    const onChanged = () => {
      void ladeStatus();
    };
    window.addEventListener('timestamps:sandbox-changed', onChanged);
    return () => {
      active = false;
      window.removeEventListener('timestamps:sandbox-changed', onChanged);
    };
  }, [ladeStatus]);

  if (!status?.demo_mode) return null;

  const sandboxActive = Boolean(status.sandbox_active);
  const ttlMin =
    status.sandbox_ttl_sec != null
      ? Math.max(1, Math.ceil(status.sandbox_ttl_sec / 60))
      : 60;

  const handleStartSandbox = async () => {
    setBusyAction('start');
    try {
      const res = await startDemoSandbox(user?.rolle ?? undefined);
      if (res.tokens) {
        setTokens(res.tokens.access_token, res.tokens.refresh_token);
        setUser(res.tokens.user);
      }
      window.dispatchEvent(new CustomEvent('timestamps:sandbox-changed'));
      toast.success(`Eigene Demo-Sandbox gestartet (${Math.round(res.clone_duration_ms)} ms).`);
      if (res.tokens) {
        window.location.reload();
      }
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusyAction(null);
    }
  };

  const canStampTime = darfStempeln(user?.rolle, user?.erfasst_eigene_zeit);

  const handleQuickSwitch = async (rolle: DemoRolle) => {
    if (!needsDemoRoleSwitch(user, canStampTime, rolle)) return;
    setBusyAction('switch');
    try {
      const res = await demoLoginApi(rolle);
      setTokens(res.access_token, res.refresh_token);
      setUser(res.user);
      window.dispatchEvent(new CustomEvent('timestamps:sandbox-changed'));
      toast.success(`Demo-Ansicht gewechselt: ${res.user.vorname} ${res.user.nachname} (${res.user.rolle}).`);
      navigate(startrouteFor(res.user), { replace: true });
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusyAction(null);
    }
  };

  const handleResetSandbox = async () => {
    setBusyAction('reset');
    try {
      const res = await resetDemoSandbox(user?.rolle ?? undefined);
      if (res.tokens) {
        setTokens(res.tokens.access_token, res.tokens.refresh_token);
        setUser(res.tokens.user);
      }
      window.dispatchEvent(new CustomEvent('timestamps:sandbox-changed'));
      toast.success(`Demo-Sandbox zurückgesetzt (${Math.round(res.clone_duration_ms)} ms).`);
      if (res.tokens) {
        window.location.reload();
      }
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusyAction(null);
    }
  };

  const tr = (key: string, fallback: string): string => {
    const resolved = t(key);
    return resolved && resolved !== key ? resolved : fallback;
  };

  const sharedBadge = tr('demo.sharedBadge', 'Geteilte Demo');
  const sandboxBadge = tr('demo.sandboxBadge', 'Eigene 60-Min.-Sandbox');
  const sandboxActiveLabel = tr('demo.sandboxActive', 'Private Sandbox aktiv');
  const startSandboxLabel = tr('demo.startSandbox', '60-Min.-Sandbox starten');
  const resetSandboxLabel = tr('demo.resetSandbox', 'Sandbox zurücksetzen');
  const creatingSandboxLabel = tr('demo.creatingSandbox', 'Eigene 60-Min.-Sandbox wird erstellt…');
  const resettingSandboxLabel = tr('demo.resettingSandbox', 'Sandbox wird zurückgesetzt…');
  const wikiLabel = tr('demo.wikiHandbook', 'Handbuch & Wiki');
  const tourLabel = tr('demo.tourButton', 'Demo-Tour');
  const comparisonSummary = tr(
    'demo.comparisonSummary',
    'Öffentliche Geteilte Demo (für alle sichtbar, stündl. Reset) vs. Eigene Isolierte 60-Min.-Sandbox (private Testkopie nur für Ihre Sitzung).'
  );

  return (
    <div
      role="status"
      data-testid="demo-sandbox-banner"
      className={
        sandboxActive
          ? 'zr-schichtkante-laeuft border-b border-success-600/30 bg-success-50 px-4 py-2 text-xs text-ink'
          : 'zr-schichtkante-pause border-b border-warning-600/30 bg-warning-50 px-4 py-2 text-xs text-ink'
      }
    >
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <div className="flex w-full min-w-0 items-center justify-between gap-2 sm:w-auto sm:justify-start">
          <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
            <span className="inline-flex items-center gap-1.5 font-semibold text-ink">
              {sandboxActive ? (
                <ShieldCheck className="h-4 w-4 shrink-0 text-success-600" aria-hidden="true" />
              ) : (
                <FlaskConical className="h-4 w-4 shrink-0 text-warning-600" aria-hidden="true" />
              )}
              {sandboxActive
                ? `${sandboxActiveLabel} (${ttlMin} Min.)`
                : status.shared_tenant_name
                  ? `${sharedBadge} — ${status.shared_tenant_name}`
                  : sharedBadge}
            </span>
            {sandboxActive ? (
              <span
                data-testid="demo-mode-pill"
                className="hidden sm:inline-flex items-center gap-1 rounded-full border border-success-600/30 bg-surface px-2 py-0.5 text-[11px] font-semibold text-success-600 tabular-nums"
              >
                {sandboxBadge} · {ttlMin} Min.
              </span>
            ) : (
              <span
                data-testid="demo-mode-pill"
                className="hidden sm:inline-flex items-center gap-1 rounded-full border border-warning-600/30 bg-surface px-2 py-0.5 text-[11px] font-semibold text-ink"
              >
                {sharedBadge} vs. {sandboxBadge}
              </span>
            )}
            <span className="hidden text-ink-muted lg:inline">
              {sandboxActive
                ? (status.privacy_notice ??
                  'Ihre private Test-Sandbox zur Visualisierung — bitte keine echten personenbezogenen Daten eingeben; automatische Löschung nach 60 Min.')
                : comparisonSummary}
            </span>
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-expanded={mobileOpen}
            className="inline-flex min-h-[36px] shrink-0 items-center gap-1 rounded-md border border-ink-border bg-surface px-2.5 py-1 text-[11px] font-semibold text-ink sm:hidden"
          >
            <span>Demo-Menü</span>
            <ChevronDown
              className={`h-3.5 w-3.5 transition-transform ${mobileOpen ? 'rotate-180' : ''}`}
              aria-hidden="true"
            />
          </button>
        </div>

        <div
          className={`${mobileOpen ? 'flex' : 'hidden'} sm:flex min-w-0 flex-wrap items-center gap-1.5`}
        >
          {user && (
            <div className="inline-flex flex-wrap items-center gap-1 rounded-md border border-ink-border bg-surface p-0.5" role="group" aria-label="Demo-Rolle wechseln">
              {DEMO_SWITCH_ROLES.map((r) => {
                const activeRole = !needsDemoRoleSwitch(user, canStampTime, r.rolle);
                return (
                  <button
                    key={r.testId}
                    type="button"
                    disabled={busy}
                    aria-pressed={activeRole}
                    data-testid={r.testId}
                    onClick={() => void handleQuickSwitch(r.rolle)}
                    className={
                      activeRole
                        ? 'min-h-[36px] rounded px-2 py-1 text-[11px] font-bold bg-primary-600 text-primary-contrast'
                        : 'min-h-[36px] rounded px-2 py-1 text-[11px] font-medium text-ink-muted hover:bg-surface-sunken hover:text-ink'
                    }
                  >
                    {r.label}
                  </button>
                );
              })}
            </div>
          )}

          {user && (
            <Link
              to="/landing"
              data-testid="banner-landing-link"
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-border bg-surface px-2.5 py-1.5 text-xs font-semibold text-ink transition-colors hover:bg-surface-sunken"
            >
              <span>Landingpage</span>
            </Link>
          )}
          <button
            type="button"
            data-testid="banner-scenario-guide-btn"
            onClick={() => window.dispatchEvent(new CustomEvent(DEMO_SCENARIO_EVENT))}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-primary-600/40 bg-primary-50/70 px-2.5 py-1.5 text-xs font-semibold text-primary-ink transition-colors hover:bg-primary-100"
          >
            <ListChecks className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>Szenario-Tutorial</span>
          </button>

          <button
            type="button"
            data-testid="banner-video-help-btn"
            onClick={() => navigate(user ? '/hilfe' : '/demo-videos')}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-primary-600/40 bg-primary-50/70 px-2.5 py-1.5 text-xs font-semibold text-primary-ink transition-colors hover:bg-primary-100"
          >
            <PlayCircle className="h-3.5 w-3.5 shrink-0 text-primary-ink" aria-hidden="true" />
            <span>Video-Hilfe</span>
          </button>

          <a
            href={WIKI_HANDBOOK_URL}
            target="_blank"
            rel="noopener noreferrer"
            data-tour="banner-wiki"
            data-testid="banner-wiki-link"
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-border bg-surface px-2.5 py-1.5 text-xs font-semibold text-ink transition-colors hover:bg-surface-sunken"
          >
            <BookOpen className="h-3.5 w-3.5 shrink-0 text-primary-ink" aria-hidden="true" />
            <span>{wikiLabel}</span>
            <ExternalLink className="h-3 w-3 shrink-0 text-ink-muted" aria-hidden="true" />
          </a>

          <button
            type="button"
            data-tour="banner-tour"
            data-testid="banner-demo-tour-btn"
            onClick={() =>
              window.dispatchEvent(
                new CustomEvent(DEMO_TOUR_EVENT, { detail: { scope: user ? 'app' : 'login' } })
              )
            }
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-border bg-surface px-2.5 py-1.5 text-xs font-semibold text-ink transition-colors hover:border-primary-600 hover:bg-primary-50"
          >
            <Compass className="h-3.5 w-3.5 shrink-0 text-primary-ink" aria-hidden="true" />
            <span>{tourLabel}</span>
          </button>

          {sandboxActive ? (
            <button
              type="button"
              disabled={busy}
              aria-busy={busyAction === 'reset'}
              data-testid="reset-demo-sandbox-btn"
              onClick={() => void handleResetSandbox()}
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-semibold text-ink transition-colors hover:bg-surface-sunken disabled:opacity-70"
            >
              {busyAction === 'reset' ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin text-primary-ink" aria-hidden="true" />
              ) : (
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              <span>{busyAction === 'reset' ? resettingSandboxLabel : resetSandboxLabel}</span>
            </button>
          ) : (
            <div className="inline-flex items-center gap-1.5">
              <button
                type="button"
                disabled={busy}
                aria-busy={busyAction === 'start'}
                data-testid="banner-start-sandbox-btn"
                onClick={() => void handleStartSandbox()}
                className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md bg-primary-600 px-3 py-1.5 text-xs font-semibold text-primary-contrast transition-colors hover:bg-primary-700 disabled:opacity-70"
              >
                {busyAction === 'start' ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                <span>{busyAction === 'start' ? creatingSandboxLabel : startSandboxLabel}</span>
              </button>
              <InfoTooltip
                title={tr('demo.tooltipTitle', 'Demo-Modi im Vergleich')}
                text={tr(
                  'demo.tooltipText',
                  'In der geteilten Demo testen alle Besucher gemeinsam mit stündlichem Reset. Die 60-Min.-Sandbox erstellt eine isolierte Testumgebung nur für Ihre aktuelle Sitzung.'
                )}
                align="right"
              />
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
