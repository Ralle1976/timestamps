/**
 * Antrag Service
 * API calls for leave requests — Pfade gemäß routers/antraege.py.
 *
 * krank = Anzeige (§5 EFZG): Krankmeldungen werden direkt mit Status
 * 'angezeigt' angelegt; approve/withdraw liefern dafür 409.
 */

import apiClient from './api';
import type {
  CreateAntragRequest,
  AntragPruefKontext,
  AntragResponse,
  ApproveAntragRequest,
  AntragGegenvorschlagRequest,
  ApplicationStatus,
  VorschauTageParams,
  VorschauTageResponse,
} from '../types';

/**
 * Create a leave request / sick report
 */
export async function createAntrag(data: CreateAntragRequest): Promise<AntragResponse> {
  const response = await apiClient.post<AntragResponse>('/antraege', data);
  return response.data;
}

/**
 * List own leave requests (optional status filter)
 */
export async function getAntraege(
  statusFilterOrOpts?: ApplicationStatus | { statusFilter?: ApplicationStatus; alle?: boolean },
  signal?: AbortSignal
): Promise<AntragResponse[]> {
  const opts =
    typeof statusFilterOrOpts === 'string'
      ? { statusFilter: statusFilterOrOpts }
      : (statusFilterOrOpts ?? {});
  const params: Record<string, string | boolean> = {};
  if (opts.statusFilter) params.status_filter = opts.statusFilter;
  if (opts.alle) params.alle = true;
  const response = await apiClient.get<AntragResponse[]>('/antraege', {
    params: Object.keys(params).length > 0 ? params : undefined,
    signal,
  });
  return response.data;
}

/**
 * Get a single leave request (own only — fremde Anträge liefern 404)
 */
export async function getAntrag(id: string): Promise<AntragResponse> {
  const response = await apiClient.get<AntragResponse>(`/antraege/${id}`);
  return response.data;
}

/**
 * Get approval context (leave balance, employment status/exit, collisions) for a request
 */
export async function getAntragKontext(
  id: string,
  signal?: AbortSignal
): Promise<AntragPruefKontext> {
  const response = await apiClient.get<AntragPruefKontext>(`/antraege/${id}/kontext`, { signal });
  return response.data;
}

/**
 * Approve or reject an open request (admin/kolonnenführer).
 * Bei Ablehnung ist ablehnungsgrund Pflicht (sonst 422).
 */
export async function approveAntrag(
  id: string,
  data: ApproveAntragRequest
): Promise<AntragResponse> {
  const response = await apiClient.patch<AntragResponse>(`/antraege/${id}/approve`, data);
  return response.data;
}

/**
 * Withdraw an own open request (owner only, nicht für krank — 409)
 */
export async function withdrawAntrag(id: string): Promise<AntragResponse> {
  const response = await apiClient.patch<AntragResponse>(`/antraege/${id}/withdraw`);
  return response.data;
}

/**
 * Cancel/revoke an approved leave request (owner or admin, mandatory reason >= 5 chars, GoBD)
 */
export async function storniereAntrag(id: string, grund: string): Promise<AntragResponse> {
  const response = await apiClient.patch<AntragResponse>(`/antraege/${id}/stornieren`, { grund });
  return response.data;
}

/**
 * Live working days, holidays & time-model preview
 */
export async function getAntragVorschauTage(
  params: VorschauTageParams,
  signal?: AbortSignal
): Promise<VorschauTageResponse> {
  const response = await apiClient.get<VorschauTageResponse>('/antraege/vorschau-tage', {
    params: {
      von_datum: params.von_datum,
      bis_datum: params.bis_datum,
      ...(params.typ ? { typ: params.typ } : {}),
      ...(params.region ? { region: params.region } : {}),
      ...(params.mitarbeiter_id ? { mitarbeiter_id: params.mitarbeiter_id } : {}),
    },
    signal,
  });
  return response.data;
}

/**
 * Send counter-proposal for an open request (admin / kolonnenführer)
 */
export async function proposeAntragGegenvorschlag(
  id: string,
  data: AntragGegenvorschlagRequest
): Promise<AntragResponse> {
  const response = await apiClient.post<AntragResponse>(`/antraege/${id}/gegenvorschlag`, data);
  return response.data;
}

/**
 * Employee accepts employer counter-proposal
 */
export async function acceptAntragGegenvorschlag(id: string): Promise<AntragResponse> {
  const response = await apiClient.post<AntragResponse>(
    `/antraege/${id}/gegenvorschlag-annehmen`
  );
  return response.data;
}

/**
 * Employee rejects employer counter-proposal (grund required)
 */
export async function rejectAntragGegenvorschlag(
  id: string,
  grund: string
): Promise<AntragResponse> {
  const response = await apiClient.post<AntragResponse>(
    `/antraege/${id}/gegenvorschlag-ablehnen`,
    { grund }
  );
  return response.data;
}
