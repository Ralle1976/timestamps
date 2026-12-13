/**
 * MonitorPage (MS 10 Zweitmonitor): Standalone-Ansicht ohne JWT-Login.
 * Auth nur via X-Monitor-Token (einmalig aus der Monitor-Verwaltung
 * kopiert, localStorage) und optionaler PIN; Live-Auto-Refresh und
 * Inaktivitaets-Sperre. Payload ist serverseitig DSGVO-maskiert —
 * diese Seite zeigt nur, was die Whitelist hergibt (kein Grund, kein Lohn).
 */
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { getMonitorBoard, verifyMonitorPin, type MonitorBoardResponse } from '../services/planungstafelService';

const TOKEN_KEY = 'timestamps.monitor.token';
const REFRESH_SEK = 30;
const INAKTIV_SPERRE_MIN = 5;

type Status = 'setup' | 'pin' | 'live' | 'gesperrt';

function addTage(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

export const MonitorPage: React.FC = () => {
  const [status, setStatus] = useState<Status>('setup');
  const [token, setToken] = useState<string | null>(localStorage.getItem(TOKEN_KEY));
  const [board, setBoard] = useState<MonitorBoardResponse | null>(null);
  const [pin, setPin] = useState('');
  const [fehler, setFehler] = useState('');
  const [pinHinweis, setPinHinweis] = useState('');
  const [laeuft, setLaeuft] = useState(false);
  const letzteAktiv = useRef<number>(Date.now());

  const ladeBoard = useCallback(async (t: string | null) => {
    try {
      const von = new Date().toISOString().slice(0, 10);
      const bis = addTage(von, 6);
      setBoard(await getMonitorBoard(t, von, bis));
      setFehler('');
      return true;
    } catch (err: unknown) {
      const code = (err as { response?: { status?: number } }).response?.status;
      if (code === 401) {
        // Daten sofort aus dem DOM nehmen, bevor die Sperre greift
        setBoard(null);
        setStatus('gesperrt');
      } else {
        setFehler('Abruf fehlgeschlagen — Token ungültig oder Server nicht erreichbar.');
      }
      return false;
    }
  }, []);

  // Token vorhanden -> erst PIN-Sperre (PIN ist optional: 404 = kein PIN gesetzt)
  useEffect(() => {
    if (token) setStatus('pin');
  }, [token]);

  // Auto-Refresh + Inaktivitaets-Sperre
  useEffect(() => {
    if (!laeuft || status !== 'live') return undefined;
    const refresh = setInterval(() => {
      if (Date.now() - letzteAktiv.current > INAKTIV_SPERRE_MIN * 60000) {
        setBoard(null); // Daten nicht hinter dem Sperrschirm stehen lassen
        setStatus('gesperrt');
        return;
      }
      void ladeBoard(token);
    }, REFRESH_SEK * 1000);
    return () => clearInterval(refresh);
  }, [laeuft, status, token, ladeBoard]);

  // Aktivitaet ruecksetzt Sperre
  useEffect(() => {
    const aktiv = () => { letzteAktiv.current = Date.now(); };
    ['mousemove', 'keydown', 'touchstart'].forEach((ev) =>
      document.addEventListener(ev, aktiv, { passive: true }));
    return () => ['mousemove', 'keydown', 'touchstart'].forEach((ev) =>
      document.removeEventListener(ev, aktiv));
  }, []);

  async function pinPruefen() {
    setFehler('');
    setPinHinweis('');
    try {
      await verifyMonitorPin(token, pin.trim());
    } catch (err: unknown) {
      const code = (err as { response?: { status?: number } }).response?.status;
      if (code === 404) {
        // Kein PIN eingerichtet: Token allein bleibt gueltig, Hinweis anzeigen
        setPinHinweis('Kein Monitor-PIN eingerichtet — Token allein aktiv. PIN in der Monitor-Verwaltung empfohlen.');
      } else {
        setFehler('PIN falsch oder Gerät gesperrt.');
        return;
      }
    }
    setPin('');
    setStatus('live');
    setLaeuft(true);
    letzteAktiv.current = Date.now();
    void ladeBoard(token);
  }

  function tokenSpeichern() {
    const t = (document.getElementById('mon-token') as HTMLInputElement)?.value.trim();
    if (!t) return;
    localStorage.setItem(TOKEN_KEY, t);
    setToken(t);
    setStatus('pin');
  }

  if (status === 'setup') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#161513] p-6 text-[#ECEBE6]">
        <div className="w-full max-w-md space-y-3 rounded-xl border border-[#332E27] bg-[#1E1C19] p-6 shadow-xl">
          <h1 className="text-xl font-bold">Zweitmonitor einrichten</h1>
          <p className="text-sm text-[#A8A69E]">
            Monitor-Token aus der Monitor-Verwaltung (SOLL-Ressourcenplaner → Monitor-Verwaltung) einfügen.
          </p>
          <input id="mon-token" className="w-full rounded border border-[#4A4338] bg-[#161513] px-3 py-2 text-sm text-[#ECEBE6] placeholder:text-[#A8A69E]"
            placeholder="Monitor-Token" />
          <button type="button" onClick={tokenSpeichern}
            className="w-full rounded bg-emerald-700 px-4 py-2 text-sm font-bold text-white">
            Monitor starten
          </button>
          {fehler && <p className="text-xs text-red-400">{fehler}</p>}
        </div>
      </div>
    );
  }

  if (status === 'pin' || status === 'gesperrt') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#161513] p-6 text-[#ECEBE6]">
        <div className="w-full max-w-sm space-y-3 rounded-xl border border-[#332E27] bg-[#1E1C19] p-6 text-center shadow-xl">
          <h1 className="text-xl font-bold">
            {status === 'gesperrt' ? 'Gesperrt — Inaktivität' : 'Monitor-PIN'}
          </h1>
          <p className="text-sm text-[#A8A69E]">PIN des Monitors eingeben (4–12 Ziffern).</p>
          <input className="w-full rounded border border-[#4A4338] bg-[#161513] px-3 py-2 text-center text-2xl tracking-widest text-[#ECEBE6]"
            inputMode="numeric" maxLength={12} value={pin}
            onChange={(e) => setPin(e.target.value.replace(/\D/g, ''))} />
          <button type="button" onClick={() => { void pinPruefen(); }}
            className="w-full rounded bg-emerald-700 px-4 py-2 text-sm font-bold text-white hover:bg-emerald-600">
            Entsperren
          </button>
          {fehler && <p className="text-xs text-red-400">{fehler}</p>}
          <button type="button"
            onClick={() => { localStorage.removeItem(TOKEN_KEY); setToken(null); setStatus('setup'); }}
            className="text-xs text-[#A8A69E] underline hover:text-[#ECEBE6]">
            Anderen Token verwenden
          </button>
        </div>
      </div>
    );
  }

  // status === 'live'
  const tage: string[] = [];
  if (board) {
    for (let d = board.von; d <= board.bis; d = addTage(d, 1)) tage.push(d);
  }
  return (
    <div className="min-h-screen bg-[#161513] p-4 text-[#ECEBE6]">
      <div className="mb-3 flex items-center justify-between text-xs text-[#A8A69E]">
        <span>
          Team-Übersicht (DSGVO-maskiert) · {board ? `${board.von} – ${board.bis}` : '…'}
          {board?.generiert_am && ` · Stand ${board.generiert_am.slice(11, 16)} Uhr`}
        </span>
        <span>Live-Refresh alle {REFRESH_SEK}s · Sperre nach {INAKTIV_SPERRE_MIN} Min Inaktivität</span>
      </div>
      {pinHinweis && <p className="mb-2 text-xs text-amber-400">{pinHinweis}</p>}
      <table className="w-full border-collapse text-sm">
        <thead>
          <tr className="text-[#A8A69E]">
            <th className="border-b border-[#3D372F] px-2 py-1 text-left">Team</th>
            {tage.map((d) => (
              <th key={d} className="border-b border-[#3D372F] px-2 py-1 text-center">
                {d.slice(8, 10)}.{d.slice(5, 7)}. ({['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'][new Date(`${d}T00:00:00Z`).getUTCDay()]})
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {board?.zeilen.map((z) => (
            <tr key={z.name}>
              <td className="border-b border-[#2D2822] px-2 py-1">
                <span className="font-semibold">{z.name}</span>
                {z.kolonne_name && <span className="ml-2 text-xs text-[#A8A69E]">{z.kolonne_name}</span>}
              </td>
              {tage.map((d) => {
                const abw = z.abwesenheiten.find((a) => a.von_datum <= d && d <= a.bis_datum);
                const es = z.einsaetze.filter((e) => e.datum === d && e.status !== 'abgesagt');
                return (
                  <td key={d} className="border-b border-[#2D2822] px-2 py-1 text-center">
                    {abw ? (
                      <span className="text-xs font-semibold text-amber-400">⛔ Abwesend</span>
                    ) : es.length ? (
                      <span className="inline-flex flex-wrap gap-1">
                        {es.map((e, i) => (
                          <span key={i}
                            className={`rounded px-1.5 py-0.5 text-[11px] font-semibold ${e.status === 'bestaetigt' ? 'bg-emerald-900/70 text-emerald-100 border border-emerald-700/60' : 'bg-[#2A1B12] text-[#FDBA74] border border-[#FB923C]/40'}`}>
                            {['Tag', 'Früh', 'Spät', 'Nacht'][['tag', 'frueh', 'spaet', 'nacht'].indexOf(e.slot)] ?? e.slot}
                            {e.auftrag_name ? ` · ${e.auftrag_name}` : ''}
                          </span>
                        ))}
                      </span>
                    ) : <span className="text-[#6E695F]">—</span>}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {!board?.zeilen.length && <p className="mt-4 text-sm text-[#A8A69E]">Keine Zeilen im Zeitraum.</p>}
    </div>
  );
}
