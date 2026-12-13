/**
 * Tagesstatus der Einzelansicht (MS 11).
 *
 * Ausgelagert wie statusMeta.ts: die Statuslogik bleibt damit separat
 * testbar und die Komponentendatei enthaelt nur Rendering. Die Matrix bleibt
 * serverseitig (dort ist auch die ArbZG-Bewertung) — hier geht es um die
 * eigene Zeiterfassung: gearbeitet, offen oder unvollstaendig.
 */

import { bloeckeFuerTag } from '../../utils/kalender';
import type { MatrixStatus, ZeitEntry } from '../../types';

export interface TagesUebersicht {
  status: MatrixStatus;
  /** Netto-Arbeitsminuten des Tages. */
  nettoMinuten: number;
}

export function tagesUebersicht(
  entries: ZeitEntry[],
  jetzt: Date = new Date()
): TagesUebersicht {
  if (entries.length === 0) {
    return { status: 'frei', nettoMinuten: 0 };
  }

  const bloecke = bloeckeFuerTag(entries, jetzt);
  const arbeit = bloecke.filter((block) => block.art === 'arbeit');
  const offen = bloecke.filter((block) => block.art === 'offen');
  const nettoMinuten = [...arbeit, ...offen].reduce(
    (summe, block) => summe + Math.max(0, block.endeMin - block.startMin),
    0
  );

  let status: MatrixStatus = 'frei';
  if (offen.length > 0) {
    status = 'offen';
  } else if (arbeit.length > 0) {
    status = 'vollstaendig';
  } else {
    // Eintraege ohne Arbeitsblock (z. B. nur "Gehen") sind eine Luecke.
    status = 'unvollstaendig';
  }

  return { status, nettoMinuten };
}
