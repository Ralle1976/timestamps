/**
 * MfaStatusCard (MS 7): 2FA-Status des angemeldeten Nutzers anzeigen und
 * freiwilliges Setup starten (MfaSetupFlow mit Access-Token). Das Pflicht-
 * Setup laeuft an der Anmeldung (MfaGate), nicht hier.
 */

import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { ShieldCheck, ShieldAlert } from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle } from '../common';
import { getErrorMessage, mfaStatus } from '../../services';
import { getAccessToken } from '../../services/tokenStorage';
import { MfaSetupFlow } from '../auth';
import type { MfaStatusResponse } from '../../types';

export const MfaStatusCard: React.FC = () => {
  const [status, setStatus] = useState<MfaStatusResponse | null>(null);
  const [laedt, setLaedt] = useState(true);
  const [fehler, setFehler] = useState<string | null>(null);
  const [setupAktiv, setSetupAktiv] = useState(false);

  const laden = useCallback(async () => {
    setLaedt(true);
    try {
      setStatus(await mfaStatus());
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

  if (laedt) return <p className="text-sm text-gray-500">Lade 2FA-Status…</p>;
  if (fehler) return <p role="alert" className="text-sm text-red-600">{fehler}</p>;
  if (!status) return null;

  return (
    <Card variant="bordered">
      <CardHeader>
        <div className="flex items-center gap-2">
          {status.enabled ? (
            <ShieldCheck className="h-5 w-5 text-green-600" />
          ) : (
            <ShieldAlert className="h-5 w-5 text-amber-600" />
          )}
          <CardTitle>Zwei-Faktor-Authentifizierung (2FA)</CardTitle>
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        {status.enabled ? (
          <p className="text-sm text-gray-700">
            2FA ist für Ihr Konto <strong>aktiv</strong>. Bei der Anmeldung wird zusätzlich
            ein 6-stelliger Code aus Ihrer Authenticator-App abgefragt; einmalige
            Recovery-Codes dienen als Ersatzweg.
          </p>
        ) : (
          <>
            <p className="text-sm text-gray-700">
              2FA ist für Ihr Konto <strong>nicht aktiv</strong>.
              {status.pflicht &&
                ' Für Ihre Rolle ist 2FA Pflicht - bei der nächsten Anmeldung führt Sie das System durch das Setup.'}
            </p>
            {setupAktiv ? (
              <MfaSetupFlow
                bearerToken={getAccessToken() ?? ''}
                onAbgeschlossen={() => {
                  setSetupAktiv(false);
                  void laden();
                  toast.success('2FA aktiviert');
                }}
                abbrechen={() => setSetupAktiv(false)}
              />
            ) : (
              <Button onClick={() => setSetupAktiv(true)}>Jetzt einrichten</Button>
            )}
          </>
        )}
        <p className="text-xs text-gray-500">
          2FA-Pflicht-Rollen im Mandant:{' '}
          {status.pflicht_rollen.length > 0 ? status.pflicht_rollen.join(', ') : 'keine'}
        </p>
      </CardContent>
    </Card>
  );
};
