/**
 * DemoBanner Component (§ 10.4 Per-Session Demo-Sandbox)
 * Zeigt bei aktivem DEMO_MODE=true die isolierte Sandbox-Laufzeit (60 Min.),
 * den Datenschutz-Hinweis sowie 1-Klick-Start & -Reset der eigenen Sandbox.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { FlaskConical, RotateCcw, ShieldCheck } from 'lucide-react';
import toast from 'react-hot-toast';
import {
  fetchDemoStatus,
  resetDemoSandbox,
  startDemoSandbox,
  type DemoStatus,
} from '../../services/authService';
import { getErrorMessage } from '../../services/api';
import { setTokens } from '../../services/tokenStorage';
import { useAuthStore } from '../../store';

let cachedDemoMode: boolean | null =
  import.meta.env.VITE_DEMO_MODE === 'true' ? true : null;
let inFlightDemoStatus: Promise<DemoStatus> | null = null;

function fetchDemoStatusDeduped(): Promise<DemoStatus> {
  if (!inFlightDemoStatus) {
    inFlightDemoStatus = fetchDemoStatus().finally(() => {
      inFlightDemoStatus = null;
    });
  }
  return inFlightDemoStatus;
}

export const DemoBanner: React.FC = () => {
  const user = useAuthStore((s) => s.user);
  const setUser = useAuthStore((s) => s.setUser);
  const [status, setStatus] = useState<DemoStatus | null>(
    cachedDemoMode ? { demo_mode: true, reset_interval: '60 Min. (private Sandbox)' } : null
  );
  const [busy, setBusy] = useState(false);

  const ladeStatus = useCallback(async () => {
    const res = await fetchDemoStatus();
    cachedDemoMode = res.demo_mode;
    setStatus(res);
  }, []);

  useEffect(() => {
    let active = true;
    void fetchDemoStatusDeduped().then((res) => {
      if (!active) return;
      cachedDemoMode = res.demo_mode;
      setStatus(res);
    });
    const onChanged = () => {
      void ladeStatus();
    };
    window.addEventListener('zeitralle:sandbox-changed', onChanged);
    return () => {
      active = false;
      window.removeEventListener('zeitralle:sandbox-changed', onChanged);
    };
  }, [ladeStatus]);

  if (!status?.demo_mode) return null;

  const sandboxActive = Boolean(status.sandbox_active);
  const ttlMin =
    status.sandbox_ttl_sec != null
      ? Math.max(1, Math.ceil(status.sandbox_ttl_sec / 60))
      : 60;

  const handleStartSandbox = async () => {
    setBusy(true);
    try {
      const res = await startDemoSandbox(user?.rolle ?? undefined);
      if (res.tokens) {
        setTokens(res.tokens.access_token, res.tokens.refresh_token);
        setUser(res.tokens.user);
      }
      window.dispatchEvent(new CustomEvent('zeitralle:sandbox-changed'));
      toast.success(`Eigene Demo-Sandbox gestartet (${Math.round(res.clone_duration_ms)} ms).`);
      if (res.tokens) {
        window.location.reload();
      }
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleResetSandbox = async () => {
    setBusy(true);
    try {
      const res = await resetDemoSandbox(user?.rolle ?? undefined);
      if (res.tokens) {
        setTokens(res.tokens.access_token, res.tokens.refresh_token);
        setUser(res.tokens.user);
      }
      window.dispatchEvent(new CustomEvent('zeitralle:sandbox-changed'));
      toast.success(`Demo-Sandbox zurückgesetzt (${Math.round(res.clone_duration_ms)} ms).`);
      if (res.tokens) {
        window.location.reload();
      }
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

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
        <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
          <span className="inline-flex items-center gap-1.5 font-semibold text-ink">
            {sandboxActive ? (
              <ShieldCheck className="h-4 w-4 shrink-0 text-success-600" aria-hidden="true" />
            ) : (
              <FlaskConical className="h-4 w-4 shrink-0 text-warning-600" aria-hidden="true" />
            )}
            {sandboxActive
              ? `Private Test-Sandbox aktiv (noch ${ttlMin} Min.)`
              : 'Öffentliche Live-Demo — Mustermann Bau GmbH'}
          </span>
          <span className="text-ink-muted">
            {status.privacy_notice ??
              'Ihre private Test-Sandbox zur Visualisierung — bitte keine echten personenbezogenen Daten eingeben; automatische Löschung nach 60 Min.'}
          </span>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          {sandboxActive ? (
            <button
              type="button"
              disabled={busy}
              data-testid="reset-demo-sandbox-btn"
              onClick={() => void handleResetSandbox()}
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-semibold text-ink transition-colors hover:bg-surface-sunken disabled:opacity-50"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Demo zurücksetzen
            </button>
          ) : (
            <button
              type="button"
              disabled={busy}
              data-testid="banner-start-sandbox-btn"
              onClick={() => void handleStartSandbox()}
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md bg-primary-600 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-primary-700 disabled:opacity-50"
            >
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Eigene Demo-Sandbox starten
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
