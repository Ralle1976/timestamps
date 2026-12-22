/**
 * MfaGate
 * Zweiter Login-Schritt, wenn das Backend eine 2FA-Challenge liefert:
 * - "passkey" / verfuegbare_methoden enthaelt 'passkey': Smartphone-Biometrie (Face ID / Fingerabdruck)
 * - "totp": 6-stelliger Code aus der Authenticator-App (oder Recovery-Code)
 * - "setup_required": Pflicht-Setup mit Wahl zwischen Smartphone-Biometrie (Passkey) und TOTP.
 */

import React, { useState } from 'react';
import { AlertCircle, Fingerprint, ShieldCheck, Smartphone } from 'lucide-react';
import { Button, Card, CardHeader, CardTitle, CardContent } from '../common';
import { getErrorMessage } from '../../services';
import { mfaVerifyLogin, mfaRecoveryLogin } from '../../services/mfaService';
import { registerPasskey, verifyPasskeyMfaLogin } from '../../services/passkeyService';
import { isWebAuthnSupported } from '../../utils/webauthn';
import { MfaSetupFlow } from './MfaSetupFlow';
import type { LoginResponse, MfaLoginChallenge } from '../../types';

interface MfaGateProps {
  challenge: MfaLoginChallenge;
  onErfolg: (pair: LoginResponse) => void;
  onAbbrechen: () => void;
}

