/**
 * LoginForm Component
 * Login-Formular (email + password). Das Mandant-Slug-Feld erscheint nur,
 * wenn das Backend mit 400 antwortet (E-Mail mandanten-übergreifend mehrdeutig).
 */

import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  LogIn,
  Building2,
  AlertCircle,
  Shield,
  Users,
  HardHat,
  Fingerprint,
  FlaskConical,
  CheckCircle2,
  Loader2,
  BookOpen,
  Compass,
  ExternalLink,
  PlayCircle,
} from 'lucide-react';
import { useAuth } from '../../hooks';
import { useI18n } from '../../i18n';
import { DemoTourOverlay } from '../layout/DemoTourOverlay';
import { DEMO_TOUR_EVENT, WIKI_HANDBOOK_URL } from '../layout/demoUtils';
import { useAuthStore, MfaChallengeRequired } from '../../store';
import { startrouteFor, type MfaLoginChallenge } from '../../types';
import { Button, Card, CardHeader, CardTitle, CardContent } from '../common';
import { getErrorMessage, getErrorStatus } from '../../services';
import { MfaGate } from './MfaGate';
import {
  fetchDemoStatus,
  startDemoSandbox,
  type DemoRolle,
} from '../../services/authService';
import { isWebAuthnSupported } from '../../utils/webauthn';

import { isAdminPortalHost } from '../../utils/adminPortal';

export interface LoginFormProps {
  portal?: 'employee' | 'admin';
}

