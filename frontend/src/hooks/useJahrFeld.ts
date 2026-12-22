/**
 * useJahrFeld — Jahresfeld, das erst ein vollständiges Jahr lädt (#122).
 *
 * Ein input[type=number] meldet ein geleertes Feld als '' und jedes getippte
 * Zwischen-„2“ als 2. Mit Number(e.target.value) im onChange wurde daraus
 * jahr=0 bzw. 2, und die Anfragen liefen mit diesem Jahr zum Server (422).
 * Der Hook hält den Feldtext getrennt vom geladenen Jahr: `jahr` wechselt nur,
 * wenn ein vollständiges Jahr zwischen 2000 und 2100 im Feld steht; beim
 * Verlassen zeigt das Feld wieder das geladene Jahr.
 */

import { useCallback, useState, type ChangeEvent } from 'react';

/** Gleicher Bereich wie Query(..., ge=2000, le=2100) im Backend und min/max am Feld. */
export const JAHR_MIN = 2000;
export const JAHR_MAX = 2100;

/** Das Jahr im Text, wenn es vollständig und im gültigen Bereich ist; sonst null. */
export function liesJahr(text: string): number | null {
  if (!/^\d{4}$/.test(text)) return null;
  const jahr = Number(text);
  return jahr >= JAHR_MIN && jahr <= JAHR_MAX ? jahr : null;
}

export function useJahrFeld(startjahr = new Date().getFullYear()) {
  const [jahr, setJahr] = useState(startjahr);
  const [jahrText, setJahrText] = useState(String(startjahr));

  const onJahrChange = useCallback((e: ChangeEvent<HTMLInputElement>) => {
    const text = e.target.value;
    setJahrText(text);
    const gelesen = liesJahr(text);
    if (gelesen !== null) setJahr(gelesen);
  }, []);

  const onJahrBlur = useCallback(() => {
    setJahrText(String(jahr));
  }, [jahr]);

  return { jahr, jahrText, onJahrChange, onJahrBlur };
}