export const MfaGate: React.FC<MfaGateProps> = ({ challenge, onErfolg, onAbbrechen }) => {
  const methoden = challenge.verfuegbare_methoden ?? (challenge.mfa_required === 'totp' ? ['totp'] : []);
  const hatPasskey = methoden.includes('passkey') || challenge.mfa_required === 'passkey';
  const hatTotp = methoden.includes('totp') || challenge.mfa_required === 'totp';
  const kannPasskeyImBrowser = isWebAuthnSupported();

  const [code, setCode] = useState('');
  const [modus, setModus] = useState<'passkey' | 'totp' | 'recovery'>(
    hatPasskey && kannPasskeyImBrowser ? 'passkey' : 'totp'
  );
  const [setupModus, setSetupModus] = useState<'wahl' | 'totp'>('wahl');
  const [geraeteName, setGeraeteName] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (challenge.mfa_required === 'setup_required') {
    if (setupModus === 'totp' || !kannPasskeyImBrowser) {
      return (
        <MfaSetupFlow
          bearerToken={challenge.mfa_token}
          onAbgeschlossen={() => onAbbrechen()}
          abbrechen={onAbbrechen}
        />
      );
    }

    const passkeyEinrichten = async () => {
      setError(null);
      setBusy(true);
      try {
        await registerPasskey(geraeteName || 'Smartphone / Biometrie', challenge.mfa_token);
        onAbbrechen();
      } catch (err) {
        setError(getErrorMessage(err));
      } finally {
        setBusy(false);
      }
    };

    return (
      <Card variant="elevated" className="w-full max-w-md">
        <CardHeader>
          <div className="flex items-center justify-center gap-2">
            <Fingerprint className="h-6 w-6 text-primary-ink" />
            <CardTitle>Zweiten Faktor einrichten</CardTitle>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-ink-muted">
            Für Ihr Konto ist 2FA aktiviert. Wählen Sie zwischen Smartphone-Biometrie
            (Gesichtserkennung / Fingerabdruck) oder einer Authenticator-App:
          </p>
          <div>
            <label htmlFor="mfa-passkey-name" className="mb-1 block text-xs font-medium text-ink">
              Gerätename (optional)
            </label>
            <input
              id="mfa-passkey-name"
              type="text"
              value={geraeteName}
              onChange={(e) => setGeraeteName(e.target.value)}
              placeholder="z. B. Mein Smartphone"
              className="w-full rounded-lg border border-ink-strong bg-surface px-3 py-2 text-sm text-ink focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            />
          </div>
          {error && (
            <div role="alert" className="flex items-start gap-2 rounded-lg border border-danger-600/30 bg-danger-50 px-4 py-3 text-sm text-danger-600">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}
          <Button type="button" variant="primary" fullWidth isLoading={busy} onClick={() => void passkeyEinrichten()}>
            <Fingerprint className="me-1.5 h-4 w-4" aria-hidden="true" />
            Smartphone-Biometrie (Passkey) einrichten
          </Button>
          <Button type="button" variant="secondary" fullWidth disabled={busy} onClick={() => setSetupModus('totp')}>
            Stattdessen Authenticator-App (Code) einrichten
          </Button>
          <button
            type="button"
            onClick={onAbbrechen}
            className="w-full text-center text-sm text-ink-muted hover:text-ink hover:underline"
          >
            Abbrechen und zurück zum Login
          </button>
        </CardContent>
      </Card>
    );
  }

  const sendTotpOrRecovery = async () => {
    setError(null);
    setBusy(true);
    try {
      const pair =
        modus === 'recovery'
          ? await mfaRecoveryLogin(challenge.mfa_token, code.trim())
          : await mfaVerifyLogin(challenge.mfa_token, code.trim());
      onErfolg(pair);
    } catch (err) {
      setError(getErrorMessage(err));
      setBusy(false);
    }
  };

  const sendPasskey = async () => {
    setError(null);
    setBusy(true);
    try {
      const pair = await verifyPasskeyMfaLogin(challenge.mfa_token);
      onErfolg(pair);
    } catch (err) {
      setError(getErrorMessage(err));
      setBusy(false);
    }
  };

  return (
    <Card variant="elevated" className="w-full max-w-md">
      <CardHeader>
        <div className="flex items-center justify-center gap-2">
          {modus === 'passkey' ? (
            <Fingerprint className="h-6 w-6 text-primary-ink" />
          ) : modus === 'recovery' ? (
            <ShieldCheck className="h-6 w-6 text-warning-600" />
          ) : (
            <Smartphone className="h-6 w-6 text-primary-ink" />
          )}
          <CardTitle>
            {modus === 'passkey'
              ? 'Smartphone-Bestätigung'
              : modus === 'recovery'
                ? 'Recovery-Code eingeben'
                : 'Zwei-Faktor-Prüfung'}
          </CardTitle>
        </div>
      </CardHeader>

      <CardContent>
        {modus === 'passkey' ? (
          <div className="space-y-4">
            <p className="text-sm text-ink-muted">
              Bestätigen Sie Ihre Anmeldung per Gesichtserkennung, Fingerabdruck oder
              Geräte-Passkey auf Ihrem hinterlegten Gerät.
            </p>
            {error && (
              <div role="alert" className="flex items-start gap-2 rounded-lg border border-danger-600/30 bg-danger-50 px-4 py-3 text-sm text-danger-600">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}
            <Button type="button" variant="primary" fullWidth isLoading={busy} onClick={() => void sendPasskey()}>
              <Fingerprint className="me-1.5 h-4 w-4" aria-hidden="true" />
              Mit Smartphone-Biometrie bestätigen
            </Button>
            {hatTotp && (
              <button
                type="button"
                onClick={() => {
                  setModus('totp');
                  setError(null);
                }}
                className="w-full text-center text-sm text-primary-ink hover:text-primary-ink hover:underline"
              >
                Stattdessen Authenticator-Code eingeben
              </button>
            )}
            {hatTotp && (
              <button
                type="button"
                onClick={() => {
                  setModus('recovery');
                  setError(null);
                }}
                className="w-full text-center text-sm text-ink-muted hover:text-ink hover:underline"
              >
                Recovery-Code verwenden
              </button>
            )}
            <button
              type="button"
              onClick={onAbbrechen}
              className="w-full text-center text-sm text-ink-muted hover:text-ink hover:underline"
            >
              Abbrechen und zurück zum Login
            </button>
          </div>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void sendTotpOrRecovery();
            }}
            className="space-y-4"
          >
            <p className="text-sm text-ink-muted">
              {modus === 'recovery'
                ? 'Geben Sie einen einmaligen Recovery-Code ein (z. B. ABCD-1234).'
                : 'Geben Sie den 6-stelligen Code aus Ihrer Authenticator-App ein.'}
            </p>
            <input
              type="text"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              className="w-full rounded-lg border border-ink-strong bg-surface px-4 py-2 text-center font-mono text-lg tracking-widest text-ink focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
              placeholder={modus === 'recovery' ? 'XXXX-XXXX' : '123456'}
              autoFocus
            />

            {error && (
              <div role="alert" className="flex items-start gap-2 rounded-lg border border-danger-600/30 bg-danger-50 px-4 py-3 text-sm text-danger-600">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <Button type="submit" variant="primary" fullWidth isLoading={busy} disabled={code.trim().length < 6}>
              Prüfen und anmelden
            </Button>
            {hatPasskey && kannPasskeyImBrowser && (
              <button
                type="button"
                onClick={() => {
                  setModus('passkey');
                  setError(null);
                }}
                className="w-full text-center text-sm text-primary-ink hover:text-primary-ink hover:underline"
              >
                Stattdessen Smartphone-Biometrie / Passkey nutzen
              </button>
            )}
            <button
              type="button"
              onClick={() => {
                setModus((prev) => (prev === 'recovery' ? 'totp' : 'recovery'));
                setCode('');
                setError(null);
              }}
              className="w-full text-center text-sm text-primary-ink hover:text-primary-ink hover:underline"
            >
              {modus === 'recovery' ? 'Stattdessen Authenticator-Code verwenden' : 'Authenticator verloren? Recovery-Code verwenden'}
            </button>
            <button
              type="button"
              onClick={onAbbrechen}
              className="w-full text-center text-sm text-ink-muted hover:text-ink hover:underline"
            >
              Abbrechen und zurück zum Login
            </button>
          </form>
        )}
      </CardContent>
    </Card>
  );
};
