/**
 * KioskPage (MS 13) - /kiosk
 * Stationaeres Wandterminal ohne Login und ohne MainLayout. Einmal mit der
 * Mandanten-ID eingerichtet, meldet sich jeder Mitarbeiter mit PIN oder Badge
 * an. Nach jedem Stempel (und nach Ablauf der Kiosk-Sitzung) setzt das
 * Terminal nach fuenf Sekunden zurueck, damit niemand am Geraet angemeldet
 * stehen bleibt.
 */
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { MonitorSmartphone, Settings } from 'lucide-react';
import { Button } from '../components/common';
import { KioskIdentifikation } from '../components/kiosk/KioskIdentifikation';
import { KioskTerminal } from '../components/kiosk/KioskTerminal';
import {
  getErrorMessage,
  kioskAuftraege,
  kioskSessionBeenden,
  kioskSessionOeffnen,
  kioskStatus,
  kioskStempeln,
} from '../services';
import { KIOSK_TERMINAL_STORAGE_KEY } from '../types';
import type {
  KioskAuftrag,
  KioskNaechsterSchritt,
  KioskStatus,
  KioskTerminalKonfiguration,
} from '../types';

const RUECKKEHR_MS = 5000;
const SITZUNG_MS = 5 * 60 * 1000;
const UUID_MUSTER = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function ladeKonfiguration(): KioskTerminalKonfiguration | null {
  try {
    const roh = localStorage.getItem(KIOSK_TERMINAL_STORAGE_KEY);
    if (!roh) return null;
    const daten = JSON.parse(roh) as KioskTerminalKonfiguration;
    return daten.tenant_id ? daten : null;
  } catch {
    return null;
  }
}

