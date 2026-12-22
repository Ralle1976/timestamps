/**
 * MfaPolicyCard (MS 7, Admin): Mandanten-weite 2FA-Pflicht konfigurieren -
 * fuer alle Rollen oder als gezielte Auswahl. PUT /settings/mfa-policy
 * lehnt unbekannte Rollen mit 422 ab (Fehler via Toast).
 */

import React, { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { Lock } from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle } from '../common';
import { fetchMfaPolicy, saveMfaPolicy, getErrorMessage } from '../../services';
import type { MfaPolicy } from '../../types';

// Rollen-Werte identisch mit Backend-Enum (app/models/rollen.py)
const ROLLEN: { wert: string; label: string }[] = [
  { wert: 'admin', label: 'Admin' },
  { wert: 'sachbearbeiter_lohn', label: 'Sachbearbeiter Lohn' },
  { wert: 'disponent', label: 'Disponent' },
  { wert: 'projektleiter', label: 'Projektleiter' },
  { wert: 'kolonnenführer', label: 'Kolonnenführer' },
  { wert: 'mitarbeiter', label: 'Mitarbeiter' },
  { wert: 'pruefer_readonly', label: 'Prüfer (read-only)' },
];

export const MfaPolicyCard: React.FC = () => {
  const [policy, setPolicy] = useState<MfaPolicy | null>(null);
  const [laedt, setLaedt] = useState(true);
  const [fehler, setFehler] = useState<string | null>(null);
  const [speichert, setSpeichert] = useState(false);

  const laden = useCallback(async () => {
    setLaedt(true);
    try {
      setPolicy(await fetchMfaPolicy());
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

  const speichern = async () => {
    if (!policy || speichert) return;
    setSpeichert(true);
    try {
      setPolicy(await saveMfaPolicy(policy));
      toast.success('2FA-Policy gespeichert');
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSpeichert(false);
    }
  };

  if (laedt) return <p className="text-sm text-ink-muted">Lade 2FA-Policy…</p>;
  if (fehler || !policy) {
    return <p role="alert" className="text-sm text-red-600">{fehler ?? 'Unbekannter Fehler'}</p>;
  }

  return (
    <Card variant="bordered">
      <CardHeader>
        <div className="flex items-center gap-2">
          <Lock className="h-5 w-5 text-primary-ink" />
          <CardTitle>2FA-Pflicht (mandantenweit)</CardTitle>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="rounded-md border border-primary-200 bg-primary-50 px-3 py-2.5 text-xs leading-relaxed text-primary-ink">
          <strong>Admin-Trennung &amp; Kundenwahl bei Mitarbeitern:</strong> Administratoren
          melden sich getrennt über <code className="rounded bg-surface px-1 py-0.5 font-mono text-[11px]">/admin/login</code>{' '}
          an. Ob auch <strong>Mitarbeiter</strong> oder <strong>Kolonnenführer</strong> 2FA
          nutzen müssen, entscheidet jeder Betrieb hier selbst (standardmäßig aus). Alternativ
          zur Authenticator-App können Mitarbeiter auf ihrem Smartphone Gesichtserkennung /
          Fingerabdruck (Passkey) hinterlegen.
        </div>
        <label className="flex min-h-[44px] sm:min-h-[32px] cursor-pointer items-center gap-2 text-sm text-ink">
          <input
            type="checkbox"
            className="h-6 w-6 shrink-0 rounded border-ink-strong accent-primary-600"
            checked={policy.mfa_pflicht_aktiv}
            onChange={(e) => setPolicy({ ...policy, mfa_pflicht_aktiv: e.target.checked })}
          />
          2FA-Pflicht aktiv
        </label>
        <label className="flex min-h-[44px] sm:min-h-[32px] cursor-pointer items-center gap-2 text-sm text-ink">
          <input
            type="checkbox"
            className="h-6 w-6 shrink-0 rounded border-ink-strong accent-primary-600"
            checked={policy.mfa_pflicht_alle_rollen}
            onChange={(e) => setPolicy({ ...policy, mfa_pflicht_alle_rollen: e.target.checked })}
          />
          Für alle Rollen verpflichtend
        </label>
        {!policy.mfa_pflicht_alle_rollen && (
          <div className="space-y-1">
            {ROLLEN.map((r) => (
              <label key={r.wert} className="flex min-h-[44px] sm:min-h-[32px] cursor-pointer items-center gap-2 text-sm text-ink">
                <input
                  type="checkbox"
                  className="h-6 w-6 shrink-0 rounded border-ink-strong accent-primary-600"
                  checked={policy.mfa_pflicht_rollen.includes(r.wert)}
                  onChange={(e) =>
                    setPolicy({
                      ...policy,
                      mfa_pflicht_rollen: e.target.checked
                        ? [...policy.mfa_pflicht_rollen, r.wert]
                        : policy.mfa_pflicht_rollen.filter((x) => x !== r.wert),
                    })
                  }
                />
                {r.label}
              </label>
            ))}
          </div>
        )}
        <Button onClick={() => void speichern()} disabled={speichert}>
          Speichern
        </Button>
      </CardContent>
    </Card>
  );
};
