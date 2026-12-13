/**
 * PasswortForgotPage
 * Passwort vergessen (POST /api/v1/auth/password-reset-request).
 * Öffentliche Seite; zeigt nach dem Absenden IMMER die generische
 * Bestätigung (das Backend antwortet pauschal 202, kein Existenz-Hinweis).
 */

import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { MailQuestion, Building2, AlertCircle, CheckCircle2, ArrowLeft } from 'lucide-react';
import { Button, Card, CardHeader, CardTitle, CardContent } from '../components/common';
import { requestPasswordReset } from '../services/authService';
import { getErrorMessage } from '../services';

const GENERIC_SUCCESS_MESSAGE =
  'Sofern die E-Mail-Adresse registriert ist, haben wir Ihnen einen Link zum Zurücksetzen des Passworts zugesandt.';

export const PasswortForgotPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [tenantSlug, setTenantSlug] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isSent, setIsSent] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!email.trim()) {
      setError('Bitte E-Mail-Adresse eingeben');
      return;
    }

    setError(null);
    setIsSubmitting(true);
    try {
      await requestPasswordReset(email.trim(), tenantSlug.trim() || undefined);
    } catch (err) {
      // 429 etc. anzeigen, Formular bleibt nutzbar — Existenz der E-Mail
      // verrät der Backend-Contract bewusst nicht.
      setError(getErrorMessage(err));
      return;
    } finally {
      setIsSubmitting(false);
    }
    setIsSent(true);
  };

  const inputClass =
    'min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-4 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-primary-600';

  return (
    <div className="flex min-h-[100dvh] items-center justify-center bg-surface-canvas px-4 py-8">
      <Card variant="elevated" className="zr-schichtkante-akzent w-full max-w-md">
        <CardHeader>
          <div className="flex items-center justify-center gap-2">
            <MailQuestion className="h-6 w-6 text-primary-600" aria-hidden="true" />
            <CardTitle>Passwort vergessen?</CardTitle>
          </div>
        </CardHeader>
        <CardContent>
          {isSent ? (
            <div className="space-y-6 text-center">
              <CheckCircle2 className="mx-auto h-12 w-12 text-success-600" aria-hidden="true" />
              <p className="text-sm text-ink-muted">{GENERIC_SUCCESS_MESSAGE}</p>
              <p className="text-xs text-ink-muted">
                Bitte prüfen Sie auch den Spam-Ordner. Der Link ist nur begrenzte Zeit gültig.
              </p>
              <Link
                to="/login"
                className="inline-flex min-h-[44px] items-center gap-2 text-sm font-medium text-primary-700 hover:underline"
              >
                <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                Zurück zum Login
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <p className="text-sm text-ink-muted">
                Geben Sie Ihre E-Mail-Adresse ein — wir senden Ihnen einen Link zum Zurücksetzen
                Ihres Passworts.
              </p>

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
                  className={inputClass}
                  placeholder="max.mustermann@example.com"
                  disabled={isSubmitting}
                  autoComplete="email"
                  autoFocus
                />
              </div>

              {/* Mandant — optional, nur bei mandanten-übergreifend mehrdeutiger E-Mail nötig */}
              <div>
                <label
                  htmlFor="tenant_slug"
                  className="mb-1 block text-sm font-medium text-ink"
                >
                  <Building2 className="me-1 inline h-4 w-4 text-ink-muted" aria-hidden="true" />
                  Mandant (Kurzname){' '}
                  <span className="font-normal text-ink-muted">— optional</span>
                </label>
                <input
                  id="tenant_slug"
                  type="text"
                  value={tenantSlug}
                  onChange={(e) => setTenantSlug(e.target.value)}
                  className={inputClass}
                  placeholder="z.B. baufirma-mueller"
                  disabled={isSubmitting}
                  autoComplete="organization"
                />
                <p className="mt-1 text-xs text-ink-muted">
                  Nur angeben, wenn Ihre E-Mail in mehreren Mandanten existiert.
                </p>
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
                Link anfordern
              </Button>

              <div className="text-center">
                <Link
                  to="/login"
                  className="inline-flex min-h-[44px] items-center gap-2 text-sm font-medium text-primary-700 hover:underline"
                >
                  <ArrowLeft className="h-4 w-4" aria-hidden="true" />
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
