/**
 * MfaSetupFlow
 * 2FA-Aktivierung in 3 Schritten: Setup-Daten laden -> ersten Code
 * bestaetigen -> Recovery-Codes EINMALIG anzeigen.
 *
 * bearerToken ist der access-Token (freiwilliges Setup) oder der
 * kurzlebige mfa-Token (Forced-Setup an der Anmeldung).
 */

import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, Copy, Check, KeyRound, ShieldAlert } from 'lucide-react';
import { Button, Card, CardHeader, CardTitle, CardContent } from '../common';
import { getErrorMessage } from '../../services';
import { mfaSetup, mfaVerify } from '../../services/mfaService';
import type { MfaSetupResponse, MfaVerifyResponse } from '../../types';

interface MfaSetupFlowProps {
  bearerToken: string;
  /** Nach erfolgreicher Bestaetigung + Recovery-Codes-Anzeige. */
  onAbgeschlossen: (codes: string[]) => void;
  abbrechen?: () => void;
}

export const MfaSetupFlow: React.FC<MfaSetupFlowProps> = ({
  bearerToken,
  onAbgeschlossen,
  abbrechen,
}) => {
  const [setup, setSetup] = useState<MfaSetupResponse | null>(null);
  const [code, setCode] = useState('');
  const [bestaetigt, setBestaetigt] = useState<MfaVerifyResponse | null>(null);
  const [kopiert, setKopiert] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    mfaSetup(bearerToken)
      .then((res) => {
        if (active) setSetup(res);
      })
      .catch((err: unknown) => {
        if (active) setError(getErrorMessage(err));
      });
    return () => {
      active = false;
    };
  }, [bearerToken]);

  const bestätigen = useCallback(async () => {
    setError(null);
    setBusy(true);
    try {
      const res = await mfaVerify(bearerToken, code.trim());
      setBestaetigt(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  }, [bearerToken, code]);

  const kopieren = async () => {
    if (!setup) return;
    try {
      await navigator.clipboard.writeText(setup.secret);
      setKopiert(true);
      window.setTimeout(() => setKopiert(false), 2000);
    } catch {
      // Clipboard kann verweigert werden — Secret steht weiterhin im Klartext da
    }
  };

  // Schritt 2b: Recovery-Codes EINMALIG anzeigen
  if (bestaetigt) {
    return (
      <Card variant="elevated" className="w-full max-w-md">
        <CardHeader>
          <div className="flex items-center justify-center gap-2">
            <ShieldAlert className="h-6 w-6 text-warning-600" />
            <CardTitle>Recovery-Codes sichern</CardTitle>
          </div>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-ink-muted">
            2FA ist aktiviert. Diese einmaligen Codes ersetzen den Authenticator,
            wenn Sie Ihr Gerät verlieren. Sie werden nur jetzt angezeigt.
          </p>
          <ul className="my-4 grid grid-cols-2 gap-2 rounded-lg bg-surface-sunken p-3 font-mono text-sm text-ink">
            {bestaetigt.recovery_codes.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
          <Button variant="primary" fullWidth onClick={() => onAbgeschlossen(bestaetigt.recovery_codes)}>
            Verstanden, weiter
          </Button>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card variant="elevated" className="w-full max-w-md">
      <CardHeader>
        <div className="flex items-center justify-center gap-2">
          <KeyRound className="h-6 w-6 text-primary-600" />
          <CardTitle>Zwei-Faktor-Authentifizierung einrichten</CardTitle>
        </div>
      </CardHeader>
      <CardContent>
        <p className="text-sm text-ink-muted">
          Geben Sie diesen Schlüssel in Ihrer Authenticator-App ein
          (Google Authenticator, Microsoft Authenticator, Bitwarden o. Ä.):
        </p>
        {setup ? (
          <div className="my-4 space-y-3">
            <div className="flex items-center gap-2 rounded-lg bg-surface-sunken p-3">
              <code className="min-w-0 flex-1 break-all font-mono text-sm text-ink">{setup.secret}</code>
              <button type="button" onClick={() => void kopieren()} aria-label="Schlüssel kopieren"
                className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-ink-border text-ink-muted hover:bg-surface-sunken">
                {kopiert ? <Check className="h-4 w-4 text-success-600" /> : <Copy className="h-4 w-4" />}
              </button>
            </div>
            <p className="break-all text-xs text-ink-muted">{setup.otpauth_uri}</p>
          </div>
        ) : (
          <p className="my-4 text-sm text-ink-muted">{error ?? 'Lade Schlüssel …'}</p>
        )}

        {error && setup && (
          <div role="alert" className="mb-3 flex items-start gap-2 rounded-lg border border-danger-600/30 bg-danger-50/70 px-3 py-2 text-sm text-danger-600">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void bestätigen();
          }}
          className="space-y-4"
        >
          <input
            type="text"
            inputMode="numeric"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            className="w-full rounded-lg border border-ink-border px-4 py-2 text-center font-mono text-lg tracking-widest focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            placeholder="6-stelliger Code"
            autoFocus
          />

          <Button type="submit" variant="primary" fullWidth isLoading={busy} disabled={code.trim().length < 6}>
            Code bestätigen
          </Button>
          {abbrechen && (
            <Button type="button" variant="ghost" fullWidth onClick={abbrechen}>
              Abbrechen
            </Button>
          )}
        </form>
      </CardContent>
    </Card>
  );
};
