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
