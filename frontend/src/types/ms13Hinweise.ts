/**
 * MS 13 API types: Hinweis-/Mahnwesen and Zertifikate.
 *
 * Mirror of the backend routers /hinweise and /zertifikate. Binding
 * contract: timestamps/docs/features/ms13-design.md, section 5. Dates as ISO
 * YYYY-MM-DD, timestamps ISO 8601.
 */

// ===== Hinweise (routers/hinweise.py) =====
export type HinweisRegelId =
  | 'vergessene_ausstempelung'
  | 'offener_antrag'
  | 'zertifikat'
  | 'auftragsbudget'
  | 'ampelkonto';

export type HinweisSchwere = 'warnung' | 'kritisch';

export interface Hinweis {
  schluessel: string;
  regel: HinweisRegelId;
  schwere: HinweisSchwere;
  titel: string;
  text: string;
  entitaet_typ: string;
  entitaet_id: string | null;
  user_id: string | null;
  user_name: string | null;
  datum: string | null;
}

export interface HinweisZaehler {
  warnung: number;
  kritisch: number;
}

export interface HinweisRegeln {
  ausstempelung_stunden: number;
  antrag_stunden: number;
  zertifikat_tage: number;
  budget_warnung_prozent: number;
  budget_kritisch_prozent: number;
  ampel_gelb_stunden: number;
  ampel_rot_stunden: number;
}

export interface HinweisUebersicht {
  hinweise: Hinweis[];
  zaehler: HinweisZaehler;
  regeln: HinweisRegeln;
  zeitpunkt: string;
}

export interface HinweisQuittierenRequest {
  schluessel: string;
  grund?: string | null;
}

export interface HinweisMailResponse {
  gesendet_an: string;
  hinweise: number;
}

// ===== Zertifikate (routers/zertifikate.py) =====
export type ZertifikatTyp = 'tuev' | 'uvv' | 'ersthelfer' | 'schulung' | 'sonstige';

export type ZertifikatStatus = 'gueltig' | 'laeuft_ab' | 'abgelaufen';

export interface Zertifikat {
  id: string;
  mitarbeiter_id: string;
  mitarbeiter_vorname: string;
  mitarbeiter_nachname: string;
  typ: ZertifikatTyp;
  bezeichnung: string;
  ausgestellt_am: string | null;
  /** null = unbefristet. */
  gueltig_bis: string | null;
  notiz: string | null;
  is_active: boolean;
  status: ZertifikatStatus;
  tage_bis_ablauf: number | null;
}

export interface ZertifikatRequest {
  mitarbeiter_id: string;
  typ: ZertifikatTyp;
  bezeichnung: string;
  ausgestellt_am?: string | null;
  gueltig_bis?: string | null;
  notiz?: string | null;
}

export type ZertifikatPatchRequest = Partial<
  Pick<ZertifikatRequest, 'typ' | 'bezeichnung' | 'ausgestellt_am' | 'gueltig_bis' | 'notiz'>
>;
