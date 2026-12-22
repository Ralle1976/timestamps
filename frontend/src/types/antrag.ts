/**
 * Request (Antrag) types: contract of routers/antraege.py (AntragResponse), the
 * counter-proposal routers and the preview-days endpoint.
 */
import { ApplicationType, ApplicationStatus } from './database';

// ===== Anträge (Contract: routers/antraege.py, AntragResponse) =====
export interface CreateAntragRequest {
  typ: ApplicationType;
  von_datum: string;
  bis_datum: string;
  grund?: string;
}

export interface AntragResponse {
  id: string;
  user_id?: string | null;
  mitarbeiter_name?: string | null;
  mitarbeiter_aktiv?: boolean | null;
  mitarbeiter_austrittsdatum?: string | null;
  typ: ApplicationType;
  von_datum: string;
  bis_datum: string;
  dauer_stunden?: number;
  grund?: string;
  status: ApplicationStatus;
  genehmigt_von?: string;
  genehmigt_am?: string;
  ablehnungsgrund?: string;
  storniert_von?: string | null;
  storniert_am?: string | null;
  storno_grund?: string | null;
  gegenvorschlag_von_datum?: string | null;
  gegenvorschlag_bis_datum?: string | null;
  gegenvorschlag_typ?: ApplicationType | null;
  gegenvorschlag_grund?: string | null;
  gegenvorschlag_von?: string | null;
  gegenvorschlag_am?: string | null;
  created_at: string;
}

export interface AntragKollisionItem {
  user_id: string;
  name: string;
  typ: string;
  von_datum: string;
  bis_datum: string;
  ist_vertreter: boolean;
}

export interface AntragPruefKontext {
  antrag_id: string;
  mitarbeiter_id: string;
  mitarbeiter_name: string;
  mitarbeiter_aktiv: boolean;
  eintrittsdatum?: string | null;
  austrittsdatum?: string | null;
  ausgeschieden: boolean;
  beschaeftigungsstatus: 'aktiv' | 'austritt_geplant' | 'ausgeschieden' | 'inaktiv' | string;
  antrag_nach_austritt: boolean;
  urlaubskonto_vorhanden: boolean;
  jahr: number;
  jahresanspruch_tage?: number | null;
  verbraucht_tage?: number | null;
  resturlaub_tage?: number | null;
  beantragte_arbeitstage: number;
  geschaetzte_stunden: number;
  resturlaub_nach_genehmigung?: number | null;
  resturlaub_ueberschritten: boolean;
  // Seit #217: eigene Abwesenheit bucht diese Tage bereits, Genehmigung → 409.
  genehmigung_geblockt?: boolean;
  // Seit #116: ohne Beschäftigung (inaktiv, ausgeschieden, Zeitraum außerhalb) verweigert das
  // Backend Anlage und Genehmigung mit 409 – hier steht derselbe Satz, null wenn nichts sperrt.
  beschaeftigungs_sperre_grund?: string | null;
  kollisionen: AntragKollisionItem[];
  warnungen: string[];
}

// GET /antraege liefert List[AntragResponse] (plain Array)
export type AntragListResponse = AntragResponse[];

export interface ApproveAntragRequest {
  status: 'genehmigt' | 'abgelehnt';
  ablehnungsgrund?: string;
}

export interface AntragGegenvorschlagRequest {
  von_datum: string;
  bis_datum: string;
  typ: ApplicationType;
  grund: string;
}

export interface GegenvorschlagAblehnenRequest {
  grund: string;
}

export interface VorschauTageParams {
  von_datum: string;
  bis_datum: string;
  typ?: ApplicationType;
  region?: string;
  mitarbeiter_id?: string;
}

export interface VorschauTageFeiertag {
  datum: string;
  bezeichnung: string;
  halber_tag?: boolean;
}

export interface VorschauTageResponse {
  von_datum: string;
  bis_datum: string;
  typ?: ApplicationType;
  region?: string | null;
  arbeitstage?: number;
  arbeitstage_netto?: number;
  kalendertage?: number;
  kalender_tage?: number;
  feiertage_anzahl?: number;
  feiertage_im_zeitraum?: VorschauTageFeiertag[];
  abzug_tage?: number;
  betriebsferien_tage?: number;
  geschaetzte_stunden?: number;
  zeitmodell_name?: string | null;
  wochen_arbeitstage?: number | number[] | null;
  wochenenden_anzahl?: number;
}
