/**
 * Auftrags-Bauakte Service (§ 5.4) — Stream, Upload, Foto-Annotation, DSGVO-Schwärzung & Lesebestätigung.
 */
import { apiClient } from './api';

export type BauakteSichtbarkeit = 'intern' | 'kundenrelevant';

export const STANDARD_BAUAKTE_ORDNER = [
  'Allgemein',
  'Pläne & Statik',
  'Aufmaß & Fotos',
  'Regie & Protokolle',
  'Abnahme',
] as const;

export interface Lesebestaetigung {
  user_id: string;
  name: string;
  zeitpunkt_utc: string;
}

export interface BauakteDokument {
  id: string;
  datei_typ: 'foto' | 'pdf';
  datei_name: string;
  mime_type: string;
  groesse_bytes: number;
  raw_sha256: string;
  preview_sha256?: string | null;
  hat_preview: boolean;
  enthaelt_schwaerzung: boolean;
  raw_gesperrt_fuer_rolle: boolean;
  sichtbarkeit: BauakteSichtbarkeit;
  ordner: string;
  annotation_json?: Record<string, unknown> | null;
  lesebestaetigungen: Lesebestaetigung[];
  uploaded_by_name: string;
  is_storniert?: boolean;
  storniert_am?: string | null;
  storniert_von_name?: string | null;
  storno_grund?: string | null;
  kann_stornieren?: boolean;
  kann_verschieben?: boolean;
  created_at_utc: string;
}

export interface BauakteEintrag {
  id: string;
  typ: 'nachricht' | 'foto' | 'pdf_dokument' | 'zeitnotiz' | 'regiebericht';
  sichtbarkeit: BauakteSichtbarkeit;
  titel?: string | null;
  inhalt_text: string;
  author_name: string;
  dokument?: BauakteDokument | null;
  is_storniert: boolean;
  storniert_am?: string | null;
  storniert_von_name?: string | null;
  storno_grund?: string | null;
  kann_stornieren?: boolean;
  created_at_utc: string;
}

export interface BauakteOrdnerStat {
  name: string;
  anzahl: number;
  fotos: number;
  pdfs: number;
  storniert_anzahl?: number;
}

export interface BauakteStornoRechte {
  rolle: string;
  ist_backoffice: boolean;
  darf_fremde_stornieren: boolean;
  darf_eigene_stornieren: boolean;
  beschreibung: string;
  hinweis_gobd: string;
}

export interface BauakteAuditEintrag {
  id: string;
  entity_type: string;
  entity_id: string;
  entity_label: string;
  action: string;
  actor_name: string;
  actor_role: string;
  reason?: string | null;
  changed_fields: string[];
  changed_at_utc: string;
}

export interface BauakteRegieberichtKurz {
  id: string;
  bericht_nummer: string;
  titel?: string | null;
  status: string;
  kunden_notiz?: string | null;
  unterschrift_zeitpunkt?: string | null;
  created_at?: string | null;
}

export interface BauakteAuftragInfo {
  id: string;
  name: string;
  nummer?: string | null;
  kunde?: string | null;
  adresse?: string | null;
  status: string;
  typ: string;
  start_datum?: string | null;
  ende_datum?: string | null;
  budget_stunden?: number | null;
  is_backoffice: boolean;
}

export interface BauakteUebersicht {
  auftrag: BauakteAuftragInfo;
  ordner_liste?: BauakteOrdnerStat[];
  storno_rechte?: BauakteStornoRechte;
  eintraege: BauakteEintrag[];
  dokumente: BauakteDokument[];
  regieberichte: BauakteRegieberichtKurz[];
  audit_verlauf?: BauakteAuditEintrag[];
}

export async function fetchBauakte(
  auftragId: string,
  options?: { includeStorniert?: boolean }
): Promise<BauakteUebersicht> {
  const { data } = await apiClient.get<BauakteUebersicht>(`/auftraege/${auftragId}/bauakte`, {
    params: options?.includeStorniert ? { include_storniert: true } : undefined,
  });
  return data;
}

export async function postBauakteNachricht(
  auftragId: string,
  payload: { inhalt_text: string; sichtbarkeit: BauakteSichtbarkeit; titel?: string }
): Promise<void> {
  await apiClient.post(`/auftraege/${auftragId}/bauakte/eintraege`, payload);
}

export async function stornoBauakteEintrag(
  auftragId: string,
  eintragId: string,
  grund: string
): Promise<void> {
  await apiClient.delete(`/auftraege/${auftragId}/bauakte/eintraege/${eintragId}`, {
    params: { grund },
  });
}

export async function uploadBauakteDokument(
  auftragId: string,
  file: File,
  sichtbarkeit: BauakteSichtbarkeit,
  titel?: string,
  ordner?: string
): Promise<{ dokument_id: string; ordner?: string }> {
  const form = new FormData();
  form.append('file', file);
  form.append('sichtbarkeit', sichtbarkeit);
  if (titel) form.append('titel', titel);
  if (ordner) form.append('ordner', ordner);
  const { data } = await apiClient.post<{ dokument_id: string; ordner?: string }>(
    `/auftraege/${auftragId}/bauakte/dokumente`,
    form,
    { headers: { 'Content-Type': 'multipart/form-data' }, timeout: 60000 }
  );
  return data;
}

export async function moveBauakteDokumentOrdner(
  auftragId: string,
  dokId: string,
  ordner: string
): Promise<{ dokument_id: string; ordner: string }> {
  const { data } = await apiClient.patch<{ dokument_id: string; ordner: string }>(
    `/auftraege/${auftragId}/bauakte/dokumente/${dokId}`,
    { ordner }
  );
  return data;
}

export async function stornoBauakteDokument(
  auftragId: string,
  dokId: string,
  grund: string
): Promise<void> {
  await apiClient.delete(`/auftraege/${auftragId}/bauakte/dokumente/${dokId}`, {
    params: { grund },
  });
}

export async function saveFotoAnnotation(
  auftragId: string,
  dokId: string,
  payload: {
    rendered_png_base64: string;
    annotation_json: Record<string, unknown>;
    enthaelt_schwaerzung: boolean;
  }
): Promise<void> {
  await apiClient.post(
    `/auftraege/${auftragId}/bauakte/dokumente/${dokId}/annotation`,
    payload,
    { timeout: 60000 }
  );
}

export async function confirmDokumentLesebestaetigung(
  auftragId: string,
  dokId: string
): Promise<Lesebestaetigung[]> {
  const { data } = await apiClient.post<{ lesebestaetigungen: Lesebestaetigung[] }>(
    `/auftraege/${auftragId}/bauakte/dokumente/${dokId}/lesebestaetigung`
  );
  return data.lesebestaetigungen;
}

export async function fetchDokumentBlob(
  auftragId: string,
  dokId: string,
  variant: 'file' | 'raw' = 'file'
): Promise<Blob> {
  const { data } = await apiClient.get(
    `/auftraege/${auftragId}/bauakte/dokumente/${dokId}/${variant}`,
    { responseType: 'blob', timeout: 60000 }
  );
  return data as Blob;
}
