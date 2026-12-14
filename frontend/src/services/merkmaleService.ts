/**
 * Merkmale Service (Wave 5)
 * Mandantenspezifische Custom-Attribute fuer Mitarbeiter & Auftraege (String/Boolean/Select).
 */

import apiClient from './api';

export type MerkmalZielTyp = 'mitarbeiter' | 'auftrag';
export type MerkmalDatentyp = 'text' | 'boolean' | 'select';
export type MerkmalSichtbarkeit = 'team' | 'backoffice' | 'admin_lohn';

export interface MerkmalDefinition {
  id: string;
  tenant_id: string;
  ziel_typ: MerkmalZielTyp;
  schluessel: string;
  bezeichnung: string;
  datentyp: MerkmalDatentyp;
  optionen?: string[] | null;
  ist_filterrelevant: boolean;
  vorne_anzeigen: boolean;
  sichtbarkeit: MerkmalSichtbarkeit;
  dsgvo_relevant: boolean;
  sortierung: number;
  is_active: boolean;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface MerkmalDefinitionCreate {
  ziel_typ: MerkmalZielTyp;
  bezeichnung: string;
  schluessel?: string;
  datentyp?: MerkmalDatentyp;
  optionen?: string[];
  ist_filterrelevant?: boolean;
  vorne_anzeigen?: boolean;
  sichtbarkeit?: MerkmalSichtbarkeit;
  dsgvo_relevant?: boolean;
  sortierung?: number;
}

export interface MerkmalDefinitionUpdate {
  bezeichnung?: string;
  datentyp?: MerkmalDatentyp;
  optionen?: string[] | null;
  ist_filterrelevant?: boolean;
  vorne_anzeigen?: boolean;
  sichtbarkeit?: MerkmalSichtbarkeit;
  dsgvo_relevant?: boolean;
  sortierung?: number;
  is_active?: boolean;
}

export interface MerkmalWert {
  id: string;
  definition_id: string;
  schluessel: string;
  bezeichnung: string;
  datentyp: MerkmalDatentyp;
  entitaet_typ: MerkmalZielTyp;
  entitaet_id: string;
  wert_text?: string | null;
  wert_bool?: boolean | null;
  wert: string | boolean | null;
  updated_at?: string | null;
}

export async function listMerkmalDefinitionen(params?: {
  ziel_typ?: MerkmalZielTyp;
  include_inactive?: boolean;
}): Promise<MerkmalDefinition[]> {
  const { data } = await apiClient.get<MerkmalDefinition[]>('/merkmale/definitionen', {
    params,
  });
  return data;
}

export async function createMerkmalDefinition(
  payload: MerkmalDefinitionCreate
): Promise<MerkmalDefinition> {
  const { data } = await apiClient.post<MerkmalDefinition>('/merkmale/definitionen', payload);
  return data;
}

export async function updateMerkmalDefinition(
  definitionId: string,
  payload: MerkmalDefinitionUpdate
): Promise<MerkmalDefinition> {
  const { data } = await apiClient.patch<MerkmalDefinition>(
    `/merkmale/definitionen/${definitionId}`,
    payload
  );
  return data;
}

export async function listMerkmalWerte(
  zielTyp: MerkmalZielTyp,
  entitaetId?: string
): Promise<MerkmalWert[]> {
  const { data } = await apiClient.get<MerkmalWert[]>(`/merkmale/werte/${zielTyp}`, {
    params: entitaetId ? { entitaet_id: entitaetId } : undefined,
  });
  return data;
}

export async function upsertMerkmalWerte(
  zielTyp: MerkmalZielTyp,
  entitaetId: string,
  werte: Record<string, string | boolean | null>
): Promise<MerkmalWert[]> {
  const { data } = await apiClient.put<MerkmalWert[]>(
    `/merkmale/werte/${zielTyp}/${entitaetId}`,
    { werte }
  );
  return data;
}
