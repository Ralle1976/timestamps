/**
 * Schichtplan Service (MS 8 Mehrschicht-Engine)
 * API calls für Plan-Grid, Zuordnungen (mit Guards), Tausch und §3b-Zuschläge.
 * Pfade gemäß routers/schichtplan.py.
 */

import apiClient from './api';

export interface SchichtDefinition {
  id: string;
  code: string;
  name: string;
  schichtart: 'frueh' | 'spaet' | 'nacht' | 'wochenende';
  start_zeit: string;
  ende_zeit: string;
  uebergabe_min: number;
  kurzpausen_bezahlt_min: number;
  kurzpausen_unbezahlt_min: number;
  mindestbesetzung: number;
  pflicht_qualifikation: string | null;
  ist_wechselschicht: boolean;
  ist_aktiv: boolean;
}

export interface SchichtZyklus {
  id: string;
  name: string;
  muster: string;
  zyklus_laenge: number;
  zyklus_startdatum: string;
  ist_aktiv: boolean;
}

export interface SchichtGruppe {
  id: string;
  name: string;
  zyklus_id: string;
  gruppen_offset: number;
  kolonne_id: string | null;
  ist_aktiv: boolean;
}

export interface GuardErgebnis {
  ebene: 'ok' | 'warnung' | 'hard';
  regel: string;
  text: string;
}

export interface SchichtZuordnung {
  id: string;
  user_id: string;
  datum: string;
  schicht_definition_id: string | null;
  typ: 'manuell' | 'tausch' | 'ausnahme';
  grund: string | null;
  tausch_partner: string | null;
  is_storniert: boolean;
  guards: GuardErgebnis[];
}

export interface PlanZelle {
  datum: string;
  gruppe: string;
  code: string | null;
  quelle: string;
}

export interface PlanTag {
  datum: string;
  zellen: PlanZelle[];
}

export interface PlanBlocker {
  zyklus_id: string | null;
  name: string;
  fehler_code: string;
  hinweis: string;
}

export interface PlanResponse {
  von: string;
  bis: string;
  beginntag_prinzip: string;
  status?: string;
  blocker?: PlanBlocker[];
  tage: PlanTag[];
  definitionen: SchichtDefinition[];
  zuordnungen: SchichtZuordnung[];
}

export interface MusterSegment {
  anzahl: number;
  token: string;
}

export interface VorschauTag {
  datum: string;
  wochentag: string;
  code: string;
  von: string | null;
  bis: string | null;
  netto_stunden: number;
}

export interface ValidierungsBefund {
  code: string;
  stufe: 'fehler' | 'warnung' | 'hinweis' | string;
  feld: string;
  position?: number | null;
  wert?: string | null;
  hinweis: string;
  beispiel?: string | null;
}

export interface ZyklusValidierenResponse {
  status: 'ok' | 'warnung' | 'fehler' | string;
  normalisiert: string | null;
  laenge: number;
  segmente: MusterSegment[];
  vorschau: VorschauTag[];
  befunde: ValidierungsBefund[];
}

export interface ZuschlagZeile {
  tag: string;
  user_id: string;
  code: string | null;
  netto_stunden: number;
  nacht_stunden: number;
  sonntag_stunden: number;
  feiertag_stunden: number;
  samstag_stunden: number;
  vorfeiertag_stunden: number;
  wechselschicht_stunden: number;
  kumuliert: boolean;
  kaskade_modus: string;
}

export interface ZuschlagResponse {
  von: string;
  bis: string;
  kaskade_modus: string;
  zeilen: ZuschlagZeile[];
}

export interface GuardDetailResponse {
  meldung: string;
  guards: GuardErgebnis[];
}

export async function getPlan(von: string, bis: string): Promise<PlanResponse> {
  const response = await apiClient.get<PlanResponse>('/schichtplan/plan', {
    params: { von, bis },
  });
  return response.data;
}

export async function getDefinitionen(): Promise<SchichtDefinition[]> {
  const response = await apiClient.get<SchichtDefinition[]>('/schichtplan/definitionen');
  return response.data;
}

export async function createDefinition(
  data: Omit<SchichtDefinition, 'id' | 'ist_aktiv'>
): Promise<SchichtDefinition> {
  const response = await apiClient.post<SchichtDefinition>('/schichtplan/definitionen', data);
  return response.data;
}

export async function getZyklen(): Promise<SchichtZyklus[]> {
  const response = await apiClient.get<SchichtZyklus[]>('/schichtplan/zyklen');
  return response.data;
}

export async function createZyklus(
  data: { name: string; muster: string; zyklus_startdatum: string }
): Promise<SchichtZyklus> {
  const response = await apiClient.post<SchichtZyklus>('/schichtplan/zyklen', data);
  return response.data;
}

export async function validiereZyklus(data: {
  muster: string;
  zyklus_startdatum: string;
  gruppen_offset?: number;
  vorschau_tage?: number;
}): Promise<ZyklusValidierenResponse> {
  const response = await apiClient.post<ZyklusValidierenResponse>(
    '/schichtplan/zyklen/validieren',
    data
  );
  return response.data;
}

export async function getGruppen(): Promise<SchichtGruppe[]> {
  const response = await apiClient.get<SchichtGruppe[]>('/schichtplan/gruppen');
  return response.data;
}

export async function createGruppe(
  data: { name: string; zyklus_id: string; gruppen_offset: number; kolonne_id: string | null }
): Promise<SchichtGruppe> {
  const response = await apiClient.post<SchichtGruppe>('/schichtplan/gruppen', data);
  return response.data;
}

export async function createZuordnung(
  data: {
    user_id: string;
    datum: string;
    schicht_definition_id: string | null;
    typ: 'manuell' | 'tausch' | 'ausnahme';
    grund?: string | null;
    tausch_partner?: string | null;
    force?: boolean;
  }
): Promise<SchichtZuordnung> {
  const response = await apiClient.post<SchichtZuordnung>('/schichtplan/zuordnungen', data);
  return response.data;
}

export async function tauscheZuordnung(
  data: { zuordnung_id: string; neuer_user_id: string; grund?: string | null; force?: boolean }
): Promise<SchichtZuordnung> {
  const response = await apiClient.post<SchichtZuordnung>('/schichtplan/tausche', data);
  return response.data;
}

export async function getZuschlaege(von: string, bis: string): Promise<ZuschlagResponse> {
  const response = await apiClient.get<ZuschlagResponse>('/schichtplan/zuschlaege', {
    params: { von, bis },
  });
  return response.data;
}
