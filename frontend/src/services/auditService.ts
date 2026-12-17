/**
 * Audit-Service (MS3)
 * Contract: /audit/health, /audit/verify-integrity, /audit/manual-check,
 * /audit/chain und /audit/objekt/{typ}/{id}. Alle Endpunkte sind
 * Mandanten-Admin (require_admin bzw. require_tenant_admin).
 */

import apiClient from './api';
import type {
  AuditBereich,
  AuditChainEintrag,
  AuditHealth,
  BereichsHistorie,
  IntegrityReport,
  ObjektHistorie,
} from '../types';

export async function getAuditHealth(): Promise<AuditHealth> {
  const response = await apiClient.get<AuditHealth>('/audit/health');
  return response.data;
}

export async function verifyIntegrity(): Promise<IntegrityReport> {
  const response = await apiClient.get<IntegrityReport>('/audit/verify-integrity');
  return response.data;
}

export async function runManualCheck(): Promise<Record<string, unknown>> {
  const response = await apiClient.post('/audit/manual-check');
  return response.data;
}

export async function getAuditChain(limit = 100, offset = 0): Promise<AuditChainEintrag[]> {
  const response = await apiClient.get<AuditChainEintrag[]>('/audit/chain', {
    params: { limit, offset },
  });
  return response.data;
}

export async function getObjektHistorie(
  entitaetTyp: string,
  entitaetId: string,
  limit = 100
): Promise<ObjektHistorie> {
  const response = await apiClient.get<ObjektHistorie>(
    `/audit/objekt/${encodeURIComponent(entitaetTyp)}/${encodeURIComponent(entitaetId)}`,
    { params: { limit } }
  );
  return response.data;
}

export async function getBereichsHistorie(
  bereich: AuditBereich,
  limit = 30
): Promise<BereichsHistorie> {
  const response = await apiClient.get<BereichsHistorie>(
    `/audit/bereich/${encodeURIComponent(bereich)}`,
    { params: { limit } }
  );
  return response.data;
}

export interface AuditSucheEintrag {
  quelle: string;
  id: string;
  sequence_number?: number | null;
  zeitpunkt: string;
  entitaet_typ: string;
  entitaet_id: string;
  aktion: string;
  user_id?: string | null;
  user_name?: string | null;
  grund?: string | null;
  alt_wert?: Record<string, unknown> | null;
  neuer_wert?: Record<string, unknown> | null;
  changed_fields: string[];
}

export interface AuditSucheAntwort {
  gesamt: number;
  von?: string | null;
  bis?: string | null;
  items: AuditSucheEintrag[];
}

export async function sucheAuditEintraege(params: {
  von?: string;
  bis?: string;
  entitaet_typ?: string;
  aktion?: string;
  user_id?: string;
  q?: string;
  limit?: number;
}): Promise<AuditSucheAntwort> {
  const response = await apiClient.get<AuditSucheAntwort>('/audit/suche', { params });
  return response.data;
}

export interface VerfahrensdokumentationDto {
  dokument_typ: string;
  generiert_am_utc: string;
  keine_rechtsberatung: string;
  mandant: {
    id: string;
    name: string;
    slug: string;
    branche_preset: string;
    aktive_mitarbeiter_nach_rolle: Record<string, number>;
  };
  revisionssicherheit_gobd: {
    prinzip: string;
    hash_kette: string;
    export_formate: string[];
    audit_integritaet_live: {
      status: string;
      total_entries: number;
      valid_entries: number;
      invalid_entries: number;
      integrity_percentage: number | null;
    };
    korrektur_frist_tage: number;
  };
  arbeitszeit_und_compliance: {
    arbzg_auswertungszeitzone: string;
    beginntag_prinzip: string;
    rundungsregel: string;
    pausen_automatik: {
      aktiv: boolean;
      dauer_minuten: number;
      platzierung: string;
      rechtsprechung_hinweis: string;
    };
  };
  offene_klaerungspunkte: string[];
  open_source_mitarbeit: {
    projekt_url: string;
    hinweis: string;
  };
}

export async function getVerfahrensdokumentation(): Promise<VerfahrensdokumentationDto> {
  const response = await apiClient.get<VerfahrensdokumentationDto>('/audit/verfahrensdokumentation', {
    params: { format: 'json' },
  });
  return response.data;
}

export async function downloadVerfahrensdokumentationMd(): Promise<{ blob: Blob; filename: string }> {
  const response = await apiClient.get<Blob>('/audit/verfahrensdokumentation', {
    params: { format: 'markdown' },
    responseType: 'blob',
  });
  const cd = String(response.headers['content-disposition'] ?? '');
  const match = cd.match(/filename="?([^"]+)"?/i);
  return {
    blob: response.data,
    filename: match?.[1] ?? 'GoBD_Verfahrensdokumentation.md',
  };
}

export interface ForensikAnomalie {
  code: string;
  grad: 'hoch' | 'mittel' | 'niedrig';
  text: string;
}

export interface ForensikEreignis {
  id: string;
  typ: 'stempel' | 'storno' | 'korrektur' | 'entscheidung' | 'satz' | 'zeitmodell' | 'stammdaten' | 'vier_augen' | 'konto' | 'aenderung' | 'abschluss';
  zeitpunkt: string;
  titel: string;
  mitarbeiter_id?: string | null;
  mitarbeiter_name?: string | null;
  akteur_id?: string | null;
  akteur_name?: string | null;
  wirksam_ab?: string | null;
  details: Record<string, string>;
  anomalien: ForensikAnomalie[];
}

export interface ForensikAntwort {
  von: string;
  bis: string;
  ereignisse: ForensikEreignis[];
  gesamt: number;
  limit_erreicht: boolean;
  anzahl_nach_typ: Record<string, number>;
  anzahl_nach_anomalie: Record<string, number>;
  schwellen: Record<string, number>;
}

export async function getForensikZeitachse(params: {
  von?: string;
  bis?: string;
  mitarbeiter_id?: string;
  typen?: string;
  nur_anomalien?: boolean;
  limit?: number;
}): Promise<ForensikAntwort> {
  const response = await apiClient.get<ForensikAntwort>('/audit/forensik', { params });
  return response.data;
}
