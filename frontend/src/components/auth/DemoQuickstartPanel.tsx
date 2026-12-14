/**
 * DemoQuickstartPanel
 * Getrennter Demo-Schnellstart neben dem unverfälschten Original-Login:
 * 60-Min.-DSGVO-Sandbox (Start + Sofort-Löschen), 4 Praxis-Rollen,
 * diskret eingeklappter Admin-/Backoffice-Bereich sowie Hilfelinks.
 */

import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  Code2,
  Compass,
  ExternalLink,
  FlaskConical,
  HardHat,
  Loader2,
  PlayCircle,
  Scale,
  Shield,
  Trash2,
  Users,
} from 'lucide-react';
import { useAuth } from '../../hooks';
import { useI18n } from '../../i18n';
import { DemoTourOverlay } from '../layout/DemoTourOverlay';
import { DEMO_TOUR_EVENT, getCachedDemoMode, WIKI_HANDBOOK_URL } from '../layout/demoUtils';
import { useAuthStore } from '../../store';
import { startrouteFor } from '../../types';
import { Card, CardContent, CardHeader, CardTitle } from '../common';
import { getErrorMessage } from '../../services';
import {
  deleteDemoSandbox,
  fetchDemoStatus,
  startDemoSandbox,
  type DemoRolle,
} from '../../services/authService';
import { clearTokens } from '../../services/tokenStorage';

export interface DemoQuickstartPanelProps {
  portal?: 'employee' | 'admin';
  darkSurface?: boolean;
}

