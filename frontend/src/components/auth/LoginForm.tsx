/**
 * LoginForm Component
 * Login-Formular (email + password). Das Mandant-Slug-Feld erscheint nur,
 * wenn das Backend mit 400 antwortet (E-Mail mandanten-übergreifend mehrdeutig).
 */

import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  LogIn,
  Building2,
  Shield,
  Fingerprint,
} from 'lucide-react';
import { useAuth } from '../../hooks';
import { useAuthStore, MfaChallengeRequired } from '../../store';
import { type MfaLoginChallenge } from '../../types';
import { resolvePostLoginRoute } from '../layout/demoUtils';
import { Button, Card, CardHeader, CardTitle, CardContent } from '../common';
import { getErrorStatus, getPortalWechsel } from '../../services';
import { MfaGate } from './MfaGate';
import { isWebAuthnSupported } from '../../utils/webauthn';

import { getEmployeePortalHref, getLoginPath, isAdminPortalHost } from '../../utils/adminPortal';
import { LoginFehler, PortalLink } from './LoginFehler';
import { formatLoginError } from './loginErrorUtils';

export interface LoginFormProps {
  portal?: 'employee' | 'admin';
}

export const LoginForm: React.FC<LoginFormProps> = ({ portal }) => {
  const navigate = useNavigate();
  const location = useLocation();
  const { login, adminLogin, loginWithPasskey, isLoading } = useAuth();
  const isAdminPortal = (portal ?? (isAdminPortalHost() ? 'admin' : 'employee')) === 'admin';
  const supportsPasskey = isWebAuthnSupported();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [tenantSlug, setTenantSlug] = useState('');
  const [needsTenantSlug, setNeedsTenantSlug] = useState(false);
  // wechsel: Weg ins andere Portal, wenn das Konto dort hingehoert (403).
  const [error, setError] = useState<{ meldung: string; wechsel: string | null } | null>(null);
  const [challenge, setChallenge] = useState<MfaLoginChallenge | null>(null);
  // Auf einem Admin-Host ist /login schon das Admin-Portal - dort gibt es kein internes Gegenstueck.
  const adminHost = isAdminPortalHost();
  const wechselZiel = adminHost ? null : getLoginPath(!isAdminPortal);
  const externalEmployeeHref =
    adminHost && isAdminPortal ? getEmployeePortalHref() : null;

  const zeigeFehler = (err: unknown) =>
    setError({ meldung: formatLoginError(err), wechsel: getPortalWechsel(err) ? wechselZiel : null });

  // Startroute nach Login je Rolle (v2 MS 1): Backoffice → Cockpit,
  // Stempel-Rollen → "Meine Zeit", ohne Stempel-Zugang → Zeitkarte.
  // getState(), weil der Hook-Closure-User
  // nach dem await veraltet wäre.
  const navigateStartroute = () => {
    navigate(resolvePostLoginRoute(location.state, useAuthStore.getState().user));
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

  const handlePasskeyLogin = async () => {
    setError(null);
    try {
      const slug = needsTenantSlug ? tenantSlug.trim() : undefined;
      await loginWithPasskey(isAdminPortal ? 'admin' : 'employee', email.trim() || undefined, slug);
      navigateStartroute();
    } catch (err) {
      zeigeFehler(err);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!email || !password) {
      setError({ meldung: 'Bitte E-Mail und Passwort eingeben', wechsel: null });
      return;
    }
    if (needsTenantSlug && !tenantSlug.trim()) {
      setError({ meldung: 'Bitte den Mandant (Kurzname) angeben', wechsel: null });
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
      zeigeFehler(err);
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
              <LogIn className="h-6 w-6 text-primary-ink" aria-hidden="true" />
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
          {error && <LoginFehler meldung={error.meldung} wechsel={error.wechsel} state={location.state} />}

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
              className="inline-flex min-h-[44px] items-center text-sm font-medium text-primary-ink hover:underline"
            >
              Passwort vergessen?
            </Link>
          </div>
        </form>

        <p className="mt-5 border-t border-ink-border pt-4 text-center text-xs text-ink-muted">
          {isAdminPortal
            ? adminHost
              ? 'Mitarbeiter nutzen bitte das reguläre Mitarbeiter-Portal.'
              : 'Mitarbeiter nutzen bitte das reguläre Mitarbeiter-Portal unter /login.'
            : 'Zugang: Ihre Anmeldedaten erhalten Sie von Ihrem Mandanten-Administrator.'}
        </p>
        {/* Steht der Weg schon im Fehlerhinweis, darf er nicht doppelt stehen. */}
        {wechselZiel && !error?.wechsel && (
          <PortalLink
            ziel={wechselZiel}
            state={location.state}
            className="flex min-h-[44px] items-center justify-center text-sm font-medium text-primary-ink hover:underline"
          />
        )}
        {externalEmployeeHref && !error?.wechsel && (
          <a
            href={externalEmployeeHref}
            className="flex min-h-[44px] items-center justify-center text-sm font-medium text-primary-ink hover:underline"
          >
            Zum Mitarbeiter-Portal
          </a>
        )}
      </CardContent>
    </Card>
  );
};
