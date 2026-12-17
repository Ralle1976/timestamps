/**
 * ApiKeysTabPanel (Wave 5) — Tab 3 auf /integrationen
 * - API-Schluessel anlegen (X-API-Key, SHA-256 serverseitig), einmaliges Reveal-Banner + Copy
 * - Bestehende Schluessel listen & widerrufen
 * - Dokumentation: Inbound (Push), Outbound (Pull), Bidirektional + curl-Beispiele
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Copy, ExternalLink, KeyRound, Plus, ShieldAlert, Terminal, Trash2 } from 'lucide-react';
import toast from 'react-hot-toast';
import { Button, Card, CardContent, CardHeader, CardTitle, InlineAlert, Spinner } from '../common';
import { createApiKey, getApiKeys, getErrorMessage, revokeApiKey } from '../../services';
import type { ApiKeyScope, ApiKeySummary } from '../../types';

const SCOPE_LABELS: Record<ApiKeyScope, string> = {
  read: 'Nur Lesen (Pull / Auswertungen / Stammdaten abrufen)',
  read_write: 'Lesen & Schreiben (Bidirektional: Aufträge/Stammdaten pushen)',
  admin: 'Vollzugriff Mandant (Admin-Automatisierung)',
};

const SCOPE_BADGE: Record<ApiKeyScope, string> = {
  read: 'Nur Lesen',
  read_write: 'Lesen & Schreiben',
  admin: 'Admin-Vollzugriff',
};

export const ApiKeysTabPanel: React.FC = () => {
  const [keys, setKeys] = useState<ApiKeySummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [fehler, setFehler] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [scope, setScope] = useState<ApiKeyScope>('read');
  const [gueltigBis, setGueltigBis] = useState('');
  const [creating, setCreating] = useState(false);
  const [revealedKey, setRevealedKey] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const origin =
    typeof window !== 'undefined' && window.location.origin
      ? window.location.origin
      : 'https://ihr-server.example.de';

  const loadKeys = useCallback(async () => {
    setLoading(true);
    setFehler(null);
    try {
      const list = await getApiKeys();
      setKeys(list);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadKeys();
  }, [loadKeys]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    setFehler(null);
    try {
      const res = await createApiKey({
        name: name.trim(),
        scope,
        gueltig_bis: gueltigBis ? `${gueltigBis}T23:59:59Z` : null,
      });
      setRevealedKey(res.api_key);
      setName('');
      setGueltigBis('');
      toast.success('API-Schlüssel erstellt — bitte jetzt sicher kopieren!');
      await loadKeys();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setCreating(false);
    }
  };

  const handleRevoke = async (k: ApiKeySummary) => {
    setBusyId(k.id);
    setFehler(null);
    try {
      await revokeApiKey(k.id);
      toast.success(`API-Schlüssel „${k.name}“ widerrufen`);
      await loadKeys();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const copyText = async (txt: string, msg: string) => {
    try {
      await navigator.clipboard.writeText(txt);
      toast.success(msg);
    } catch {
      toast.error('Zwischenablage nicht verfügbar — bitte manuell markieren.');
    }
  };

  const samplePull = `curl -s "${origin}/api/v1/auftraege" -H "X-API-Key: IHR_API_SCHLUESSEL"`;
  const samplePush = `curl -s -X POST "${origin}/api/v1/auftraege" -H "X-API-Key: IHR_API_SCHLUESSEL" -H "Content-Type: application/json" -d '{"name":"Bauvorhaben Nord","nummer":"BV-2026-42"}'`;

  return (
    <div className="space-y-6" data-testid="api-keys-tab-panel">
      {fehler && <InlineAlert variant="danger" title="Fehler">{fehler}</InlineAlert>}

      {revealedKey && (
        <div
          data-testid="api-key-reveal-banner"
          className="rounded-lg border-2 border-warning-600/60 bg-warning-50 p-4 text-ink"
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="flex items-center gap-1.5 text-sm font-bold">
                <ShieldAlert className="h-4 w-4 text-warning-600" aria-hidden="true" />
                Neuer API-Schlüssel erstellt (wird nur dieses eine Mal im Klartext angezeigt!)
              </p>
              <code className="mt-2 block break-all rounded border border-warning-600/35 bg-surface px-3 py-2 font-mono text-xs text-ink">
                {revealedKey}
              </code>
            </div>
            <div className="flex gap-2">
              <Button
                size="sm"
                onClick={() => void copyText(revealedKey, 'API-Schlüssel in Zwischenablage kopiert')}
              >
                <Copy className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                Kopieren
              </Button>
              <Button size="sm" variant="secondary" onClick={() => setRevealedKey(null)}>
                Verstanden / Schließen
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Neuen API-Schluessel anlegen */}
      <Card variant="bordered">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <KeyRound className="h-4 w-4 text-primary-ink" aria-hidden="true" />
            Neuen REST-API-Schlüssel (X-API-Key) erzeugen
          </CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreate} className="grid grid-cols-1 gap-3 md:grid-cols-4">
            <div className="md:col-span-2">
              <label className="mb-1 block text-xs font-medium text-ink">Name / Verwendungszweck *</label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="z. B. ERP-Abgleich Nachtlauf oder PowerBI Analytics"
                className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 text-sm text-ink"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-ink">Berechtigung (Scope)</label>
              <select
                value={scope}
                onChange={(e) => setScope(e.target.value as ApiKeyScope)}
                className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-2.5 text-sm text-ink"
              >
                <option value="read">read (Nur Abruf / Outbound)</option>
                <option value="read_write">read_write (Bidirektional)</option>
                <option value="admin">admin (Mandanten-Vollzugriff)</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-ink">Ablaufdatum (optional)</label>
              <input
                type="date"
                value={gueltigBis}
                onChange={(e) => setGueltigBis(e.target.value)}
                className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 text-sm text-ink"
              />
            </div>
            <div className="md:col-span-4 flex flex-wrap items-center justify-between gap-2 pt-1">
              <span className="text-xs text-ink-muted">{SCOPE_LABELS[scope]}</span>
              <Button type="submit" isLoading={creating}>
                <Plus className="mr-1.5 h-4 w-4" aria-hidden="true" />
                API-Schlüssel generieren
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* Aktive / Widerrufene Schluessel */}
      <Card variant="bordered">
        <CardHeader>
          <CardTitle className="text-base">Vorhandene API-Schlüssel ({keys.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <Spinner size="md" className="py-6" />
          ) : keys.length === 0 ? (
            <p className="text-sm text-ink-muted">
              Noch keine API-Schlüssel angelegt. Externe Systeme können zusätzlich über Kurzzeit-JWT (`Bearer`) zugreifen.
            </p>
          ) : (
            <div className="overflow-x-auto rounded-md border border-ink-border">
              <table className="min-w-full divide-y divide-ink-border text-sm">
                <thead className="bg-surface-sunken text-left text-xs font-semibold text-ink-muted">
                  <tr>
                    <th className="px-3 py-2">Name</th>
                    <th className="px-3 py-2">Präfix</th>
                    <th className="px-3 py-2">Scope</th>
                    <th className="px-3 py-2">Letzte Nutzung</th>
                    <th className="px-3 py-2">Status</th>
                    <th className="px-3 py-2 text-right">Aktion</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-border">
                  {keys.map((k) => (
                    <tr key={k.id}>
                      <td className="px-3 py-2 font-medium text-ink">{k.name}</td>
                      <td className="px-3 py-2 font-mono text-xs text-ink-muted">{k.prefix}…</td>
                      <td className="px-3 py-2 text-xs text-ink">
                        <span className="rounded bg-surface-sunken px-2 py-0.5 font-medium text-ink">
                          {SCOPE_BADGE[k.scope] ?? k.scope}
                        </span>
                      </td>
                      <td className="px-3 py-2 text-xs text-ink-muted">
                        {k.letzte_nutzung_am
                          ? k.letzte_nutzung_am
                              .slice(0, 16)
                              .replace(/^(\d{4})-(\d{2})-(\d{2})T/, '$3.$2.$1 ')
                          : 'Noch nie'}
                      </td>
                      <td className="px-3 py-2">
                        <span
                          className={
                            k.is_active
                              ? 'rounded bg-emerald-100 px-2 py-0.5 text-xs font-medium text-emerald-800'
                              : 'rounded bg-red-100 px-2 py-0.5 text-xs font-medium text-red-800'
                          }
                        >
                          {k.is_active ? 'Aktiv' : 'Widerrufen'}
                        </span>
                      </td>
                      <td className="px-3 py-2 text-right">
                        {k.is_active ? (
                          <Button
                            size="sm"
                            variant="danger"
                            disabled={busyId === k.id}
                            onClick={() => void handleRevoke(k)}
                          >
                            <Trash2 className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                            Widerrufen
                          </Button>
                        ) : (
                          <span className="text-xs text-ink-muted">Inaktiv</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Bidirektionale Endpunkt-Matrix + curl Beispiele */}
      <Card variant="bordered">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Terminal className="h-4 w-4 text-primary-ink" aria-hidden="true" />
            Einweg- vs. Bidirektionale REST-API Nutzung (`X-API-Key` / `Bearer JWT`)
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4 text-xs">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <div className="rounded-md border border-ink-border bg-surface-sunken p-3">
              <div className="font-semibold text-ink">1. Outbound / Pull (Einweg Lesen)</div>
              <p className="mt-1 text-ink-muted">
                BI, Controlling &amp; Lohnbüro ziehen Daten per <code>GET</code> (Scope <code>read</code>):
                <code> /api/v1/analytics/*</code>, <code>/api/v1/auftraege</code>, <code>/api/v1/merkmale/werte/*</code>.
              </p>
            </div>
            <div className="rounded-md border border-ink-border bg-surface-sunken p-3">
              <div className="font-semibold text-ink">2. Inbound / Push (Einweg Schreiben)</div>
              <p className="mt-1 text-ink-muted">
                ERP-Systeme liefern Stammdaten/Aufträge an (Scope <code>read_write</code>):
                <code> POST /api/v1/auftraege</code>, <code>PUT /api/v1/merkmale/werte/*</code>, CSV-/GAEB-Import.
              </p>
            </div>
            <div className="rounded-md border border-ink-border bg-surface-sunken p-3">
              <div className="font-semibold text-ink">3. Bidirektional (ERP-Roundtrip)</div>
              <p className="mt-1 text-ink-muted">
                ERP legt Aufträge/Kundennummern an, Mitarbeiter stempeln Zeiten, ERP ruft{' '}
                <code>GET /api/v1/analytics/leistungsnachweis</code> &amp; <code>DATEV</code> wieder ab.
              </p>
            </div>
          </div>

          <div className="space-y-2">
            <div>
              <div className="mb-1 flex items-center justify-between font-medium text-ink">
                <span>Beispiel Pull (GET mit X-API-Key):</span>
                <button
                  type="button"
                  onClick={() => void copyText(samplePull, 'curl Pull-Befehl kopiert')}
                  className="inline-flex items-center gap-1 text-primary-ink underline"
                >
                  <Copy className="h-3 w-3" aria-hidden="true" />
                  Kopieren
                </button>
              </div>
              <pre className="overflow-x-auto rounded bg-surface-sunken p-2.5 font-mono text-[11px] text-ink">
                {samplePull}
              </pre>
            </div>
            <div>
              <div className="mb-1 flex items-center justify-between font-medium text-ink">
                <span>Beispiel Push / Bidirektional (POST mit X-API-Key, Scope read_write):</span>
                <button
                  type="button"
                  onClick={() => void copyText(samplePush, 'curl Push-Befehl kopiert')}
                  className="inline-flex items-center gap-1 text-primary-ink underline"
                >
                  <Copy className="h-3 w-3" aria-hidden="true" />
                  Kopieren
                </button>
              </div>
              <pre className="overflow-x-auto rounded bg-surface-sunken p-2.5 font-mono text-[11px] text-ink">
                {samplePush}
              </pre>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-primary-600/30 bg-primary-50/60 p-3.5">
            <div className="space-y-0.5">
              <div className="font-semibold text-ink">
                Interaktive REST-API Sandbox (eigenständiger Docker-Container)
              </div>
              <p className="text-xs text-ink-muted">
                Teste Auftrags-Push, Idempotenz-Check und JSON/CSV-Pull direkt gegen eine
                isolierte 60-Minuten-Demo-DB inklusive 1-Klick-DSGVO-Sofortlöschung.
              </p>
            </div>
            <a
              href="/api-sandbox/"
              target="_blank"
              rel="noopener noreferrer"
              data-testid="open-api-sandbox-btn"
              className="inline-flex min-h-[40px] items-center gap-1.5 rounded-md bg-primary-600 px-3.5 py-2 text-xs font-semibold text-primary-contrast hover:bg-primary-700"
            >
              <span>Interaktive REST-API Sandbox öffnen</span>
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
          </div>
        </CardContent>
      </Card>
    </div>
  );
};
