/**
 * PasswortPage
 * Passwort ändern (POST /api/v1/auth/change-password).
 */

import React, { useState } from 'react';
import { KeyRound, AlertCircle } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Button, Card, CardHeader, CardTitle, CardContent, BereichsLeitfaden } from '../components/common';
import { MfaStatusCard, PasskeyStatusCard } from '../components/settings';
import { PushAlertSettingsCard } from '../components/notifications/PushAlertSettingsCard';
import { changePassword } from '../services/authService';
import { getErrorMessage } from '../services';
import { PASSWORT_REGEL_HINWEIS, passwortFehler } from '../utils/passwortRegel';
import toast from 'react-hot-toast';

export const PasswortPage: React.FC = () => {
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!oldPassword || !newPassword || !confirmPassword) {
      setError('Bitte alle Felder ausfüllen');
      return;
    }
    const regelFehler = passwortFehler(newPassword);
    if (regelFehler) {
      setError(regelFehler);
      return;
    }
    if (newPassword !== confirmPassword) {
      setError('Das neue Passwort und die Bestätigung stimmen nicht überein');
      return;
    }
    if (newPassword === oldPassword) {
      setError('Das neue Passwort muss sich vom alten unterscheiden');
      return;
    }

    setError(null);
    setIsSubmitting(true);
    try {
      await changePassword(oldPassword, newPassword);
      toast.success('Passwort geändert');
      setOldPassword('');
      setNewPassword('');
      setConfirmPassword('');
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  const inputClass =
    'w-full rounded-lg border border-ink-strong bg-surface px-4 py-2 text-ink focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200';

  return (
    <MainLayout>
      <div className="mx-auto max-w-xl space-y-8">
        <div>
          <h1 className="text-3xl font-bold text-ink">Passwort &amp; Sicherheit</h1>
          <p className="mt-1 text-ink-muted">
            Passwort ändern und optional Zwei-Faktor-Schutz oder mehrere Geräte per Passkey /
            Biometrie verwalten.
          </p>
        </div>

        <BereichsLeitfaden
          kurzbeschreibung="Ihr Arbeitgeber entscheidet in den Einstellungen, ob für Ihre Rolle 2FA Pflicht ist. Freiwillig können Sie hier jederzeit einen zusätzlichen Schutz einrichten."
          schritte={[
            'Unter „Passwort“ legen Sie bei Bedarf ein neues persönliches Kennwort fest.',
            'Unter „Zwei-Faktor-Authentifizierung“ richten Sie optional Authenticator-App-Codes ein.',
            'Unter „Smartphone-Biometrie / Passkey“ hinterlegen Sie bei Bedarf mehrere Geräte pro Mitarbeiter (z. B. Firmen-Handy, privates Smartphone, Tablet, Laptop / Windows Hello) und entfernen sie einzeln.',
          ]}
        />

        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <KeyRound className="h-5 w-5 text-primary-ink" />
              <CardTitle>Neues Passwort festlegen</CardTitle>
            </div>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label htmlFor="old_password" className="mb-1 block text-sm font-medium text-ink">
                  Aktuelles Passwort
                </label>
                <input
                  id="old_password"
                  type="password"
                  value={oldPassword}
                  onChange={(e) => setOldPassword(e.target.value)}
                  className={inputClass}
                  placeholder="••••••••"
                  disabled={isSubmitting}
                  autoComplete="current-password"
                />
              </div>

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
                />
                <p className="mt-1 text-xs text-ink-muted">{PASSWORT_REGEL_HINWEIS}</p>
              </div>

              <div>
                <label htmlFor="confirm_password" className="mb-1 block text-sm font-medium text-ink">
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
                  className="flex items-start gap-2 rounded-lg border border-danger-600/30 bg-danger-50 px-4 py-3 text-sm text-danger-600"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              <Button type="submit" variant="primary" isLoading={isSubmitting}>
                Passwort ändern
              </Button>
            </form>
          </CardContent>
        </Card>

        <PushAlertSettingsCard />

        <MfaStatusCard />

        <PasskeyStatusCard />
      </div>
    </MainLayout>
  );
};
