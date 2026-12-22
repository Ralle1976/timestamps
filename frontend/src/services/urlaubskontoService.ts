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
  /** Stand des Mitarbeiter-Stammsatzes; false = ausgeschieden, null = kein Stammsatz (#125). */
  mitarbeiter_aktiv?: boolean | null;
  vertreter_id: string | null;
  /** Name und Stand des Vertreter-Stammsatzes; beides null ohne Stammsatz im Mandanten (#222). */
  vertreter_name?: string | null;
  vertreter_aktiv?: boolean | null;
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

/**
 * Nur der Stand eines Urlaubskontos, ohne Stammsatz (#108): das eigene immer,
 * ein fremdes für Lohn, Admin und Prüfer innerhalb ihres Bereichs. Ohne Konto 404.
 */
export async function getKontoStand(userId: string, jahr: number): Promise<KontoStand> {
  const response = await apiClient.get<KontoStand>('/urlaubskonten/stand', {
    params: { user_id: userId, jahr },
  });
  return response.data;
}

export async function getKollisionen(von: string, bis: string): Promise<Kollision[]> {
  const response = await apiClient.get<Kollision[]>('/urlaubskonten/kollisionen', {
    params: { von, bis },
  });
  return response.data;
}

export interface KontoListeSeite {
  items: KontoMitStand[];
  total: number;
}

export async function getKontenSeite(params: {
  jahr: number;
  q?: string;
  limit?: number;
  offset?: number;
}): Promise<KontoListeSeite> {
  const response = await apiClient.get<KontoMitStand[]>('/urlaubskonten', {
    params: {
      jahr: params.jahr,
      q: params.q || undefined,
      limit: params.limit,
      offset: params.offset,
    },
  });
  const rawTotal = response.headers?.['x-total-count'];
  const parsedTotal = rawTotal !== undefined ? Number(rawTotal) : NaN;
  const items = Array.isArray(response.data) ? response.data : [];
  return {
    items,
    total: Number.isFinite(parsedTotal) ? parsedTotal : items.length,
  };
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
  total_zeilen?: number | null;
  limit?: number | null;
  offset?: number;
}

export async function getAbwesenheitsMatrix(params: {
  von: string;
  bis: string;
  kolonne_id?: string;
  q?: string;
  limit?: number;
  offset?: number;
}): Promise<AbwesenheitsMatrixDaten> {
  const response = await apiClient.get<AbwesenheitsMatrixDaten>('/urlaubskonten/matrix', {
    params: {
      von: params.von,
      bis: params.bis,
      kolonne_id: params.kolonne_id || undefined,
      q: params.q || undefined,
      limit: params.limit,
      offset: params.offset,
    },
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
