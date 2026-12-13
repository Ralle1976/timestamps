/**
 * MailSettingsCard
 * Mail server of the tenant (PUT/DELETE /settings/mail,
 * POST /settings/mail/test). The password lives in local component state
 * only and is cleared after every successful save.
 */

import React, { useState } from 'react';
import { Mail, AlertCircle, CheckCircle2 } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardHeader, CardTitle, CardContent, ConfirmDialog } from '../common';
import { saveMailSettings, deleteMailSettings, testMailSettings, getErrorMessage, getErrorStatus } from '../../services';
import type { MailSettings, MailSettingsRequest, SmtpSecurity } from '../../types';
import { cn, formatDateTime } from '../../utils';
import { Eingabe, INPUT_CLASS, LABEL_CLASS } from './Eingabe';

/** State after DELETE: server defaults, no values of the tenant. */
const SERVER_DEFAULT_SETTINGS: MailSettings = {
  quelle: 'server',
  smtp_host: null,
  smtp_port: null,
  smtp_user: null,
  smtp_from: null,
  smtp_security: null,
  passwort_gesetzt: false,
  updated_at: null,
  unverschluesselt_erlaubt: false,
};

// the same rule as the server - without it the user would see its English text
const SERVER_NAME = /^[A-Za-z0-9._-]+$/;
const ADRESSE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

interface MailSettingsCardProps {
  initialSettings: MailSettings;
}

