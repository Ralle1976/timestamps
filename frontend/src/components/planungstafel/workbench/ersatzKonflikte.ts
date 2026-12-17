/**
 * Ersatz-Konflikte (Planer 2.0, Slice 2): Mitarbeiter-Einsätze mit hartem
 * Konflikt — die löst ein anderer Mitarbeiter auf. Rein gerechnet; das
 * Banner zeigt sie, das Dreieck der Zelle öffnet denselben Assistenten.
 */
import type { EinsatzOut, ZeileOut } from '../../../services/planungstafelService';
import { SLOTS } from './schichtZeiten';

/** Nur diese Konflikte löst ein anderer Mitarbeiter — Maschine und Auftrag bleiben, wie sie sind. */
export const ERSATZ_KONFLIKTE: ReadonlySet<string> = new Set(['doppelbelegung', 'abwesenheit', 'ruhezeit']);

export interface KonfliktEinsatz {
  einsatz: EinsatzOut;
  /** Name des Mitarbeiters, der aktuell eingeplant ist. */
  name: string;
  /** Text des ersten harten Konflikts — der Rest steht in der Zelle. */
  text: string;
}

/** Mitarbeiter-Einsätze mit hartem Konflikt — je Einsatz einmal, nach Tag und Schicht. */
export function konfliktEinsaetze(blatt: ZeileOut[]): KonfliktEinsatz[] {
  const out = new Map<string, KonfliktEinsatz>();
  for (const zeile of blatt) {
    if (zeile.ressource_typ !== 'mitarbeiter') continue;
    for (const k of zeile.konflikte) {
      if (k.hart === false || !ERSATZ_KONFLIKTE.has(k.typ)) continue;
      const einsatz = zeile.einsaetze.find((e) => e.datum === k.datum && e.slot === k.slot);
      if (!einsatz || out.has(einsatz.id)) continue;
      out.set(einsatz.id, { einsatz, name: zeile.name, text: k.text });
    }
  }
  return [...out.values()].sort((a, b) => a.einsatz.datum.localeCompare(b.einsatz.datum)
    || SLOTS.indexOf(a.einsatz.slot) - SLOTS.indexOf(b.einsatz.slot));
}