/**
 * Titel und Ton der Bedienleiste (Planer 2.0): was gerade los ist — bereit,
 * gesperrt, Hinweise. Reine Funktion, damit Fußzeile und Live-Region
 * dieselbe Aussage treffen.
 */
import { tagMonat } from './kalenderRaster';
import type { WorkbenchState } from './zuweisung';
import type { VorschauKonflikt, ZuweisungVorschau } from './zuweisungVorschau';

export type Pruefung = { konflikte: VorschauKonflikt[]; blockiert: boolean };
export type Ton = 'ok' | 'neutral' | 'hart' | 'weich';

/** "1 harter Konflikt", "2 weiche Konflikte" — Zahl und Artikel passen sich an. */
function konfliktTitel(anzahl: number, hart: boolean): string {
  if (anzahl === 1) return hart ? 'harter Konflikt' : 'weicher Konflikt';
  return `${hart ? 'harte' : 'weiche'} Konflikte`;
}

/** Bestands-Meldung der Anleitung — Zahl, Ton und "im Zeitraum" gehören zusammen. */
export function bestandText(bestand: { hart: number; weich: number }): string {
  const n = bestand.hart + bestand.weich;
  return n === 0 ? 'Keine Konflikte im Zeitraum' : `${n} ${konfliktTitel(n, bestand.hart > 0)} im Zeitraum`;
}

export function konfliktText(k: VorschauKonflikt): string {
  return `${k.name ? `${k.name}: ` : ''}${k.text}${k.datum ? ` · ${tagMonat(k.datum)}` : ''}`;
}

/** Ein neutraler Ton heißt: Auftrag oder Zellen fehlen, oder es ist nichts planbar. */
export function statusVon(
  state: Exclude<WorkbenchState, { modus: 'leer' }>, vorschau: ZuweisungVorschau | null, pruefung: Pruefung | null,
): { titel: string; ton: Ton } {
  const konflikte = pruefung?.konflikte ?? [];
  const ohneZellen = state.modus === 'zuweisen' && state.zellen.length === 0;
  const ohneAuftrag = state.modus === 'zuweisen' && state.zellen.length > 0 && !state.auftragId;
  // Jede gewählte Zelle liegt in einer Abwesenheit — der Server würde nichts anlegen.
  if (ohneZellen || ohneAuftrag || vorschau?.posten.length === 0) {
    return {
      titel: ohneZellen ? 'Noch keine Zellen gewählt' : ohneAuftrag ? 'Auftrag fehlt' : 'Nichts zu planen',
      ton: 'neutral',
    };
  }
  if (pruefung?.blockiert) {
    const hart = konflikte.filter((k) => k.hart).length;
    return { titel: `Nicht möglich — ${hart} ${konfliktTitel(hart, true)}`, ton: 'hart' };
  }
  return konflikte.length ? { titel: 'Hinweise — Bestätigen ist möglich', ton: 'weich' }
    : { titel: 'Bereit zum Bestätigen', ton: 'ok' };
}