export const KioskPage: React.FC = () => {
  const [konfiguration, setKonfiguration] = useState<KioskTerminalKonfiguration | null>(() =>
    ladeKonfiguration(),
  );
  const [tenantEingabe, setTenantEingabe] = useState('');
  const [nameEingabe, setNameEingabe] = useState('');
  const [token, setToken] = useState<string | null>(null);
  const [status, setStatus] = useState<KioskStatus | null>(null);
  const [auftraege, setAuftraege] = useState<KioskAuftrag[]>([]);
  const [auftragId, setAuftragId] = useState('');
  const [busy, setBusy] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const [erfolg, setErfolg] = useState<string | null>(null);
  const [warnungen, setWarnungen] = useState<string[]>([]);
  const rueckkehr = useRef<ReturnType<typeof setTimeout> | null>(null);
  const sitzung = useRef<ReturnType<typeof setTimeout> | null>(null);

  const zeitgeberLoeschen = useCallback(() => {
    if (rueckkehr.current) clearTimeout(rueckkehr.current);
    if (sitzung.current) clearTimeout(sitzung.current);
    rueckkehr.current = null;
    sitzung.current = null;
  }, []);

  const abmelden = useCallback(() => {
    zeitgeberLoeschen();
    setToken((altes) => {
      if (altes) void kioskSessionBeenden(altes).catch(() => undefined);
      return null;
    });
    setStatus(null);
    setAuftraege([]);
    setErfolg(null);
    setWarnungen([]);
    setAuftragId('');
    setFehler(null);
  }, [zeitgeberLoeschen]);

  useEffect(() => () => zeitgeberLoeschen(), [zeitgeberLoeschen]);

  const laden = useCallback(async (aktivesToken: string) => {
    const [neuerStatus, liste] = await Promise.all([
      kioskStatus(aktivesToken),
      kioskAuftraege(aktivesToken),
    ]);
    setStatus(neuerStatus);
    setAuftraege(liste);
  }, []);

  const sessionStarten = async (art: 'pin' | 'badge', wert: string) => {
    if (!konfiguration) return;
    setBusy(true);
    setFehler(null);
    try {
      const antwort = await kioskSessionOeffnen({
        tenant_id: konfiguration.tenant_id,
        ...(art === 'pin' ? { pin: wert } : { badge: wert }),
      });
      setToken(antwort.token);
      await laden(antwort.token);
      sitzung.current = setTimeout(() => abmelden(), SITZUNG_MS);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const stempeln = async (typ: KioskNaechsterSchritt) => {
    if (!token) return;
    setBusy(true);
    setFehler(null);
    setErfolg(null);
    try {
      const antwort = await kioskStempeln(token, {
        typ,
        auftrag_id: auftragId || undefined,
      });
      const TYP_LABELS: Record<string, string> = {
        kommen: 'Kommen',
        gehen: 'Gehen',
        pause_start: 'Pause Start',
        pause_ende: 'Pause Ende',
        dienstgang: 'Dienstgang',
      };
      setErfolg(
        `${TYP_LABELS[antwort.typ] ?? antwort.typ} um ${new Date(antwort.timestamp).toLocaleTimeString('de-DE', {
          hour: '2-digit',
          minute: '2-digit',
        })} Uhr gespeichert`,
      );
      setWarnungen(antwort.warnungen);
      rueckkehr.current = setTimeout(() => abmelden(), RUECKKEHR_MS);
    } catch (err) {
      setFehler(getErrorMessage(err));
      // Der Server nennt den erlaubten Schritt; den Stand neu holen.
      try {
        await laden(token);
      } catch {
        abmelden();
      }
    } finally {
      setBusy(false);
    }
  };

  const einrichten = (event: React.FormEvent) => {
    event.preventDefault();
    const tenantId = tenantEingabe.trim();
    if (!UUID_MUSTER.test(tenantId)) {
      setFehler('Bitte die Mandanten-ID als UUID eingeben (aus den Einstellungen).');
      return;
    }
    const neu: KioskTerminalKonfiguration = {
      tenant_id: tenantId,
      tenant_name: nameEingabe.trim() || 'Terminal',
    };
    try {
      localStorage.setItem(KIOSK_TERMINAL_STORAGE_KEY, JSON.stringify(neu));
    } catch {
      setFehler('Der Browser erlaubt keinen lokalen Speicher – die Einrichtung hält nicht.');
      return;
    }
    setKonfiguration(neu);
    setFehler(null);
  };

  const neuEinrichten = () => {
    abmelden();
    try {
      localStorage.removeItem(KIOSK_TERMINAL_STORAGE_KEY);
    } catch {
      // ohne Speicher ist auch nichts zu loeschen
    }
    setKonfiguration(null);
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-surface-sunken px-4 py-10">
      {!konfiguration ? (
        <form
          onSubmit={einrichten}
          className="w-full max-w-md space-y-4 rounded-lg border border-ink-border bg-surface p-6"
        >
          <div className="flex items-center gap-2">
            <MonitorSmartphone className="h-5 w-5 text-primary-ink" />
            <h1 className="text-xl font-bold text-ink">Terminal einrichten</h1>
          </div>
          <p className="text-sm text-ink-muted">
            Dieses Gerät wird einmalig mit dem Mandanten verbunden. Danach melden sich alle
            Mitarbeiter hier mit PIN oder Badge an.
          </p>
          <label className="block text-sm">
            <span className="font-medium text-ink">Mandanten-ID (UUID)</span>
            <input
              value={tenantEingabe}
              onChange={(event) => setTenantEingabe(event.target.value)}
              placeholder="00000000-0000-0000-0000-000000000000"
              className="mt-1 w-full rounded-md border border-ink-border px-3 py-2 font-mono text-sm"
            />
          </label>
          <label className="block text-sm">
            <span className="font-medium text-ink">Bezeichnung des Terminals (optional)</span>
            <input
              value={nameEingabe}
              onChange={(event) => setNameEingabe(event.target.value)}
              placeholder="Werkstatt"
              className="mt-1 w-full rounded-md border border-ink-border px-3 py-2"
            />
          </label>
          {fehler && (
            <p
              role="alert"
              className="rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {fehler}
            </p>
          )}
          <Button type="submit" fullWidth>
            Terminal verbinden
          </Button>
        </form>
      ) : (
        <div className="w-full max-w-xl">
          <div className="mb-6 flex items-center justify-between text-sm text-ink-muted">
            <span className="flex items-center gap-2">
              <MonitorSmartphone className="h-4 w-4" />
              {konfiguration.tenant_name ?? 'Terminal'}
            </span>
            <button
              type="button"
              onClick={neuEinrichten}
              className="flex items-center gap-1 rounded px-2 py-1 hover:bg-surface-sunken"
            >
              <Settings className="h-4 w-4" />
              Einrichtung
            </button>
          </div>

          {fehler && token && (
            <p
              role="alert"
              className="mb-4 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {fehler}
            </p>
          )}

          {token && status ? (
            <KioskTerminal
              status={status}
              kioskToken={token}
              auftraege={auftraege}
              auftragId={auftragId}
              busy={busy}
              erfolg={erfolg}
              warnungen={warnungen}
              onAuftrag={setAuftragId}
              onStempeln={(typ) => void stempeln(typ)}
              onAbmelden={abmelden}
            />
          ) : (
            <KioskIdentifikation
              busy={busy}
              fehler={fehler}
              onPin={(pin) => void sessionStarten('pin', pin)}
              onBadge={(inhalt) => void sessionStarten('badge', inhalt)}
            />
          )}
        </div>
      )}
    </div>
  );
};
