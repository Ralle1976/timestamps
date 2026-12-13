/**
 * MS 15 API types: Arbeitsunfall-Dokumentation (SGB VII §193).
 *
 * Mirror of the backend routers /arbeitsunfaelle (routers/arbeitsunfaelle.py
 * + routers/arbeitsunfall_meldung.py). Gesundheitsdaten (Hergang,
 * Verletzungsart) sind Teil des Datensatzes — meldepflichtig und die
 * Meldefrist berechnet immer der Server.
 */

export type ArbeitsunfallStatus =
  | 'erfasst'
  | 'gemeldet'
  | 'abgeschlossen'
  | 'storniert';

export interface ZeugeEingabe {
  name: string;
}

export interface Arbeitsunfall {
  id: string;
  unfall_nummer: string;
  mitarbeiter_id: string | null;
  betroffener_name: string;
  auftrag_id: string | null;
  /** ISO 8601 — exakter Ereignis-Zeitpunkt. */
  ereignis_zeitpunkt: string;
  ort: string;
  unfallhergang: string;
  verletzungsart: string;
  koerperstelle: string | null;
  toedlich: boolean;
  /** Bekannte Ausfalltage (null = noch unbekannt). */
  arbeitsunfaehig_tage: number | null;
  /** Serverseitig abgeleitet: Tod oder Ausfall > 3 Kalendertage. */
  meldepflichtig: boolean;
  /** ISO YYYY-MM-DD — Kenntnisnahme + 3 Kalendertage (§193 Abs. 5). */
  meldefrist_bis: string;
  erste_hilfe: string | null;
  erste_hilfe_durch: string | null;
  zeugen: { name: string }[] | null;
  status: ArbeitsunfallStatus;
  bg_gemeldet_am: string | null;
  bg_aktenzeichen: string | null;
  created_at: string;
  updated_at: string;
}

export interface ArbeitsunfallCreatePayload {
  mitarbeiter_id: string;
  /** datetime-local: "2026-12-09T14:30". */
  ereignis_zeitpunkt: string;
  ort: string;
  unfallhergang: string;
  verletzungsart: string;
  koerperstelle?: string | null;
  toedlich: boolean;
  arbeitsunfaehig_tage?: number | null;
  erste_hilfe?: string | null;
  erste_hilfe_durch?: string | null;
  zeugen?: ZeugeEingabe[] | null;
  kenntnisnahme_am?: string | null;
  auftrag_id?: string | null;
}

export interface ArbeitsunfallUpdatePayload {
  ort?: string;
  unfallhergang?: string;
  verletzungsart?: string;
  koerperstelle?: string | null;
  toedlich?: boolean;
  arbeitsunfaehig_tage?: number | null;
  erste_hilfe?: string | null;
  erste_hilfe_durch?: string | null;
  zeugen?: ZeugeEingabe[] | null;
  kenntnisnahme_am?: string | null;
  auftrag_id?: string | null;
}

export interface ArbeitsunfallMeldungPayload {
  gemeldet_am?: string | null;
  bg_aktenzeichen?: string | null;
}
