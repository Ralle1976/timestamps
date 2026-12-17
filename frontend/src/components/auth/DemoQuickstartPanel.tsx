/**
 * DemoQuickstartPanel
 * Getrennter Demo-Schnellstart neben dem unverfälschten Original-Login:
 * 60-Min.-DSGVO-Sandbox (Start + Sofort-Löschen), 4 Praxis-Rollen,
 * diskret eingeklappter Admin-/Backoffice-Bereich sowie Hilfelinks.
 */

import React, { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { AlertCircle, CheckCircle2, FlaskConical, Loader2, Trash2 } from 'lucide-react';
import { useAuth } from '../../hooks';
import { useI18n } from '../../i18n';
import { DemoTourOverlay } from '../layout/DemoTourOverlay';
import {
  demoTenantName,
  getCachedDemoMode,
  getCachedSharedTenantName,
  resolvePostLoginRoute,
} from '../layout/demoUtils';
import { useAuthStore } from '../../store';
import { Card, CardContent, CardHeader, CardTitle } from '../common';
import { getErrorMessage } from '../../services';
import {
  deleteDemoSandbox,
  fetchDemoStatus,
  startDemoSandbox,
  type DemoRolle,
} from '../../services/authService';
import { clearTokens } from '../../services/tokenStorage';
import { DemoQuickstartLinks } from './DemoQuickstartLinks';
import { DemoQuickstartRoleButtons } from './DemoQuickstartRoleButtons';

export interface DemoQuickstartPanelProps {
  portal?: 'employee' | 'admin';
}

export const DemoQuickstartPanel: React.FC<DemoQuickstartPanelProps> = ({
  portal = 'employee',
}) => {
  const navigate = useNavigate();
  const location = useLocation();
  const { demoLogin, isLoading } = useAuth();
  const { t } = useI18n();
  const tr = (key: string, fallback: string) => {
    const resolved = t(key);
    return resolved && resolved !== key ? resolved : fallback;
  };
  const isAdminPortal = portal === 'admin';

  const [demoMode, setDemoMode] = useState<boolean>(
    () => getCachedDemoMode() === true || import.meta.env.VITE_DEMO_MODE === 'true'
  );
  const [sandboxActive, setSandboxActive] = useState<boolean>(false);
  const [tenantName, setTenantName] = useState<string | null>(getCachedSharedTenantName);
  const [sandboxBusy, setSandboxBusy] = useState<boolean>(false);
  const [sandboxDeleteBusy, setSandboxDeleteBusy] = useState<boolean>(false);
  const [sandboxHint, setSandboxHint] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadStatus = () => {
      fetchDemoStatus().then((res) => {
        if (!active) return;
        setDemoMode(res.demo_mode);
        setSandboxActive(Boolean(res.sandbox_active));
        setTenantName(demoTenantName(res));
      });
    };
    loadStatus();
    window.addEventListener('timestamps:sandbox-changed', loadStatus);
    return () => {
      active = false;
      window.removeEventListener('timestamps:sandbox-changed', loadStatus);
    };
  }, []);

  if (!demoMode) return null;

  const navigateStartroute = () => {
    navigate(resolvePostLoginRoute(location.state, useAuthStore.getState().user));
  };

  const handleStartSandbox = async () => {
    setError(null);
    setSandboxBusy(true);
    try {
      const res = await startDemoSandbox();
      setSandboxActive(true);
      setSandboxHint(
        `Private 60-Min.-Sandbox aktiv (${res.clone_duration_ms > 0 ? `${Math.round(res.clone_duration_ms)} ms` : 'bereit'}) — jetzt Rolle wählen.`
      );
      window.dispatchEvent(new CustomEvent('timestamps:sandbox-changed'));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSandboxBusy(false);
    }
  };

  const handleDeleteSandbox = async () => {
    setError(null);
    setSandboxDeleteBusy(true);
    try {
      const res = await deleteDemoSandbox();
      setSandboxActive(false);
      clearTokens();
      useAuthStore.getState().setUser(null);
      setSandboxHint(res.message);
      window.dispatchEvent(new CustomEvent('timestamps:sandbox-changed'));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSandboxDeleteBusy(false);
    }
  };

  const handleDemoLogin = async (rolle: DemoRolle) => {
    setError(null);
    try {
      await demoLogin(rolle);
      navigateStartroute();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Card
      variant="elevated"
      data-testid="demo-quickstart-panel"
      className="w-full max-w-lg border-ink-border bg-surface"
    >
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex items-center gap-2">
            <FlaskConical className="h-4 w-4 text-primary-600" aria-hidden="true" />
            <CardTitle className="text-base text-ink">
              {isAdminPortal
                ? 'Demo-Vorschau · Admin-Portal'
                : `Demo-Schnellstart${tenantName ? ` · ${tenantName}` : ''}`}
            </CardTitle>
          </div>
          <span
            className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
              sandboxActive
                ? 'border border-success-600/40 bg-success-50 text-success-700'
                : 'border border-warning-600/40 bg-warning-50 text-ink'
            }`}
          >
            {sandboxActive ? 'Private 60-Min.-Sandbox' : 'Geteilte Demo'}
          </span>
        </div>
        <p className="text-xs leading-relaxed text-ink-muted">
          {isAdminPortal
            ? 'Separate Verwaltungsvorschau mit Live-Cockpit, Ressourcenplaner Pro und WebXR VR/AR-Schaltzentrale.'
            : 'Links sehen Sie den unveränderten Original-Login. Hier testen Sie ohne Zugangsdaten eine eigene 60-Min.-DSGVO-Sandbox oder wechseln direkt in eine Praxis-Rolle.'}
        </p>
      </CardHeader>

      <CardContent className="space-y-4">
        {error && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-danger-600/30 bg-danger-50 px-3 py-2 text-xs text-danger-700"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {/* Sandbox Controls + Instant DSGVO Delete */}
        <div className="space-y-2" data-tour="demo-sandbox">
          <div className="flex flex-col gap-2 sm:flex-row">
            <button
              type="button"
              disabled={sandboxBusy || sandboxDeleteBusy || isLoading}
              aria-busy={sandboxBusy}
              data-testid="start-demo-sandbox-btn"
              onClick={() => void handleStartSandbox()}
              className={
                sandboxActive
                  ? 'flex min-h-[44px] flex-1 items-center justify-center gap-2 rounded-md border border-success-600/40 bg-success-50 px-3 py-2 text-xs font-semibold text-ink transition-colors'
                  : 'flex min-h-[44px] flex-1 items-center justify-center gap-2 rounded-md border border-warning-600/40 bg-warning-50 px-3 py-2 text-xs font-semibold text-ink transition-colors hover:bg-surface-sunken disabled:opacity-70'
              }
            >
              {sandboxBusy ? (
                <Loader2 className="h-4 w-4 animate-spin text-primary-600" aria-hidden="true" />
              ) : sandboxActive ? (
                <CheckCircle2 className="h-4 w-4 text-success-600" aria-hidden="true" />
              ) : (
                <FlaskConical className="h-4 w-4 text-warning-600" aria-hidden="true" />
              )}
              <span>
                {sandboxBusy
                  ? tr('demo.creatingSandbox', 'Eigene 60-Min.-Sandbox wird erstellt…')
                  : sandboxActive
                    ? 'Eigene Demo-Sandbox ist aktiv (60 Min.)'
                    : 'Eigene 60-Min.-Sandbox starten'}
              </span>
            </button>

            {sandboxActive && (
              <button
                type="button"
                disabled={sandboxDeleteBusy || sandboxBusy || isLoading}
                aria-busy={sandboxDeleteBusy}
                data-testid="delete-demo-sandbox-btn"
                onClick={() => void handleDeleteSandbox()}
                className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-md border border-danger-600/40 bg-danger-50 px-3 py-2 text-xs font-semibold text-danger-700 transition-colors hover:bg-danger-100 disabled:opacity-60"
              >
                {sandboxDeleteBusy ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                <span>Sofort löschen</span>
              </button>
            )}
          </div>

          {sandboxHint && (
            <p data-testid="demo-sandbox-hint" className="text-xs font-medium text-success-600">
              {sandboxHint}
            </p>
          )}
          <p className="text-[11px] text-ink-muted">
            Keine echten Personendaten eingeben; automatische Löschung nach 60 Min. (oder sofort per
            Klick).
          </p>
        </div>

        <DemoQuickstartRoleButtons
          isAdminPortal={isAdminPortal}
          isLoading={isLoading}
          onDemoLogin={(rolle) => void handleDemoLogin(rolle)}
        />

        <DemoQuickstartLinks
          wikiLabel={tr('demo.wikiHandbook', 'Handbuch & Wiki')}
          tourLabel={tr('demo.tourButton', 'Demo-Tour')}
        />

        <DemoTourOverlay scope="login" active={demoMode} />
      </CardContent>
    </Card>
  );
};
