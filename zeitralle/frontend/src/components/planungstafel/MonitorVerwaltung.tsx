/**
 * MonitorVerwaltung (MS 10): Zweitmonitor-Geraete verwalten — Token
 * ausstellen (Klartext nur EINMAL sichtbar), Geraet sperren und
 * PIN setzen. Nur Tenant-Admin (Route-Guard in App.tsx).
 */
import { useCallback, useEffect, useState } from 'react';
import {
  listMonitorGeraete, issueMonitorToken, revokeMonitorGeraet, setMonitorPin,
  type MonitorGeraet,
} from '../../services/planungstafelService';
import { getErrorMessage } from '../../services';

const FIELD = 'rounded border border-ink-border px-2 py-1 text-xs text-ink';

export default function MonitorVerwaltung() {
  const [geraete, setGeraete] = useState<MonitorGeraet[]>([]);
  const [name, setName] = useState('');
  const [pin, setPin] = useState('');
  const [neuToken, setNeuToken] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const laden = useCallback(async () => {
    try {
      setGeraete(await listMonitorGeraete());
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }, []);

  useEffect(() => { void laden(); }, [laden]);

  async function tokenAusstellen() {
    setBusy(true); setError(''); setNeuToken(null);
    try {
      const res = await issueMonitorToken(name.trim() || 'Monitor');
      setNeuToken(res.token);
      setName('');
      await laden();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally { setBusy(false); }
  }

  async function pinSetzen() {
    setBusy(true); setError('');
    try {
      await setMonitorPin(pin.trim());
      setPin('');
    } catch (err) {
      setError(getErrorMessage(err));
    } finally { setBusy(false); }
  }

  return (
    <section aria-label="Zweitmonitor-Verwaltung"
      className="rounded-lg border border-ink-border bg-surface p-4">
      <h2 className="mb-2 text-base font-bold text-ink">Zweitmonitor (DSGVO-maskiert)</h2>
      <p className="mb-3 text-xs text-ink-muted">
        Geräte zeigen nur Namen, Kolonne und Einsatz-Status — keine Krankheits­gründe,
        keine Lohn-/Stundensätze. Abruf unter <code>/planer/monitor</code> mit Token;
        bei gesetzter PIN zusätzlich PIN-Sperre.
      </p>
      {error && <p className="mb-2 rounded bg-red-50 p-2 text-xs text-red-800" role="alert">{error}</p>}
      {neuToken && (
        <div className="mb-3 rounded border border-amber-400 bg-amber-50 p-2 text-xs text-amber-900">
          <strong>Neuer Token (nur jetzt sichtbar):</strong>
          <code className="mt-1 block break-all select-all">{neuToken}</code>
        </div>
      )}
      <div className="mb-3 flex flex-wrap items-end gap-2">
        <span>
          <label className="mb-0.5 block text-[10px] font-semibold text-ink-muted" htmlFor="mv-name">Gerätename</label>
          <input id="mv-name" className={FIELD} value={name} placeholder="z.B. Baustelle Nord"
            onChange={(e) => setName(e.target.value)} />
        </span>
        <button type="button" disabled={busy} onClick={() => { void tokenAusstellen(); }}
          className="rounded bg-primary-600 px-3 py-1.5 text-xs font-semibold text-[var(--zr-accent-contrast)] hover:bg-ink/90 disabled:opacity-40">
          Token ausstellen
        </button>
        <span className="mx-1 h-5 w-px bg-ink-border" aria-hidden="true" />
        <span>
          <label className="mb-0.5 block text-[10px] font-semibold text-ink-muted" htmlFor="mv-pin">Monitor-PIN (4–12)</label>
          <input id="mv-pin" className={FIELD} value={pin} inputMode="numeric" maxLength={12}
            onChange={(e) => setPin(e.target.value.replace(/\D/g, ''))} />
        </span>
        <button type="button" disabled={busy || pin.length < 4} onClick={() => { void pinSetzen(); }}
          className="rounded border border-ink-strong px-3 py-1.5 text-xs font-medium disabled:opacity-40">
          PIN setzen
        </button>
      </div>
      {geraete.length === 0 ? (
        <p className="text-xs text-ink-muted">Noch keine Monitor-Geräte ausgestellt.</p>
      ) : (
        <table className="w-full border-collapse text-xs">
          <thead>
            <tr className="bg-surface-sunken text-ink">
              <th className="border px-2 py-1 text-left">Name</th>
              <th className="border px-2 py-1 text-left">Prüfprefix</th>
              <th className="border px-2 py-1 text-left">Status</th>
              <th className="border px-2 py-1 text-left">Läuft ab</th>
              <th className="border px-2 py-1 text-left">Letzter Zugriff</th>
              <th className="border px-2 py-1" aria-label="Aktionen" />
            </tr>
          </thead>
          <tbody>
            {geraete.map((g) => (
              <tr key={g.id} className="text-ink">
                <td className="border px-2 py-1">{g.name}</td>
                <td className="border px-2 py-1">{g.pruefpraefix ?? '—'}</td>
                <td className="border px-2 py-1">{g.is_active ? 'Aktiv' : 'Gesperrt'}</td>
                <td className="border px-2 py-1">{g.expires_at?.slice(0, 10) ?? 'ohne Ablauf'}</td>
                <td className="border px-2 py-1">{g.letzter_zugriff?.slice(0, 16).replace('T', ' ') ?? '—'}</td>
                <td className="border px-2 py-1 text-right">
                  {g.is_active && (
                    <button type="button" disabled={busy}
                      onClick={async () => { setBusy(true); try { await revokeMonitorGeraet(g.id); await laden(); } finally { setBusy(false); } }}
                      className="rounded border border-red-300 px-2 py-0.5 text-red-700 hover:bg-red-50">
                      Sperren
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
