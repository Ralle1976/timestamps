/**
 * Urlaubskonto Service (MS 12)
 * Jahres-Urlaubskonten: eigener Stand, Team-Kollisionen, Admin-Verwaltung.
 * Pfade gemäß routers/urlaubskonten.py.
 */

import apiClient from './api';

export interface Urlaubskonto {
  id: string;
  tenant_id: string;
  user_id: string;
  mitarbeiter_name?: string | null;
  personalnummer?: string | null;
  vertreter_id: string | null;
  jahr: number;
  jahresanspruch_tage: number;
  uebertrag_tage: number;
  eintrittsdatum: string | null;
  austrittsdatum: string | null;
  verfallen_am: string;
  verreichte_tage_snapshot: number | null;
  notiz: string | null;
}

export interface KontoStand {
  jahr: number;
  jahresanspruch_tage: number;
  anspruch_anteilig_tage: number;
  uebertrag_tage: number;
  bewegungen_tage?: number;
  uebertrag_verfallen: boolean;
  verfallen_am: string;
  verbraucht_tage: number;
  verbleibend_tage: number;
  gesamtkontingent_tage: number;
}

export interface KontoMitStand {
  konto: Urlaubskonto;
  stand: KontoStand;
}

export interface Kollision {
  user_id: string;
  name: string;
  typ: string;
  von_datum: string;
  bis_datum: string;
  ist_vertreter: boolean;
}

export interface UrlaubskontoCreateData {
  user_id: string;
  jahr: number;
  jahresanspruch_tage: number;
  uebertrag_tage?: number;
  vertreter_id?: string | null;
  eintrittsdatum?: string | null;
  austrittsdatum?: string | null;
  verfallen_am?: string | null;
  notiz?: string | null;
}

export interface UrlaubskontoUpdateData {
  jahresanspruch_tage?: number;
  uebertrag_tage?: number;
  vertreter_id?: string | null;
  eintrittsdatum?: string | null;
  austrittsdatum?: string | null;
  verfallen_am?: string | null;
  notiz?: string | null;
}

export async function getMeinKonto(jahr?: number): Promise<KontoMitStand> {
  const response = await apiClient.get<KontoMitStand>('/urlaubskonten/me', {
    params: jahr ? { jahr } : undefined,
  });
  return response.data;
}

export async function getKollisionen(von: string, bis: string): Promise<Kollision[]> {
  const response = await apiClient.get<Kollision[]>('/urlaubskonten/kollisionen', {
    params: { von, bis },
  });
  return response.data;
}

export async function getKonten(jahr: number): Promise<KontoMitStand[]> {
  const response = await apiClient.get<KontoMitStand[]>('/urlaubskonten', {
    params: { jahr },
  });
  return response.data;
}

export async function createKonto(data: UrlaubskontoCreateData): Promise<KontoMitStand> {
  const response = await apiClient.post<KontoMitStand>('/urlaubskonten', data);
  return response.data;
}

export interface MatrixEintrag {
  id: string;
  typ: string;
  kuerzel: string;
  gruppe: string;
  label: string;
  lohn_wertung: string;
  bezahlt: boolean;
  status: string;
  von_datum: string;
  bis_datum: string;
  grund: string | null;
}

export interface MatrixZeile {
  user_id: string;
  name: string;
  personalnummer: string | null;
  kolonne_id: string | null;
  kolonne_name: string | null;
  urlaub_rest_tage: number | null;
  eintraege: MatrixEintrag[];
}

export interface MatrixKollision {
  datum: string;
  kolonne_name: string;
  anzahl: number;
  mitarbeiter_ids: string[];
  mitarbeiter_namen: string[];
  ist_vertreter_konflikt: boolean;
}

export interface AbwesenheitsMatrixDaten {
  von: string;
  bis: string;
  tage: string[];
  kolonnen: { id: string; name: string }[];
  betriebsferien: { von_datum: string; bis_datum: string; bezeichnung: string }[];
  feiertage: { datum: string; bezeichnung: string; halber_tag: boolean }[];
  kollisionen: MatrixKollision[];
  zeilen: MatrixZeile[];
}

export async function getAbwesenheitsMatrix(params: {
  von: string;
  bis: string;
  kolonne_id?: string;
}): Promise<AbwesenheitsMatrixDaten> {
  const response = await apiClient.get<AbwesenheitsMatrixDaten>('/urlaubskonten/matrix', {
    params,
  });
  return response.data;
}

export async function updateKonto(
  kontoId: string,
  data: UrlaubskontoUpdateData
): Promise<KontoMitStand> {
  const response = await apiClient.patch<KontoMitStand>(`/urlaubskonten/${kontoId}`, data);
  return response.data;
}