export const LoginForm: React.FC<LoginFormProps> = ({ portal }) => {
  const navigate = useNavigate();
  const { login, adminLogin, loginWithPasskey, demoLogin, isLoading } = useAuth();
  const { t } = useI18n();
  const tr = (key: string, fallback: string) => {
    const resolved = t(key);
    return resolved && resolved !== key ? resolved : fallback;
  };
  const isAdminPortal = (portal ?? (isAdminPortalHost() ? 'admin' : 'employee')) === 'admin';
  const supportsPasskey = isWebAuthnSupported();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [tenantSlug, setTenantSlug] = useState('');
  const [needsTenantSlug, setNeedsTenantSlug] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [challenge, setChallenge] = useState<MfaLoginChallenge | null>(null);
  const [demoMode, setDemoMode] = useState<boolean>(import.meta.env.VITE_DEMO_MODE === 'true');
  const [sandboxActive, setSandboxActive] = useState<boolean>(false);
  const [sandboxBusy, setSandboxBusy] = useState<boolean>(false);
  const [sandboxHint, setSandboxHint] = useState<string | null>(null);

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

  // Startroute nach Login je Rolle (v2 MS 1): Backoffice → Cockpit,
  // Stempel-Rollen → "Meine Zeit". getState(), weil der Hook-Closure-User
  // nach dem await veraltet wäre.
  const navigateStartroute = () => {
    navigate(startrouteFor(useAuthStore.getState().user));
  };

  // 2FA-Challenge (MS 7): Backend liefert statt Token-Pair einen
  // mfa_token -> MfaGate uebernimmt (Setup oder TOTP-Eingabe).
  if (challenge) {
    return (
      <MfaGate
        challenge={challenge}
        onErfolg={(pair) => {
          useAuthStore.getState().completeMfaLogin(pair);
          navigateStartroute();
        }}
        onAbbrechen={() => setChallenge(null)}
      />
    );
  }

  const handleStartSandbox = async () => {
    setError(null);
    setSandboxBusy(true);
    try {
      const res = await startDemoSandbox();
      setSandboxActive(true);
      setSandboxHint(
        `Private Sandbox aktiv (${res.clone_duration_ms > 0 ? `${Math.round(res.clone_duration_ms)} ms` : '60 Min.'}) — jetzt Rolle wählen.`
      );
      window.dispatchEvent(new CustomEvent('timestamps:sandbox-changed'));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSandboxBusy(false);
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

  const handlePasskeyLogin = async () => {
    setError(null);
    try {
      const slug = needsTenantSlug ? tenantSlug.trim() : undefined;
      await loginWithPasskey(isAdminPortal ? 'admin' : 'employee', email.trim() || undefined, slug);
      navigateStartroute();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!email || !password) {
      setError('Bitte E-Mail und Passwort eingeben');
      return;
    }
    if (needsTenantSlug && !tenantSlug.trim()) {
      setError('Bitte den Mandant (Kurzname) angeben');
      return;
    }

    setError(null);
    try {
      const slug = needsTenantSlug ? tenantSlug.trim() : undefined;
      if (isAdminPortal) {
        await adminLogin(email, password, slug);
      } else {
        await login(email, password, slug);
      }
      navigateStartroute();
    } catch (err) {
      if (err instanceof MfaChallengeRequired) {
        setChallenge(err.challenge);
        return;
      }
      if (getErrorStatus(err) === 400) {
        // Mehrdeutige E-Mail über Mandanten hinweg → Mandant-Feld anzeigen
        setNeedsTenantSlug(true);
      }
      setError(getErrorMessage(err));
    }
  };

  return (
    <Card variant="elevated" className="zr-schichtkante-akzent w-full max-w-md">
      <CardHeader>
        <div className="flex flex-col items-center gap-2 text-center">
          {isAdminPortal ? (
            <>
              <span className="inline-flex items-center gap-1.5 rounded-md border border-ink-strong bg-ink px-3 py-1 text-xs font-semibold text-surface">
                <Shield className="h-3.5 w-3.5 text-primary-400" aria-hidden="true" />
                Geschützter Verwaltungszugang
              </span>
              <CardTitle>TimeStamps Admin-Portal</CardTitle>
              <p className="text-xs text-ink-muted">
                Getrennter Zugang für Mandanten-Administratoren (2FA-geschützt, sofern aktiviert).
              </p>
            </>
          ) : (
            <div className="flex items-center justify-center gap-2">
              <LogIn className="h-6 w-6 text-primary-600" aria-hidden="true" />
              <CardTitle>TimeStamps Login</CardTitle>
            </div>
          )}
        </div>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Email */}
          <div>
            <label htmlFor="email" className="mb-1 block text-sm font-medium text-ink">
              E-Mail
            </label>
            <input
              id="email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-4 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-primary-600"
              placeholder="max.mustermann@example.com"
              disabled={isLoading}
              autoComplete="email"
            />
          </div>

          {/* Password */}
          <div>
            <label htmlFor="password" className="mb-1 block text-sm font-medium text-ink">
              Passwort
            </label>
            <input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-4 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-primary-600"
              placeholder="••••••••"
              disabled={isLoading}
              autoComplete="current-password"
            />
          </div>

          {/* Mandant — nur bei mehrdeutiger E-Mail (Backend 400) */}
          {needsTenantSlug && (
            <div>
              <label htmlFor="tenant_slug" className="mb-1 block text-sm font-medium text-ink">
                <Building2 className="me-1 inline h-4 w-4 text-ink-muted" aria-hidden="true" />
                Mandant (Kurzname)
              </label>
              <input
                id="tenant_slug"
                type="text"
                value={tenantSlug}
                onChange={(e) => setTenantSlug(e.target.value)}
                className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-4 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-primary-600"
                placeholder="z.B. baufirma-mueller"
                disabled={isLoading}
                autoComplete="organization"
                autoFocus
              />
              <p className="mt-1 text-xs text-ink-muted">
                Diese E-Mail existiert in mehreren Mandanten — bitte Mandant angeben.
              </p>
            </div>
          )}

          {/* Fehleranzeige */}
          {error && (
            <div
              role="alert"
              className="zr-schichtkante-blockiert flex items-start gap-2 rounded-lg border border-danger-600/30 bg-danger-50 px-4 py-3 text-sm text-danger-600"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          {/* Submit Button */}
          <Button
            type="submit"
            variant="primary"
            size="lg"
            fullWidth
            isLoading={isLoading}
          >
            Anmelden
          </Button>

          {supportsPasskey && (
            <Button
              type="button"
              variant="secondary"
              size="md"
              fullWidth
              disabled={isLoading}
              onClick={() => void handlePasskeyLogin()}
            >
              <Fingerprint className="me-1.5 h-4 w-4" aria-hidden="true" />
              Mit Smartphone-Biometrie / Passkey anmelden
            </Button>
          )}

          <div className="text-center">
            <Link
              to="/passwort-vergessen"
              className="inline-flex min-h-[44px] items-center text-sm font-medium text-primary-700 hover:underline"
            >
              Passwort vergessen?
            </Link>
          </div>
        </form>

        {demoMode && (
          <div className="mt-6 border-t border-ink-border pt-5">
            <p className="mb-3 text-center text-xs font-semibold text-ink-muted">
              {isAdminPortal
                ? '1-Klick Admin-Demo (Mustermann Bau GmbH)'
                : '1-Klick Demo-Zugang (Mustermann Bau GmbH)'}
            </p>
            <div className="mb-3 space-y-2" data-tour="demo-sandbox">
              <div className="rounded-md border border-ink-border bg-surface-canvas px-3 py-2 text-center text-[11px] text-ink-muted">
                <span className="mb-1 inline-flex items-center rounded-full border border-ink-border bg-surface px-2 py-0.5 text-[10px] font-semibold text-ink">
                  Öffentliche Geteilte Demo vs. Eigene Isolierte 60-Min.-Sandbox
                </span>
                <p>
                  Öffentliche Geteilte Demo (für alle sichtbar, stündl. Reset) vs. Eigene Isolierte
                  60-Min.-Sandbox (private Kopie ohne Störung anderer — ideal für Design-, Regel-
                  &amp; Stempeltests).
                </p>
              </div>
              <button
                type="button"
                disabled={sandboxBusy || isLoading}
                aria-busy={sandboxBusy}
                data-testid="start-demo-sandbox-btn"
                onClick={() => void handleStartSandbox()}
                className={
                  sandboxActive
                    ? 'flex min-h-[44px] w-full items-center justify-center gap-2 rounded-md border border-success-600/40 bg-success-50 px-3 py-2 text-xs font-semibold text-ink transition-colors'
                    : 'flex min-h-[44px] w-full items-center justify-center gap-2 rounded-md border border-warning-600/40 bg-warning-50 px-3 py-2 text-xs font-semibold text-ink transition-colors hover:bg-surface-sunken disabled:opacity-70'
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
                      : 'Eigene Demo-Sandbox starten'}
                </span>
              </button>
              {sandboxHint && (
                <p data-testid="demo-sandbox-hint" className="text-center text-[11px] font-medium text-success-600">
                  {sandboxHint}
                </p>
              )}
              <p className="text-center text-[11px] text-ink-muted">
                Ihre private Test-Sandbox zur Visualisierung — bitte keine echten personenbezogenen Daten eingeben; automatische Löschung nach 60 Min.
              </p>
            </div>
            {isAdminPortal ? (
              <div data-tour="demo-roles">
                <button
                  type="button"
                  disabled={isLoading}
                  onClick={() => void handleDemoLogin('admin')}
                  className="flex min-h-[44px] w-full items-center justify-center gap-2 rounded-md border border-ink-strong bg-surface-canvas px-3 py-2 text-xs font-semibold text-ink transition-colors duration-150 hover:border-primary-600 hover:bg-primary-50 hover:text-primary-700 disabled:opacity-50"
                >
                  <Shield className="h-4 w-4 text-primary-600" aria-hidden="true" />
                  <span>Als Demo-Admin anmelden</span>
                </button>
              </div>
            ) : (
              <>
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
                <p className="mt-3 text-center text-xs text-ink-muted">
                  Demo-Verwaltung separat:{' '}
                  <Link to="/admin/login" className="font-medium text-primary-700 hover:underline">
                    Admin-Portal öffnen
                  </Link>
                </p>
              </>
            )}

            <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
              <Link
                to="/demo-videos"
                data-testid="login-video-help-link"
                className="inline-flex min-h-[44px] flex-1 items-center justify-center gap-1.5 rounded-md border border-primary-600/40 bg-primary-50/70 px-3 py-2 text-xs font-semibold text-primary-700 transition-colors hover:bg-primary-100"
              >
                <PlayCircle className="h-3.5 w-3.5 shrink-0 text-primary-600" aria-hidden="true" />
                <span>Video-Anleitungen</span>
              </Link>
              <a
                href={WIKI_HANDBOOK_URL}
                target="_blank"
                rel="noopener noreferrer"
                data-tour="demo-wiki"
                data-testid="login-wiki-link"
                className="inline-flex min-h-[44px] flex-1 items-center justify-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-2 text-xs font-semibold text-ink transition-colors hover:bg-surface-sunken"
              >
                <BookOpen className="h-3.5 w-3.5 shrink-0 text-primary-600" aria-hidden="true" />
                <span>{tr('demo.wikiHandbook', 'Handbuch & Wiki')}</span>
                <ExternalLink className="h-3 w-3 shrink-0 text-ink-muted" aria-hidden="true" />
              </a>
              <button
                type="button"
                data-testid="login-demo-tour-btn"
                onClick={() =>
                  window.dispatchEvent(
                    new CustomEvent(DEMO_TOUR_EVENT, { detail: { scope: 'login' } })
                  )
                }
                className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-md border border-ink-border bg-surface-sunken px-3 py-2 text-xs font-semibold text-ink transition-colors hover:border-primary-600 hover:bg-primary-50"
              >
                <Compass className="h-3.5 w-3.5 shrink-0 text-primary-600" aria-hidden="true" />
                <span>{tr('demo.tourButton', 'Demo-Tour')}</span>
              </button>
            </div>
            <DemoTourOverlay scope="login" active={demoMode} />
          </div>
        )}

        <p className="mt-5 border-t border-ink-border pt-4 text-center text-xs text-ink-muted">
          {isAdminPortal
            ? 'Mitarbeiter nutzen bitte das reguläre Mitarbeiter-Portal unter /login.'
            : 'Zugang: Ihre Anmeldedaten erhalten Sie von Ihrem Mandanten-Administrator.'}
        </p>
      </CardContent>
    </Card>
  );
};