export const MailSettingsCard: React.FC<MailSettingsCardProps> = ({ initialSettings }) => {
  const [settings, setSettings] = useState<MailSettings>(initialSettings);
  const [host, setHost] = useState(initialSettings.smtp_host ?? '');
  const [port, setPort] = useState(initialSettings.smtp_port != null ? String(initialSettings.smtp_port) : '587');
  const [user, setUser] = useState(initialSettings.smtp_user ?? '');
  const [password, setPassword] = useState('');
  const [from, setFrom] = useState(initialSettings.smtp_from ?? '');
  const [security, setSecurity] = useState<SmtpSecurity>(initialSettings.smtp_security ?? 'starttls');
  const [busy, setBusy] = useState<'save' | 'test' | 'delete' | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [testMessage, setTestMessage] = useState<string | null>(null);
  const [showResetDialog, setShowResetDialog] = useState(false);

  const isBusy = busy !== null;
  const formLeer = !host.trim() && !user.trim() && !from.trim() && !password;
  const unverschluesseltErlaubt = settings.unverschluesselt_erlaubt;

  const validateForm = (): string | null => {
    if (!host.trim() || !from.trim()) {
      return 'Bitte Server und Absenderadresse ausfüllen';
    }
    if (!SERVER_NAME.test(host.trim())) {
      return 'Der Server darf nur Buchstaben, Ziffern, Punkte, Binde- und Unterstrichen enthalten';
    }
    const portNum = Number(port);
    if (!port.trim() || !Number.isInteger(portNum) || portNum < 1 || portNum > 65535) {
      return 'Bitte einen gültigen Port angeben (1–65535)';
    }
    if (!ADRESSE.test(from.trim())) {
      return 'Bitte eine gültige Absenderadresse angeben';
    }
    // the server refuses a user name without a password
    if (user.trim() && !password && !settings.passwort_gesetzt) {
      return 'Zum Benutzernamen gehört ein Passwort. Bitte geben Sie es ein';
    }
    return null;
  };

  /** Current form values; the password only when filled (empty = keep the stored one). */
  const buildPayload = (): MailSettingsRequest => ({
    smtp_host: host.trim(),
    smtp_port: Number(port),
    smtp_user: user.trim(),
    smtp_from: from.trim(),
    smtp_security: security,
    ...(password ? { smtp_password: password } : {}),
  });

  const applySettings = (next: MailSettings) => {
    setSettings(next);
    setHost(next.smtp_host ?? '');
    setPort(next.smtp_port != null ? String(next.smtp_port) : '587');
    setUser(next.smtp_user ?? '');
    setFrom(next.smtp_from ?? '');
    setSecurity(
      next.smtp_security && (next.smtp_security !== 'none' || next.unverschluesselt_erlaubt)
        ? next.smtp_security
        : 'starttls',
    );
    setPassword('');
  };

  const pruefen = (): boolean => {
    const validationError = validateForm();
    setError(validationError);
    setTestMessage(null);
    return validationError === null;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pruefen()) return;
    setBusy('save');
    try {
      applySettings(await saveMailSettings(buildPayload()));
      toast.success('E-Mail-Einstellungen gespeichert');
    } catch (err) {
      // 503: the server cannot encrypt - only the operator can fix that.
      const message = getErrorMessage(err);
      setError(getErrorStatus(err) === 503 ? `Bitte wenden Sie sich an den Betreiber: ${message}` : message);
    } finally {
      setBusy(null);
    }
  };

  const handleTest = async () => {
    // an empty form tests the mail server that is active right now
    if (!formLeer && !pruefen()) return;
    setError(null);
    setTestMessage(null);
    setBusy('test');
    try {
      const result = await testMailSettings(formLeer ? undefined : buildPayload());
      setTestMessage(result.message);
      // the password field stays filled: "test, then save" must not lose it
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const handleReset = async () => {
    setError(null);
    setTestMessage(null);
    setBusy('delete');
    try {
      await deleteMailSettings();
      applySettings(SERVER_DEFAULT_SETTINGS);
      toast.success('Server-Voreinstellungen aktiv');
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(null);
      setShowResetDialog(false);
    }
  };

  const statusText =
    settings.quelle !== 'mandant'
      ? 'Server-Voreinstellungen aktiv'
      : `Gespeicherte Einstellungen aktiv${settings.updated_at ? ` (seit ${formatDateTime(settings.updated_at)})` : ''}${
          settings.passwort_gesetzt ? '' : ' – ohne lesbares Passwort, bitte neu eingeben'
        }`;

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <Mail className="h-5 w-5 text-primary-600" />
          <CardTitle>E-Mail-Versand (SMTP)</CardTitle>
        </div>
      </CardHeader>
      <CardContent>
        <p className="mb-4 flex items-start gap-2 rounded-lg bg-surface-sunken px-3 py-2 text-sm text-ink">
          <span
            className={cn('mt-1.5 h-2 w-2 shrink-0 rounded-full', settings.quelle === 'mandant' ? 'bg-green-500' : 'bg-ink-muted')}
            aria-hidden="true"
          />
          <span>{statusText}</span>
        </p>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <Eingabe
              id="smtp_host"
              label="Server"
              value={host}
              onChange={(e) => setHost(e.target.value)}
              placeholder="smtp.gmail.com"
              autoComplete="off"
              disabled={isBusy}
              blockClass="sm:col-span-2"
            />
            <Eingabe
              id="smtp_port"
              label="Port"
              type="number"
              min={1}
              max={65535}
              value={port}
              onChange={(e) => setPort(e.target.value)}
              placeholder="587"
              disabled={isBusy}
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <Eingabe
              id="smtp_user"
              label="Benutzername"
              value={user}
              onChange={(e) => setUser(e.target.value)}
              placeholder="benutzer@example.com"
              autoComplete="off"
              disabled={isBusy}
              hinweis="Leer lassen, wenn der Mailserver keine Anmeldung verlangt."
            />
            <div>
              <Eingabe
                id="smtp_password"
                label="Passwort"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                autoComplete="off"
                disabled={isBusy}
              />
              {settings.passwort_gesetzt && (
                <p className="mt-1 text-xs text-ink-muted">
                  Ein Passwort ist gespeichert. Es bleibt bei unverändertem Server, Benutzer und
                  Verschlüsselung erhalten – nach einer Änderung bitte neu eingeben.
                </p>
              )}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <Eingabe
              id="smtp_from"
              label="Absenderadresse"
              type="email"
              value={from}
              onChange={(e) => setFrom(e.target.value)}
              placeholder="zeiterfassung@example.com"
              autoComplete="off"
              disabled={isBusy}
            />
            <div>
              <label htmlFor="smtp_security" className={LABEL_CLASS}>
                Verschlüsselung
              </label>
              <select
                id="smtp_security"
                value={security}
                onChange={(e) => setSecurity(e.target.value as SmtpSecurity)}
                className={INPUT_CLASS}
                disabled={isBusy}
              >
                <option value="starttls">STARTTLS (Port 587)</option>
                <option value="ssl">SSL/TLS (Port 465)</option>
                {unverschluesseltErlaubt && <option value="none">Unverschlüsselt (nur interne Mailserver)</option>}
              </select>
            </div>
          </div>

          {error && (
            <div role="alert" className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {testMessage && (
            <div role="status" className="flex items-start gap-2 rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-700">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{testMessage}</span>
            </div>
          )}

          <div className="flex flex-wrap gap-2">
            <Button type="submit" variant="primary" isLoading={busy === 'save'} disabled={isBusy}>
              Speichern
            </Button>
            <Button type="button" variant="secondary" isLoading={busy === 'test'} disabled={isBusy} onClick={() => void handleTest()}>
              Test-E-Mail senden
            </Button>
            {settings.quelle === 'mandant' && (
              <Button type="button" variant="ghost" disabled={isBusy} onClick={() => setShowResetDialog(true)}>
                Server-Voreinstellungen verwenden
              </Button>
            )}
          </div>
        </form>

        <div className="mt-4 space-y-1 rounded-lg bg-primary-50 p-3 text-xs text-primary-700">
          <p>
            STARTTLS baut die Verbindung zunächst unverschlüsselt auf und aktiviert dann TLS (üblich auf Port 587).
            SSL/TLS verschlüsselt die Verbindung von Beginn an (üblich auf Port 465).
          </p>
          <p>
            Bei Gmail ein App-Passwort verwenden (Google-Konto → Sicherheit → 2-Stufen-Verifizierung →
            App-Passwörter). Das Passwort wird verschlüsselt gespeichert und nirgends angezeigt.
          </p>
        </div>

        <ConfirmDialog
          isOpen={showResetDialog}
          title="Server-Voreinstellungen verwenden"
          message="Die gespeicherten SMTP-Einstellungen werden gelöscht. Der E-Mail-Versand nutzt danach wieder die Voreinstellungen des Servers."
          confirmLabel="Löschen"
          isLoading={busy === 'delete'}
          onConfirm={() => void handleReset()}
          onCancel={() => setShowResetDialog(false)}
        />
      </CardContent>
    </Card>
  );
};
