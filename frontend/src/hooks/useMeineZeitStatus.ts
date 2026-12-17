/**
 * useMeineZeitStatus — Eigener Stempel-Status (GET /zeiterfassung/meine/status)
 * fuer Header-Stempeluhr und Stempel-Panel, mit selbst loesender ArbZG-§5-Sperre.
 *
 * Neu geladen wird bei jedem Statuswechsel des Stempel-Stores. Waehrend die
 * Ruhezeit-Sperre angezeigt wird zusaetzlich: zum Ende der Ruhezeit, spaetestens
 * alle KONTROLL_MS (die Geraeteuhr kann nachgehen) sowie beim Zurueckkehren in
 * die App und wenn das Netz wieder da ist. Meldet der Server dasselbe Ende
 * weiter als aktiv, obwohl es clientseitig vorbei ist (Geraeteuhr vor), waechst
 * der Abstand. Der Server bleibt der einzige Richter (#42) - hier wird nur die
 * Anzeige aktuell gehalten.
 */

import { useEffect, useRef, useState } from 'react';
import { getMeineZeitStatus } from '../services';
import type { MeineZeitStatusResponse } from '../types';
import type { ClockStatus } from '../utils';

/** Nach frei_ab so lange zuwarten, bis Anfrage und Latenz sicher dahinter liegen. */
const PUFFER_MS = 3_000;
/** Erster Abstand zwischen zwei Anfragen, wenn frei_ab clientseitig schon vorbei ist. */
const NACHFRAGEN_MS = 10_000;
/** Laengste Wartezeit bis zur naechsten Anfrage; begrenzt auch setTimeout. */
const KONTROLL_MS = 300_000;

/** Die angezeigte Sperre: null = keine, sonst ihr Ende (null, wenn der Server keins nennt). */
type Sperre = { freiAb: string | null } | null;

const sperreVon = (status: MeineZeitStatusResponse): Sperre =>
  status.ruhezeit_aktiv ? { freiAb: status.ruhezeit_frei_ab ?? null } : null;

/**
 * Wartezeit bis zur naechsten Status-Anfrage, solange die Sperre angezeigt wird.
 * zaehler: wie oft hintereinander dasselbe Ende als aktiv gemeldet wurde.
 */
export function naechsteRuhezeitAnfrageMs(
  freiAb: string | null,
  jetztMs: number = Date.now(),
  zaehler = 0
): number {
  const restMs = freiAb ? Date.parse(freiAb) - jetztMs + PUFFER_MS : NaN;
  if (Number.isNaN(restMs)) return KONTROLL_MS;
  if (restMs <= 0) return Math.min(NACHFRAGEN_MS * 2 ** zaehler, KONTROLL_MS);
  return Math.min(restMs, KONTROLL_MS);
}

/**
 * Laedt den Status und haelt die Ruhezeit-Sperre aktuell, bis die Rueckgabe
 * aufgerufen wird. Ohne Effect, damit das Timing ohne DOM testbar ist.
 * angezeigt: Sperre, die aus einem vorigen Lauf noch angezeigt wird.
 */
export function beobachteMeineZeitStatus(
  setStatus: (status: MeineZeitStatusResponse) => void,
  angezeigt: () => Sperre = () => null
): () => void {
  let aktiv = true;
  let lauf = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let sperre = angezeigt();
  let zaehler = 0;

  const laden = async () => {
    clearTimeout(timer);
    const meineLauf = ++lauf;
    let status: MeineZeitStatusResponse | null = null;
    try {
      status = await getMeineZeitStatus();
    } catch {
      /* Offline/Fehler: letzter Stand bleibt, unten wartet der naechste Versuch */
    }
    // Eine ueberholte Antwort (z. B. Timer und Fokus gleichzeitig) setzt nichts mehr.
    if (!aktiv || meineLauf !== lauf) return;
    if (status) {
      setStatus(status);
      const naechste = sperreVon(status);
      zaehler = naechste && naechste.freiAb === sperre?.freiAb ? zaehler + 1 : 0;
      sperre = naechste;
    }
    if (sperre) {
      timer = setTimeout(() => void laden(), naechsteRuhezeitAnfrageMs(sperre.freiAb, Date.now(), zaehler));
    }
  };

  const beiRueckkehr = () => {
    if (sperre && document.visibilityState === 'visible') void laden();
  };
  document.addEventListener('visibilitychange', beiRueckkehr);
  window.addEventListener('focus', beiRueckkehr);
  window.addEventListener('online', beiRueckkehr);

  void laden();

  return () => {
    aktiv = false;
    clearTimeout(timer);
    document.removeEventListener('visibilitychange', beiRueckkehr);
    window.removeEventListener('focus', beiRueckkehr);
    window.removeEventListener('online', beiRueckkehr);
  };
}

export function useMeineZeitStatus(
  currentStatus: ClockStatus,
  isClockingIn: boolean
): MeineZeitStatusResponse | null {
  const [meineStatus, setMeineStatus] = useState<MeineZeitStatusResponse | null>(null);
  // Wechselt der Store-Status, startet der Effect neu - die Sperre wird aber weiter angezeigt.
  const angezeigt = useRef<Sperre>(null);

  useEffect(
    () =>
      beobachteMeineZeitStatus(
        (status) => {
          angezeigt.current = sperreVon(status);
          setMeineStatus(status);
        },
        () => angezeigt.current
      ),
    [currentStatus, isClockingIn]
  );

  return meineStatus;
}
