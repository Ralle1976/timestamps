/**
 * BMF-Reisepauschalen (Wave 10B)
 * Aktualitaet vor Auswertung und Export, die Tabelle je Bezugsdatum sowie
 * Import, Abruf und Jahres-Bestaetigung - die Schreibwege sind Admin-only.
 */

import { apiClient } from './api';

/**
 * bestaetigt: ein Admin hat den wirksamen Stand geprueft
 * standard:   ein Stand wirkt im Jahr, ist aber nicht bestaetigt
 * fehlt:      fuer das Datum gilt kein Tabellenstand
 */
export type BmfStatus = 'bestaetigt' | 'standard' | 'fehlt';

/** Zustand eines Tages. `warnung` steht wortgleich im Export, `hinweis` benennt den Stand. */
export interface BmfAktualitaetInfo {
  status: BmfStatus;
  bezugsdatum: string;
  bezugsjahr: number;
  bestaetigt: boolean;
  /** Ein geladener Stand des Mandanten wirkt (statt des mitgelieferten Standards). */
  geladen: boolean;
  veraltet: boolean;
  warnung: string;
  hinweis: string;
  stand_jahr: number | null;
  bmf_schreiben_datum: string | null;
  stand_datum: string | null;
  gueltig_ab: string | null;
  quelle_url: string | null;
  quelle_hinweis: string | null;
  quelle_typ: 'fixture' | 'upload' | 'url' | null;
  kennung: string | null;
  pruefsumme: string | null;
  bestaetigt_am: string | null;
  bestaetigt_von: string | null;
  /** Zeitpunkt der letzten menschlichen Pruefung/Bestaetigung (entspricht bestaetigt_am). */
  letzte_pruefung?: string | null;
}

/** Zustand eines Zeitraums: der schlimmste Tag, dazu je Jahr und je Abschnitt (Stichtag). */
export interface BmfAktualitaetZeitraum extends BmfAktualitaetInfo {
  jahre: BmfAktualitaetInfo[];
  abschnitte: BmfAktualitaetInfo[];
  /** Registry nicht lesbar: es gilt der mitgelieferte Standard, Bestaetigungen sind ungeprueft. */
  fallback: boolean;
  /** Optionaler Zeitstempel der letzten Aktualitaetspruefung am Server. */
  geprueft_am?: string | null;
}

export interface BmfVersionInfo {
  kennung: string;
  gueltig_ab: string;
  stand_datum: string;
  quelle_hinweis: string;
  quelle_url: string | null;
  quelle_typ: 'fixture' | 'upload' | 'url';
  pruefsumme: string;
  importiert_am: string | null;
  ist_standard: boolean;
}

export interface BmfPauschaleLand {
  code: string;
  land: string;
  stadt: string | null;
  vma_24h_eur: string;
  vma_8h_eur: string;
  uebernachtung_eur: string;
  waehrung: string;
}

export interface BmfBestaetigung {
  jahr: number;
  kennung: string;
  bestaetigt_am: string;
  /** False, sobald der Stand unter dieser Kennung mit anderen Betraegen neu importiert wurde. */
  gueltig: boolean;
}

export interface BmfPauschalenStand {
  bmf_aktualitaet: BmfAktualitaetZeitraum;
  version: BmfVersionInfo;
  pauschalen: BmfPauschaleLand[];
  versionen: BmfVersionInfo[];
  bestaetigungen: BmfBestaetigung[];
  /** Der Server kennt eine Quelle (BMF_PAUSCHALEN_QUELLE_URL); sonst bleibt nur der JSON-Import. */
  quelle_konfiguriert: boolean;
  /** Offizielle BMF-Uebersichtsseite fuer den direkten Pruef-Klick im neuen Tab. */
  amtliche_quelle_url?: string;
}

/** Antwort des Imports: welcher Stand, wie viele Saetze, und ob er einen vorhandenen ersetzt hat. */
export interface BmfSyncAntwort {
  kennung: string;
  gueltig_ab: string;
  stand_datum: string;
  pruefsumme: string;
  anzahl: number;
  ersetzt: boolean;
}

/** Ohne Zeitraum prueft der Server ab heute; sonst den schlimmsten Tag des Zeitraums. */
export async function fetchBmfAktualitaet(
  zeitraum: { von_datum?: string; bis_datum?: string } = {}
): Promise<BmfAktualitaetZeitraum> {
  const { data } = await apiClient.get<BmfAktualitaetZeitraum>('/vma/aktualitaet', {
    params: zeitraum,
  });
  return data;
}

export async function fetchBmfPauschalen(bezugsdatum?: string): Promise<BmfPauschalenStand> {
  const { data } = await apiClient.get<BmfPauschalenStand>('/aussendienst/vma-pauschalen', {
    params: bezugsdatum ? { bezugsdatum } : undefined,
  });
  return data;
}

/** Ruft die serverseitig konfigurierte Quelle ab (409, wenn keine hinterlegt ist). */
export function syncBmfAusQuelle(): Promise<BmfSyncAntwort> {
  return apiClient
    .post<BmfSyncAntwort>('/vma/sync', { quelle: 'url' })
    .then((res) => res.data);
}

/** Nimmt ein JSON-Dokument als Tabellenstand auf (Upsert ueber die Kennung, 422 mit Grund). */
export function importiereBmfDokument(dokument: unknown): Promise<BmfSyncAntwort> {
  return apiClient
    .post<BmfSyncAntwort>('/vma/sync', { quelle: 'dokument', dokument })
    .then((res) => res.data);
}

export function bestaetigeBmf(jahr: number, kennung: string): Promise<BmfAktualitaetZeitraum> {
  return apiClient
    .post<BmfAktualitaetZeitraum>('/vma/aktualitaet/bestaetigen', { jahr, kennung })
    .then((res) => res.data);
}

/** Liest die gewaehlte JSON-Datei; Lesefehler werden zur Meldung fuer die Oberflaeche. */
export async function liesBmfDatei(datei: Blob): Promise<unknown> {
  let text: string;
  try {
    // eine BOM am Dateianfang (Windows-Editoren) wuerde JSON.parse scheitern lassen
    text = (await datei.text()).replace(/^\uFEFF/, '');
  } catch {
    throw new Error('Die Datei konnte nicht gelesen werden.');
  }
  try {
    return JSON.parse(text);
  } catch {
    throw new Error('Die Datei enthält kein gültiges JSON. Bitte die unveränderte .json-Datei wählen.');
  }
}
