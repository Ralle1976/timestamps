/**
 * PasswortResetPage
 * Passwort-Reset über den E-Mail-Link (POST /api/v1/auth/password-reset-confirm).
 * Öffentliche Seite; der Token kommt aus dem Query-Parameter ?token=<JWT>.
 */

import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { KeyRound, AlertCircle, MailQuestion } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardHeader, CardTitle, CardContent } from '../components/common';
import { confirmPasswordReset } from '../services/authService';
import { getErrorMessage, getErrorStatus } from '../services';

const MIN_PASSWORD_LENGTH = 8;

export const PasswortResetPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const token = (searchParams.get('token') ?? '').trim();

  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // true, wenn der Token fehlt/leer ist ODER das Backend mit 400 geantwortet hat
  const [tokenInvalid, setTokenInvalid] = useState(!token);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!newPassword || !confirmPassword) {
      setError('Bitte alle Felder ausfüllen');
      return;
    }
    if (newPassword.length < MIN_PASSWORD_LENGTH) {
      setError(`Das neue Passwort muss mindestens ${MIN_PASSWORD_LENGTH} Zeichen lang sein`);
      return;
    }
    if (newPassword !== confirmPassword) {
      setError('Das neue Passwort und die Bestätigung stimmen nicht überein');
      return;
    }

    setError(null);
    setIsSubmitting(true);
    try {
      await confirmPasswordReset(token, newPassword);
      toast.success('Passwort gesetzt — bitte melden Sie sich an');
      navigate('/login');
    } catch (err) {
      if (getErrorStatus(err) === 400) {
        setTokenInvalid(true);
        setError('Der Link ist ungültig oder abgelaufen. Bitte fordern Sie einen neuen an.');
      } else {
        // 422 (Validierung) und sonstige Fehler unverändert durchreichen
        setError(getErrorMessage(err));
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const inputClass =
    'min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-4 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-primary-600';

  return (
    <div className="flex min-h-[100dvh] items-center justify-center bg-surface-canvas px-4 py-8">
      <Card variant="elevated" className="zr-schichtkante-akzent w-full max-w-md">
        <CardHeader>
          <div className="flex items-center justify-center gap-2">
            <KeyRound className="h-6 w-6 text-primary-ink" aria-hidden="true" />
            <CardTitle>Neues Passwort festlegen</CardTitle>
          </div>
        </CardHeader>
        <CardContent>
          {tokenInvalid ? (
            <div className="space-y-6 text-center">
              <AlertCircle className="mx-auto h-12 w-12 text-danger-600" aria-hidden="true" />
              <div className="space-y-2">
                <p className="font-medium text-ink">Ungültiger oder abgelaufener Link</p>
                <p className="text-sm text-ink-muted">
                  {error ?? 'Der Link ist ungültig, wurde bereits verwendet oder ist abgelaufen.'}
                </p>
              </div>
              <Link
                to="/passwort-vergessen"
                className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-md bg-primary-600 px-6 py-3 text-base font-semibold text-primary-contrast transition-colors hover:bg-primary-700"
              >
                <MailQuestion className="h-5 w-5" aria-hidden="true" />
                Neuen Link anfordern
              </Link>
              <div>
                <Link
                  to="/login"
                  className="inline-flex min-h-[44px] items-center text-sm font-medium text-primary-ink hover:underline"
                >
                  Zurück zum Login
                </Link>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label htmlFor="new_password" className="mb-1 block text-sm font-medium text-ink">
                  Neues Passwort
                </label>
                <input
                  id="new_password"
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className={inputClass}
                  placeholder="••••••••"
                  disabled={isSubmitting}
                  autoComplete="new-password"
                  autoFocus
                />
                <p className="mt-1 text-xs text-ink-muted">
                  Mindestens {MIN_PASSWORD_LENGTH} Zeichen.
                </p>
              </div>

              <div>
                <label
                  htmlFor="confirm_password"
                  className="mb-1 block text-sm font-medium text-ink"
                >
                  Neues Passwort bestätigen
                </label>
                <input
                  id="confirm_password"
                  type="password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className={inputClass}
                  placeholder="••••••••"
                  disabled={isSubmitting}
                  autoComplete="new-password"
                />
              </div>

              {error && (
                <div
                  role="alert"
                  className="zr-schichtkante-blockiert flex items-start gap-2 rounded-lg border border-danger-600/30 bg-danger-50 px-4 py-3 text-sm text-danger-600"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{error}</span>
                </div>
              )}

              <Button type="submit" variant="primary" size="lg" fullWidth isLoading={isSubmitting}>
                Passwort speichern
              </Button>

              <div className="text-center">
                <Link
                  to="/login"
                  className="inline-flex min-h-[44px] items-center text-sm font-medium text-primary-ink hover:underline"
                >
                  Zurück zum Login
                </Link>
              </div>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
};
