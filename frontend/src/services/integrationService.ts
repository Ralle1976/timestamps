/**
 * Integrations-Service (MS 5)
 * Lohn-Exporte mit Festschreibung und der Auftrags-Import-Assistent.
 * Dateinamen kommen aus Content-Disposition (kein Client-Raten).
 */

import { apiClient } from './api';
import { parseContentDisposition, triggerBlobDownload } from './analyticsService';
import type {
  ApiKeyCreateRequest,
  ApiKeyCreateResponse,
  ApiKeySummary,
  ExportBatchKurz,
  ExportProfilInfo,
  ImportErgebnis,
  ImportVorschau,
  LohnExportAnfrage,
  LohnExportLauf,
  LohnExportVorschau,
  MappingRegel,
} from '../types/integration';

export async function fetchLohnProfile(): Promise<ExportProfilInfo[]> {
  const { data } = await apiClient.get<{ profile: ExportProfilInfo[] }>(
    '/lohn-export/profile'
  );
  return data.profile;
}

export async function ladeVorschau(
  anfrage: LohnExportAnfrage
): Promise<LohnExportVorschau> {
  const { data } = await apiClient.post<LohnExportVorschau>(
    '/lohn-export/vorschau',
    anfrage,
    { timeout: 60000 }
  );
  return data;
}

export async function starteLauf(anfrage: LohnExportAnfrage): Promise<LohnExportLauf> {
  const { data } = await apiClient.post<LohnExportLauf>('/lohn-export/laeufe', anfrage, {
    timeout: 60000,
  });
  return data;
}

export async function fetchLaeufe(limit = 20): Promise<ExportBatchKurz[]> {
  const { data } = await apiClient.get<ExportBatchKurz[]>('/lohn-export/laeufe', {
    params: { limit },
  });
  return data;
}

export async function ladeLaufDatei(batchId: string): Promise<string> {
  const response = await apiClient.get(`/lohn-export/laeufe/${batchId}/datei`, {
    responseType: 'blob',
    timeout: 60000,
  });
  const header = response.headers?.['content-disposition'] as string | undefined;
  const filename = parseContentDisposition(header) ?? `TimeStamps_Export_${batchId}.dat`;
  triggerBlobDownload(response.data as Blob, filename);
  return filename;
}

export async function ladeStandardIni(batchId: string): Promise<string> {
  const response = await apiClient.get(`/lohn-export/laeufe/${batchId}/standard-ini`, {
    responseType: 'blob',
  });
  triggerBlobDownload(response.data as Blob, 'Standard.ini');
  return 'Standard.ini';
}

export async function fetchMappings(): Promise<{
  mandant: MappingRegel[];
  standard: MappingRegel[];
}> {
  const { data } = await apiClient.get('/lohn-export/mappings');
  return data;
}

export async function speichereMappings(regeln: MappingRegel[]): Promise<number> {
  const { data } = await apiClient.put<{ ok: boolean; regeln: number }>(
    '/lohn-export/mappings',
    { regeln }
  );
  return data.regeln;
}

export async function ladeImportVorschau(datei: File): Promise<ImportVorschau> {
  const formular = new FormData();
  formular.append('datei', datei);
  const { data } = await apiClient.post<ImportVorschau>(
    '/integrations/orders/import/vorschau',
    formular,
    { headers: { 'Content-Type': 'multipart/form-data' }, timeout: 60000 }
  );
  return data;
}

export async function importiereAuftraege(datei: File): Promise<ImportErgebnis> {
  const formular = new FormData();
  formular.append('datei', datei);
  const { data } = await apiClient.post<ImportErgebnis>(
    '/integrations/orders/import',
    formular,
    { headers: { 'Content-Type': 'multipart/form-data' }, timeout: 60000 }
  );
  return data;
}

export async function ladeImportVorlage(): Promise<string> {
  const response = await apiClient.get('/integrations/orders/import/vorlage', {
    responseType: 'blob',
  });
  const header = response.headers?.['content-disposition'] as string | undefined;
  const filename =
    parseContentDisposition(header) ?? 'TimeStamps_Auftraege_Vorlage.csv';
  triggerBlobDownload(response.data as Blob, filename);
  return filename;
}

// ===== REST-API Schluessel (Wave 5: X-API-Key Verwaltung) =====

export async function getApiKeys(): Promise<ApiKeySummary[]> {
  const { data } = await apiClient.get<ApiKeySummary[]>('/integrations/api-keys');
  return data;
}

export async function createApiKey(payload: ApiKeyCreateRequest): Promise<ApiKeyCreateResponse> {
  const { data } = await apiClient.post<ApiKeyCreateResponse>('/integrations/api-keys', payload);
  return data;
}

export async function revokeApiKey(tokenId: string): Promise<void> {
  await apiClient.delete(`/integrations/api-keys/${tokenId}`);
}
