/**
 * Serien-Logik (MS 10 SOLL-Ressourcenplaner): Zeitraum -> geplante Tage
 * nach Wochenend-/Feiertagsregeln. Standard: Samstag ja, Sonntag und
 * Feiertage werden ausgespart; Feiertagsregel auswaehlbar (Auslassen /
 * Naechster Werktag / Trotzdem planen).
 */
import { feiertageFuer, istSonntag, type Bundesland } from './feiertage';

export type FeiertagsRegel = 'auslassen' | 'naechster_werktag' | 'trotzdem';

export interface SerieRegeln {
  samstag: boolean;
  sonntag: boolean;
  feiertageEinschliessen: boolean;
  feiertagsRegel: FeiertagsRegel;
}

export const SERIE_DEFAULTS: SerieRegeln = {
  samstag: true, sonntag: false, feiertageEinschliessen: false,
  feiertagsRegel: 'auslassen',
};

const isFeiertag = (d: string, land: Bundesland): boolean =>
  Object.keys(feiertageFuer(d, d, land)).length > 0;

/**
 * Tage der Serie je Regel: Samstag/Sonntag/Feiertag standardmaessig
 * ausgespart (naechster_werktag verschiebt Feiertage auf den naechsten
 * Mo-Fr ohne Feiertag, mehrere Feiertage kollabieren auf einen Tag).
 */
export function serieTage(
  von: string, bis: string, regeln: SerieRegeln, land: Bundesland,
): string[] {
  const out: string[] = [];
  for (let d = von; d <= bis; d = addTageIso(d, 1)) {
    if (!regeln.samstag && wochentag(d) === 6) continue;
    if (!regeln.sonntag && istSonntag(d)) continue;
    const feiertag = isFeiertag(d, land);
    if (feiertag && regeln.feiertagsRegel === 'auslassen' && !regeln.feiertageEinschliessen) continue;
    if (feiertag && regeln.feiertagsRegel === 'naechster_werktag' && !regeln.feiertageEinschliessen) {
      let ziel = addTageIso(d, 1);
      while (istSonntag(ziel) || isFeiertag(ziel, land) || (!regeln.samstag && wochentag(ziel) === 6)) {
        ziel = addTageIso(ziel, 1);
        // Guard gegen endlose Schleife (alle Tage ausgespart)
        if (ziel > addTageIso(d, 30)) break;
  }
      out.push(ziel);
      continue;
    }
    out.push(d);
  }
  return Array.from(new Set(out)).sort();
}

function wochentag(d: string): number {
  return new Date(`${d}T00:00:00Z`).getUTCDay();
}

export function addTageIso(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}
