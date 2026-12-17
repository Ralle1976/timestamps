/**
 * Muster des Serien-Dialogs (Planer 2.0): Zeitraum → Tage nach freien
 * Wochentagen, Ausnahmetagen und Feiertagsregel; Phase und Meilenstein
 * werden als Notizen an die Einsätze gegeben. Die Feiertage kommen vom
 * geladenen Board — der Dialog plant nur innerhalb der Tafel.
 */
import type { Slot } from '../../../services/planungstafelService';
import type { FeiertagsRegel } from '../serie';
import { addTage, isoWochentag, tageZwischen } from './kalenderRaster';
import { zellSchluessel } from './zuweisung';

export interface SerienRegeln {
  von: string;
  bis: string;
  /** ISO-Wochentage 0 = Montag … 6 = Sonntag. */
  wochentage: number[];
  /** Tage im Wochentag-Muster, die trotzdem nicht geplant werden. */
  ausnahmen: string[];
  feiertagsRegel: FeiertagsRegel;
}

/** Anfang der Meilenstein-Notiz — die Tafel zeigt dazu eine Fahne. */
export const MEILENSTEIN = 'Meilenstein';

export interface Meilenstein {
  datum: string;
  text: string;
}

/** Fertiges Muster für die Auswahl der Tafel (Aktion `musterSetzen`). */
export interface Muster {
  auftragId: string;
  zellen: string[];
  /** Zeitraum und Wochentage der Aktionsleiste — sie gelten für neu gewählte Zeilen. */
  bereich: { von: string; bis: string; wochentage: number[] };
  slot: Slot;
  notiz: string | null;
  zellNotizen: Record<string, string>;
}

/**
 * Tage der Serie. Feiertage im Muster werden ausgelassen, geplant oder auf
 * den nächsten Mo–Fr ohne Feiertag und Ausnahme geschoben — mehrere
 * Feiertage fallen dann auf denselben Tag. Hinter dem Ende der Serie liegt
 * kein Ziel, der Tag entfällt dann.
 */
export function serienTage(regeln: SerienRegeln, feiertage: Record<string, string>): string[] {
  const ausser = new Set(regeln.ausnahmen);
  const out = new Set<string>();
  for (const d of tageZwischen(regeln.von, regeln.bis)) {
    if (!regeln.wochentage.includes(isoWochentag(d)) || ausser.has(d)) continue;
    if (!feiertage[d] || regeln.feiertagsRegel === 'trotzdem') {
      out.add(d);
    } else if (regeln.feiertagsRegel === 'naechster_werktag') {
      let ziel = addTage(d, 1);
      while (isoWochentag(ziel) > 4 || feiertage[ziel] || ausser.has(ziel)) ziel = addTage(ziel, 1);
      if (ziel <= regeln.bis) out.add(ziel);
    }
  }
  return [...out].sort();
}

/**
 * Notizen einer Phase: jede Zelle nennt den Phasennamen, die Zellen am
 * Meilensteintag stattdessen den Meilenstein — ein Einsatz je Zelle.
 */
export function phasenNotizen(
  spurIds: string[], phase: string, meilenstein: Meilenstein | null,
): Pick<Muster, 'notiz' | 'zellNotizen'> {
  if (!meilenstein) return { notiz: phase.trim().slice(0, 500), zellNotizen: {} };
  const text = `${MEILENSTEIN}: ${meilenstein.text.trim()}`.slice(0, 500);
  return {
    notiz: phase.trim().slice(0, 500),
    zellNotizen: Object.fromEntries(spurIds.map((s) => [zellSchluessel(s, meilenstein.datum), text])),
  };
}
