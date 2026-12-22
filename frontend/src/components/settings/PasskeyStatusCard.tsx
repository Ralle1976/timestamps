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
import { useI18n } from '../../i18n';
import type { PasskeyItem } from '../../types';

export const PasskeyStatusCard: React.FC = () => {
  const { t } = useI18n();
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

  const tr = (key: string, fallback: string, vars?: Record<string, string | number>): string => {
    const resolved = t(key, vars);
    return resolved && resolved !== key ? resolved : fallback;
  };

  const multiDeviceBadge = tr('passkey.multiDeviceBadge', 'Mehrere Geräte möglich');
  const multiDeviceHint = tr(
    'passkey.multiDeviceHint',
    'Sie können pro Mitarbeiter mehrere Geräte gleichzeitig hinterlegen, parallel nutzen und einzeln verwalten (z. B. Firmenhandy, privates Smartphone, Tablet, Laptop oder Windows Hello).'
  );
  const deviceCountLabel = tr('passkey.deviceCount', `${items.length} Gerät(e) verknüpft`, {
    count: items.length,
  });
  const placeholderLabel = tr(
    'passkey.placeholder',
    'Gerätename (z. B. Firmen-iPhone, Tablet, Laptop)'
  );
  const registerAnotherLabel = tr('passkey.registerAnother', 'Weiteres Gerät registrieren');

  return (
    <Card variant="bordered">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <Fingerprint className="h-5 w-5 text-primary-ink" aria-hidden="true" />
            <CardTitle>Smartphone-Biometrie / Passkey (optional)</CardTitle>
            <span
              data-testid="passkey-multi-device-badge"
              className="inline-flex items-center rounded-full border border-primary-600/30 bg-primary-50 px-2 py-0.5 text-[11px] font-semibold text-primary-ink"
            >
              {multiDeviceBadge}
            </span>
            <span
              data-testid="passkey-count-badge"
              className="inline-flex items-center rounded-full border border-ink-border bg-surface-sunken px-2 py-0.5 text-[11px] font-semibold tabular-nums text-ink"
            >
              {deviceCountLabel}
            </span>
          </div>
          <InfoTooltip
            title="DSGVO-sicher ohne Biometrie-Upload"
            text="Gesichtserkennung (Face ID / Android) und Fingerabdruck verlassen niemals Ihr Gerät. Auf dem Server liegt nur ein öffentlicher kryptografischer Schlüssel (WebAuthn) — pro Mitarbeiter können mehrere Geräte parallel hinterlegt werden."
            align="right"
          />
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <p data-testid="passkey-multi-device-hint" className="text-sm text-ink-muted">
          {multiDeviceHint}
        </p>

        {!unterstuetzt && (
          <p className="rounded-md border border-warning-600/30 bg-warning-50 px-3 py-2 text-xs text-ink">
            Dieser Browser bzw. diese Verbindung unterstützt aktuell keine Passkeys (erfordert
            HTTPS und einen modernen Mobil-/Desktop-Browser).
          </p>
        )}

        {unterstuetzt && (
          <form onSubmit={registrieren} className="flex flex-col gap-2 sm:flex-row">
            <input
              type="text"
              aria-label={placeholderLabel}
              value={geraeteName}
              onChange={(e) => setGeraeteName(e.target.value)}
              placeholder={placeholderLabel}
              maxLength={80}
              disabled={busy}
              className="flex-1 rounded-lg border border-ink-strong bg-surface px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
            />
            <Button type="submit" variant="primary" isLoading={busy} className="shrink-0">
              <Plus className="me-1.5 h-4 w-4" aria-hidden="true" />
              {items.length > 0 ? registerAnotherLabel : 'Gerät registrieren'}
            </Button>
          </form>
        )}

        {fehler && (
          <p role="alert" className="text-sm text-danger-600">
            {fehler}
          </p>
        )}

        {laedt ? (
          <p className="text-sm text-ink-muted">Lade hinterlegte Geräte…</p>
        ) : items.length === 0 ? (
          <p className="text-xs text-ink-muted">Noch kein Gerät / Passkey hinterlegt.</p>
        ) : (
          <ul className="divide-y divide-ink-border rounded-md border border-ink-border">
            {items.map((item) => (
              <li
                key={item.id}
                className="flex items-center justify-between gap-3 px-3 py-2.5 text-sm"
              >
                <div className="min-w-0">
                  <p className="font-medium text-ink">{item.geraete_name}</p>
                  <p className="text-xs text-ink-muted">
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
                  <Trash2 className="h-4 w-4 text-danger-600" aria-hidden="true" />
                </Button>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
};