export const DemoQuickstartPanel: React.FC<DemoQuickstartPanelProps> = ({
  portal = 'employee',
  darkSurface = false,
}) => {
  const navigate = useNavigate();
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
    navigate(startrouteFor(useAuthStore.getState().user));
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
      className={
        darkSurface
          ? 'w-full max-w-md border-[#332E27] bg-[#1F1D19] text-[#ECEBE6]'
          : 'w-full max-w-lg border-ink-border bg-surface'
      }
    >
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex items-center gap-2">
            <FlaskConical
              className={`h-4 w-4 ${darkSurface ? 'text-primary-400' : 'text-primary-600'}`}
              aria-hidden="true"
            />
            <CardTitle className={darkSurface ? 'text-base text-[#ECEBE6]' : 'text-base text-ink'}>
              {isAdminPortal
                ? 'Demo-Vorschau · Admin-Portal'
                : 'Demo-Schnellstart · Mustermann Bau GmbH'}
            </CardTitle>
          </div>
          <span
            className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
              sandboxActive
                ? 'border border-success-600/40 bg-success-50 text-success-700'
                : darkSurface
                  ? 'border border-[#3D3730] bg-[#292520] text-[#D7D4CC]'
                  : 'border border-warning-600/40 bg-warning-50 text-ink'
            }`}
          >
            {sandboxActive ? 'Private 60-Min.-Sandbox' : 'Geteilte Demo'}
          </span>
        </div>
        <p className={`text-xs leading-relaxed ${darkSurface ? 'text-[#B8B4AA]' : 'text-ink-muted'}`}>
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
            <p
              data-testid="demo-sandbox-hint"
              className={`text-xs font-medium ${darkSurface ? 'text-emerald-300' : 'text-success-600'}`}
            >
              {sandboxHint}
            </p>
          )}
          <p className={`text-[11px] ${darkSurface ? 'text-[#A8A69E]' : 'text-ink-muted'}`}>
            Keine echten Personendaten eingeben; automatische Löschung nach 60 Min. (oder sofort per Klick).
          </p>
        </div>

        {/* Role Buttons */}
        {isAdminPortal ? (
          <div className="space-y-3" data-tour="demo-roles">
            <button
              type="button"
              disabled={isLoading}
              data-testid="demo-login-admin"
              onClick={() => void handleDemoLogin('admin')}
              className="flex min-h-[44px] w-full items-center justify-center gap-2 rounded-md border border-primary-500/60 bg-primary-600 px-3 py-2 text-xs font-semibold text-white transition-colors hover:bg-primary-700 disabled:opacity-50"
            >
              <Shield className="h-4 w-4" aria-hidden="true" />
              <span>Als Demo-Admin anmelden</span>
            </button>
            <div className="text-center">
              <Link
                to="/login"
                className="text-xs font-medium text-primary-300 hover:underline"
              >
                ← Zurück zum Mitarbeiter- &amp; Bauleiter-Portal
              </Link>
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2" data-tour="demo-roles">
              <button
                type="button"
                disabled={isLoading}
                onClick={() => void handleDemoLogin('mitarbeiter')}
                data-testid="demo-login-mitarbeiter"
                className="flex min-h-[48px] flex-col items-center justify-center rounded-md border border-ink-border bg-surface-canvas px-3 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:border-primary-600 hover:bg-primary-50 hover:text-primary-700 disabled:opacity-50"
              >
                <HardHat className="mb-1 h-4 w-4 text-primary-600" aria-hidden="true" />
                <span className="font-semibold">Mitarbeiter</span>
                <span className="text-[10px] text-ink-muted">Kommen / Gehen</span>
              </button>
              <button
                type="button"
                disabled={isLoading}
                onClick={() => void handleDemoLogin('mitarbeiter_auftrag')}
                data-testid="demo-login-auftrag"
                className="flex min-h-[48px] flex-col items-center justify-center rounded-md border border-ink-border bg-surface-canvas px-3 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:border-primary-600 hover:bg-primary-50 hover:text-primary-700 disabled:opacity-50"
              >
                <HardHat className="mb-1 h-4 w-4 text-sky-600" aria-hidden="true" />
                <span className="font-semibold">Monteur</span>
                <span className="text-[10px] text-ink-muted">Auftragsbezogen</span>
              </button>
              <button
                type="button"
                disabled={isLoading}
                onClick={() => void handleDemoLogin('kolonnenfuehrer')}
                data-testid="demo-login-kolonne"
                className="flex min-h-[48px] flex-col items-center justify-center rounded-md border border-ink-border bg-surface-canvas px-3 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:border-primary-600 hover:bg-primary-50 hover:text-primary-700 disabled:opacity-50"
              >
                <Users className="mb-1 h-4 w-4 text-primary-600" aria-hidden="true" />
                <span className="font-semibold">Kolonnenführer</span>
                <span className="text-[10px] text-ink-muted">Kolonne (Einzelwahl)</span>
              </button>
              <button
                type="button"
                disabled={isLoading}
                onClick={() => void handleDemoLogin('kolonnenfuehrer_multi')}
                data-testid="demo-login-multikolonne"
                className="flex min-h-[48px] flex-col items-center justify-center rounded-md border border-ink-border bg-surface-canvas px-3 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:border-primary-600 hover:bg-primary-50 hover:text-primary-700 disabled:opacity-50"
              >
                <Users className="mb-1 h-4 w-4 text-emerald-600" aria-hidden="true" />
                <span className="font-semibold">Bauleiter</span>
                <span className="text-[10px] text-ink-muted">Multikolonne</span>
              </button>
            </div>

            {/* Kaschierte/eingeklappte Admin-Vorschau */}
            <details
              data-testid="demo-admin-drawer"
              className="group rounded-md border border-ink-border bg-surface-canvas/70 px-3 py-2 text-xs"
            >
              <summary className="flex cursor-pointer list-none items-center justify-between font-medium text-ink-muted hover:text-ink">
                <span className="inline-flex items-center gap-1.5">
                  <Shield className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
                  <span>Backoffice &amp; Admin-Vorschau (separates Portal)</span>
                </span>
                <ChevronDown
                  className="h-3.5 w-3.5 transition-transform group-open:rotate-180"
                  aria-hidden="true"
                />
              </summary>
              <div className="mt-2.5 space-y-2 border-t border-ink-border pt-2.5 text-[11px] text-ink-muted">
                <p>
                  Im Echtbetrieb ist der Verwaltungszugang strikt vom Mitarbeiter-Login unter{' '}
                  <code>/admin/login</code> getrennt. Für Gutachter gibt es das separate
                  Admin-Demo-Portal:
                </p>
                <div className="flex flex-wrap gap-2">
                  <Link
                    to="/admin/login"
                    data-testid="demo-admin-portal-link"
                    className="inline-flex min-h-[36px] items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surface-sunken"
                  >
                    <Shield className="h-3.5 w-3.5 text-primary-600" aria-hidden="true" />
                    <span>Zum Admin-Portal →</span>
                  </Link>
                </div>
              </div>
            </details>
          </div>
        )}

        {/* Help, Legal Compass & API Sandbox Strip */}
        <div
          className={`grid grid-cols-2 gap-2 border-t pt-3 ${
            darkSurface ? 'border-[#332E27]' : 'border-ink-border'
          }`}
        >
          <Link
            to="/demo-videos"
            data-testid="login-video-help-link"
            className={`inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs font-semibold transition-colors ${
              darkSurface
                ? 'border-[#3D3730] bg-[#292520] text-[#ECEBE6] hover:bg-[#332E27]'
                : 'border-primary-600/40 bg-primary-50/70 text-primary-700 hover:bg-primary-100'
            }`}
          >
            <PlayCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>Video-Anleitungen</span>
          </Link>
          <Link
            to="/rechtskompass"
            data-testid="login-rechtskompass-link"
            className={`inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs font-semibold transition-colors ${
              darkSurface
                ? 'border-[#3D3730] bg-[#292520] text-[#ECEBE6] hover:bg-[#332E27]'
                : 'border-ink-border bg-surface-canvas text-ink hover:bg-surface-sunken'
            }`}
          >
            <Scale className="h-3.5 w-3.5 shrink-0 text-primary-600" aria-hidden="true" />
            <span>Rechtskompass</span>
          </Link>
          <a
            href={WIKI_HANDBOOK_URL}
            target="_blank"
            rel="noopener noreferrer"
            data-tour="demo-wiki"
            data-testid="login-wiki-link"
            className={`inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs font-semibold transition-colors ${
              darkSurface
                ? 'border-[#3D3730] bg-[#292520] text-[#ECEBE6] hover:bg-[#332E27]'
                : 'border-ink-border bg-surface text-ink hover:bg-surface-sunken'
            }`}
          >
            <BookOpen className="h-3.5 w-3.5 shrink-0 text-primary-600" aria-hidden="true" />
            <span>{tr('demo.wikiHandbook', 'Handbuch & Wiki')}</span>
            <ExternalLink className="h-3 w-3 shrink-0 opacity-70" aria-hidden="true" />
          </a>
          <button
            type="button"
            data-testid="login-demo-tour-btn"
            onClick={() =>
              window.dispatchEvent(
                new CustomEvent(DEMO_TOUR_EVENT, { detail: { scope: 'login' } })
              )
            }
            className={`inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs font-semibold transition-colors ${
              darkSurface
                ? 'border-[#3D3730] bg-[#292520] text-[#ECEBE6] hover:bg-[#332E27]'
                : 'border-ink-border bg-surface-sunken text-ink hover:border-primary-600 hover:bg-primary-50'
            }`}
          >
            <Compass className="h-3.5 w-3.5 shrink-0 text-primary-600" aria-hidden="true" />
            <span>{tr('demo.tourButton', 'Demo-Tour')}</span>
          </button>
          <a
            href="/api-sandbox/"
            data-testid="login-api-sandbox-link"
            className={`col-span-2 inline-flex min-h-[38px] items-center justify-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
              darkSurface
                ? 'border-[#3D3730] bg-[#161513] text-[#D7D4CC] hover:bg-[#292520]'
                : 'border-ink-border bg-surface-canvas text-ink-muted hover:text-ink'
            }`}
          >
            <Code2 className="h-3.5 w-3.5 shrink-0 text-primary-600" aria-hidden="true" />
            <span>Eigenständige REST-API-Sandbox (/api-sandbox/) öffnen →</span>
          </a>
        </div>

        <DemoTourOverlay scope="login" active={demoMode} />
      </CardContent>
    </Card>
  );
};
