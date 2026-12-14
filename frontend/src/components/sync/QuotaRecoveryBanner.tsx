import { useEffect, useState } from 'react';
import { AlertTriangle } from 'lucide-react';

const QUOTA_EVENT = 'timestamps:outbox-quota';

/**
 * QuotaRecoveryBanner — Hinweis bei vollem Gerätespeicher (Wave 6).
 *
 * IndexedDB meldet QuotaExceededError: Offline-Stempel liegen solange im
 * Arbeitsspeicher, bis der Speicher wieder schreibbar ist. Das Banner
 * erklärt die Situation und verschwindet, sobald die Fallback-Queue
 * gespiegelt wurde ('timestamps:outbox-quota' mit detail.behoben = true).
 */
export function QuotaRecoveryBanner() {
  const [sichtbar, setSichtbar] = useState(false);

  useEffect(() => {
    const onQuota = (event: Event) => {
      const behoben = (event as CustomEvent<{ behoben?: boolean }>).detail?.behoben === true;
      setSichtbar(!behoben);
    };
    window.addEventListener(QUOTA_EVENT, onQuota);
    return () => window.removeEventListener(QUOTA_EVENT, onQuota);
  }, []);

  if (!sichtbar) return null;

  return (
    <div
      role="alert"
      className="mb-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800"
    >
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
      <p>
        <strong>Gerätespeicher voll:</strong> Neue Stempel werden vorübergehend im Arbeitsspeicher
        vorgehalten und automatisch gesichert, sobald Speicher frei wird. Stempel nicht verlieren,
        bevorzugt WLAN aktivieren und Sync abwarten.
      </p>
    </div>
  );
}
