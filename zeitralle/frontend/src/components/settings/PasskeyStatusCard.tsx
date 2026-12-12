/**
 * PasskeyStatusCard — Verwaltung von Smartphone-Biometrie / Passkeys (Face ID,
 * Fingerabdruck, Windows Hello) als komfortable 2FA- oder Login-Alternative.
 */
import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { Fingerprint, Plus, Trash2 } from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle, InfoTooltip } from '../common';
import { deletePasskey, fetchPasskeys, getErrorMessage, registerPasskey } from '../../services';
import { isWebAuthnSupported } from '../../utils/webauthn';
import { formatDateTime } from '../../utils';
import type { PasskeyItem } from '../../types';

export const PasskeyStatusCard: React.FC = () => {
  const [items, setItems] = useState<PasskeyItem[]>([]);
  const [laedt, setLaedt] = useState(true);
  const [busy, setBusy] = useState(false);
  const [geraeteName, setGeraeteName] = useState('');
  const [fehler, setFehler] = useState<string | null>(null);
  const unterstuetzt = isWebAuthnSupported();

  const laden = useCallback(async () => {
    setLaedt(true);
    try {
      setItems(await fetchPasskeys());
      setFehler(null);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setLaedt(false);
    }
  }, []);

  useEffect(() => {
    void laden();
  }, [laden]);

  const registrieren = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setFehler(null);
    try {
      await registerPasskey(geraeteName || 'Smartphone / Biometrie');
      setGeraeteName('');
      toast.success('Smartphone-Biometrie (Passkey) hinterlegt');
      await laden();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const entfernen = async (item: PasskeyItem) => {
    if (busy) return;
    setBusy(true);
    try {
      await deletePasskey(item.id);
      toast.success(`Passkey „${item.geraete_name}“ entfernt`);
      await laden();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card variant="bordered">
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Fingerprint className="h-5 w-5 text-blue-600" aria-hidden="true" />
            <CardTitle>Smartphone-Biometrie / Passkey (optional)</CardTitle>
          </div>
          <InfoTooltip
            title="DSGVO-sicher ohne Biometrie-Upload"
            text="Gesichtserkennung (Face ID / Android) und Fingerabdruck verlassen niemals Ihr Smartphone. Auf dem Server liegt nur ein öffentlicher kryptografischer Schlüssel (WebAuthn)."
            align="right"
          />
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-sm text-gray-600">
          Nutzen Sie Ihr Smartphone (Gesichtserkennung / Fingerabdruck) oder Windows Hello als
          Alternative zu Authenticator-Codes oder zum schnellen Anmelden am persönlichen Gerät.
        </p>

        {!unterstuetzt && (
          <p className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
            Dieser Browser bzw. diese Verbindung unterstützt aktuell keine Passkeys (erfordert
            HTTPS und einen modernen Mobil-/Desktop-Browser).
          </p>
        )}

        {unterstuetzt && (
          <form onSubmit={registrieren} className="flex flex-col gap-2 sm:flex-row">
            <input
              type="text"
              value={geraeteName}
              onChange={(e) => setGeraeteName(e.target.value)}
              placeholder="Gerätename, z. B. Mein iPhone"
              maxLength={80}
              disabled={busy}
              className="flex-1 rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200"
            />
            <Button type="submit" variant="primary" isLoading={busy} className="shrink-0">
              <Plus className="mr-1.5 h-4 w-4" aria-hidden="true" />
              Gerät registrieren
            </Button>
          </form>
        )}

        {fehler && (
          <p role="alert" className="text-sm text-red-600">
            {fehler}
          </p>
        )}

        {laedt ? (
          <p className="text-sm text-gray-500">Lade hinterlegte Geräte…</p>
        ) : items.length === 0 ? (
          <p className="text-xs text-gray-500">Noch kein Smartphone / Passkey hinterlegt.</p>
        ) : (
          <ul className="divide-y divide-gray-200 rounded-md border border-gray-200">
            {items.map((item) => (
              <li
                key={item.id}
                className="flex items-center justify-between gap-3 px-3 py-2.5 text-sm"
              >
                <div className="min-w-0">
                  <p className="font-medium text-gray-900">{item.geraete_name}</p>
                  <p className="text-xs text-gray-500">
                    Registriert: {formatDateTime(item.created_at)}
                    {item.letzte_nutzung ? ` · Zuletzt: ${formatDateTime(item.letzte_nutzung)}` : ''}
                  </p>
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={busy}
                  aria-label={`Passkey ${item.geraete_name} entfernen`}
                  onClick={() => void entfernen(item)}
                >
                  <Trash2 className="h-4 w-4 text-red-600" aria-hidden="true" />
                </Button>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
};
