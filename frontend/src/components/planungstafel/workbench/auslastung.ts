/**
 * Auslastung einer Spur je Tag und Woche (Planer 2.0): plan gegen soll mit
 * 15 min Toleranz je Soll-Tag. Ohne Sollzeit-Kaskade zaehlen Werktage mit 8 h;
 * Wochenende, Feiertag und Abwesenheit haben 0 h Soll.
 */
import type { EinsatzOut, ZeileOut } from '../../../services/planungstafelService';
import { feiertageFuer, type Bundesland } from '../feiertage';
import { wochentag } from './kalenderRaster';
import { zeitBereich } from './schichtZeiten';

export const TOLERANZ_STUNDEN = 0.25;
export const STANDARD_SOLL_STUNDEN = 8;

export type AuslastungStatus = 'unterbucht' | 'passt' | 'ueberbucht' | 'frei';

export interface Auslastung { plan: number; soll: number; status: AuslastungStatus }

export const AUSLASTUNG_LABEL: Record<AuslastungStatus, string> = {
  unterbucht: 'unterbucht', passt: 'passt', ueberbucht: 'überbucht', frei: 'frei',
};

export function stundenText(n: number): string {
  return String(n).replace('.', ',');
}

function runden(n: number): number {
  return Math.round(n * 100) / 100;
}

/** Der Backend zaehlt Einsaetze ohne echte Zeiten mit 8 h, egal welcher Slot. */
export const EINSATZ_STUNDEN_OHNE_ZEITEN = 8;

/** Einsatz-Dauer — dieselbe Formel wie einsatz_dauer_stunden im Backend. */
export function stunden(e: Pick<EinsatzOut, 'slot' | 'start_zeit' | 'end_zeit'>): number {
  if (!e.start_zeit || !e.end_zeit) return EINSATZ_STUNDEN_OHNE_ZEITEN;
  const [von, bis] = zeitBereich(e);
  return runden(bis - von);
}

function istWerktag(tag: string, feiertage: Record<string, string>): boolean {
  const wt = wochentag(tag);
  return wt !== 0 && wt !== 6 && !feiertage[tag];
}

export function abwesend(zeile: ZeileOut, tag: string): boolean {
  return zeile.abwesenheiten.some((a) => a.von_datum <= tag && tag <= a.bis_datum);
}

export function sollAmTag(zeile: ZeileOut, tag: string, feiertage: Record<string, string>): number {
  if (abwesend(zeile, tag)) return 0;
  const soll = zeile.soll_pro_tag?.[tag];
  if (soll !== undefined) return soll;
  return istWerktag(tag, feiertage) ? STANDARD_SOLL_STUNDEN : 0;
}

function planAmTag(zeile: ZeileOut, tag: string): number {
  return runden(zeile.einsaetze
    .filter((e) => e.datum === tag && e.status !== 'abgesagt')
    .reduce((sum, e) => sum + stunden(e), 0));
}

export function statusVon(plan: number, soll: number, sollTage: number): AuslastungStatus {
  if (soll <= 0) return plan > TOLERANZ_STUNDEN ? 'ueberbucht' : 'frei';
  if (plan <= 0) return 'unterbucht';
  const toleranz = TOLERANZ_STUNDEN * Math.max(1, sollTage);
  if (plan < soll - toleranz) return 'unterbucht';
  if (plan > soll + toleranz) return 'ueberbucht';
  return 'passt';
}

export function auslastung(zeile: ZeileOut, tage: string[], feiertage: Record<string, string>): Auslastung {
  let plan = 0;
  let soll = 0;
  let sollTage = 0;
  for (const tag of tage) {
    const s = sollAmTag(zeile, tag, feiertage);
    soll += s;
    if (s > 0) sollTage += 1;
    plan += planAmTag(zeile, tag);
  }
  return { plan: runden(plan), soll: runden(soll), status: statusVon(plan, soll, sollTage) };
}

/** Tagessumme ueber Blatt-Spuren; Kolonne-Aggregate bleiben aussen vor. */
export function tagesSumme(
  zeilen: ZeileOut[], tag: string, feiertage: Record<string, string>,
): Auslastung {
  let plan = 0;
  let soll = 0;
  let sollTage = 0;
  for (const z of zeilen) {
    const s = sollAmTag(z, tag, feiertage);
    plan += planAmTag(z, tag);
    soll += s;
    if (s > 0) sollTage += 1;
  }
  return { plan: runden(plan), soll: runden(soll), status: statusVon(plan, soll, sollTage) };
}

/** Summe ueber mehrere Blatt-Zeilen (Team, Kolonne). */
export function summeAuslastung(
  zeilen: ZeileOut[], tage: string[], feiertage: Record<string, string>,
): Auslastung {
  let plan = 0;
  let soll = 0;
  let sollTage = 0;
  for (const z of zeilen) {
    for (const tag of tage) {
      const s = sollAmTag(z, tag, feiertage);
      plan += planAmTag(z, tag);
      soll += s;
      if (s > 0) sollTage += 1;
    }
  }
  return { plan: runden(plan), soll: runden(soll), status: statusVon(plan, soll, sollTage) };
}

export function feiertageKarte(von: string, bis: string, land: Bundesland, server?: Record<string, string>) {
  return { ...feiertageFuer(von, bis, land), ...(server ?? {}) };
}
