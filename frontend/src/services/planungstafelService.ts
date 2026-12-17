/**
 * Planungstafel Service (MS 10 Leitstand)
 * API-Calls fuer Board, Einsaetze, Maschinen, Ansichten und die
 * Sammel-Zuweisung. Pfade gem. routers/planungstafel*.py.
 * Zweitmonitor und Monitor-Verwaltung liegen in planungstafelMonitorService.
 */
import apiClient from './api';

export type Slot = 'tag' | 'frueh' | 'spaet' | 'nacht';
export type EinsatzStatus = 'geplant' | 'bestaetigt' | 'abgesagt';
/** Haupt-Ressource einer Board-Zeile: Mitarbeiter, Fahrzeug oder Maschine. */
export type HauptRessourceTyp = 'mitarbeiter' | 'fahrzeug' | 'maschine';

export interface EinsatzOut {
  id: string;
  datum: string;
  slot: Slot;
  start_zeit: string | null;
  end_zeit: string | null;
  status: EinsatzStatus;
  notiz: string | null;
  mitarbeiter_id: string | null;
  /** Haupt-Ressource, wenn kein Mitarbeiter gesetzt ist (genau einer von beiden). */
  ressource_id: string | null;
  ressource_name: string | null;
  auftrag_id: string | null;
  kolonne_id: string | null;
  maschine_id: string | null;
  auftrag_name: string | null;
  maschine_name: string | null;
}

export interface AbwesenheitOut {
  von_datum: string;
  bis_datum: string;
  typ: string;
  typ_label: string;
  /** false: nur angezeigt (beantragt) — blockiert das Planen nicht. */
  genehmigt?: boolean;
}

export interface KonfliktOut {
  typ: 'doppelbelegung' | 'abwesenheit' | 'maschinenkonflikt' | 'auftrag_inaktiv' | 'ruhezeit' | 'wegezeit';
  mitarbeiter_id: string | null;
  datum: string;
  slot: string;
  text: string;
  /** false = nur Hinweis (z. B. Wegezeit); fehlt bei älteren Antworten und heißt dann hart. */
  hart?: boolean;
}

export interface ZeileOut {
  /** Identität der Zeile über alle Typen hinweg (Mitarbeiter- oder Ressource-ID). */
  zeile_id: string;
  ressource_typ: HauptRessourceTyp;
  mitarbeiter_id: string | null;
  kennzeichen: string | null;
  /** Nur bei Fahrzeugen gesetzt (z. B. Transportfahrzeug, Kipper). */
  kategorie: string | null;
  name: string;
  abteilung: string | null;
  kolonne_id: string | null;
  kolonne_name: string | null;
  qualifikation_id: string | null;
  qualifikation_name: string | null;
  soll_stunden?: number;
  plan_stunden?: number;
  /** Soll-Stunden je Kalendertag (Sollzeit-Kaskade); bei Ressourcen leer. */
  soll_pro_tag?: Record<string, number>;
  /** Einsätze am Tag vor `von` — nur für Ruhezeit/Wegezeit, nicht zur Anzeige. */
  vortag_einsaetze?: EinsatzOut[];
  abwesenheiten: AbwesenheitOut[];
  einsaetze: EinsatzOut[];
  konflikte: KonfliktOut[];
}

/** Offener oder laufender Auftrag im Auftrags-Dock (Planer 2.0). */
export interface AuftragDockOut {
  id: string;
  nummer: string | null;
  name: string;
  ort: string | null;
  kunde: string | null;
  status: string;
  intern: boolean;
  start_datum: string | null;
  ende_datum: string | null;
  soll_stunden: number | null;
  ist_stunden: number;
  plan_stunden: number;
  rest_stunden: number | null;
  /** Aus den Einsätzen abgeleitet: "bisher eingeplant", keine Soll-Vorgabe. */
  qualifikationen: string[];
  geraete: string[];
  mitarbeiter_zaehler: number;
}

export interface Option {
  id: string;
  name: string;
  nummer?: string | null;
  status?: string;
}

export interface BoardOptionen {
  abteilungen: string[];
  /** `mitglieder_zaehler`: alle aktiven Mitglieder — auch die hinter dem Tafel-Filter. */
  kolonnen: (Option & { mitglieder_zaehler?: number })[];
  auftraege: Option[];
  maschinen: Option[];
  qualifikationen: Option[];
}

export interface BoardResponse {
  von: string;
  bis: string;
  feiertage?: Record<string, string>;
  optionen: BoardOptionen;
  /** Nur Mitarbeiter-Zeilen. */
  zeilen: ZeileOut[];
  /** Fahrzeug- und Maschinen-Zeilen (Haupt-Ressourcen ohne Mitarbeiter). */
  ressourcen_zeilen: ZeileOut[];
  auftrags_dock?: AuftragDockOut[];
}

export interface BoardFilter {
  abteilung?: string;
  kolonne_id?: string;
  qualifikation_id?: string;
  maschine_id?: string;
  auftrag_id?: string;
  status?: string;
  nur_konflikte?: boolean;
}

/** Ziel einer Sammel-Zuweisung: genau eine der drei IDs ist gesetzt. */
export interface ZuweisungZiel {
  mitarbeiter_id?: string | null;
  ressource_id?: string | null;
  kolonne_id?: string | null;
}

export interface ZuweisungRequest {
  von: string;
  bis: string;
  slot: Slot;
  auftrag_id: string;
  maschine_id?: string | null;
  /** 0 = Montag … 6 = Sonntag; leer = alle Tage. */
  wochentage?: number[];
  ziele: ZuweisungZiel[];
  /** Notiz an jedem Einsatz der Zuweisung (z. B. Projektphase). */
  notiz?: string;
}

export interface ZuweisungResponse {
  erstellt: number;
  uebersprungen: { name: string; grund: string; datum: string }[];
  konflikte: { typ: KonfliktOut['typ']; text: string; hart: boolean; datum: string; slot: string }[];
}

/** Sammel-Zuweisung: ein Einsatz je Ziel und Tag, atomar validiert. */
export async function zuweisen(data: ZuweisungRequest): Promise<ZuweisungResponse> {
  const response = await apiClient.post<ZuweisungResponse>('/planungstafel/zuweisung', data);
  return response.data;
}

export async function getBoard(
  von: string, bis: string, filter: BoardFilter = {},
): Promise<BoardResponse> {
  const params: Record<string, string | boolean> = { von, bis };
  for (const [k, v] of Object.entries(filter)) {
    if (v !== undefined && v !== null && v !== '') params[k] = v;
  }
  const response = await apiClient.get<BoardResponse>('/planungstafel/board', { params });
  return response.data;
}

export interface EinsatzPayload {
  /** Genau eines von mitarbeiter_id / ressource_id ist gesetzt (Haupt-Ressource). */
  mitarbeiter_id: string | null;
  ressource_id?: string | null;
  datum: string;
  slot: Slot;
  status: EinsatzStatus;
  auftrag_id?: string | null;
  kolonne_id?: string | null;
  maschine_id?: string | null;
  start_zeit?: string | null;
  end_zeit?: string | null;
  notiz?: string | null;
}

export async function createEinsatz(data: EinsatzPayload): Promise<EinsatzOut> {
  const response = await apiClient.post<EinsatzOut>('/planungstafel/einsaetze', data);
  return response.data;
}

export async function updateEinsatz(id: string, data: EinsatzPayload): Promise<EinsatzOut> {
  const response = await apiClient.put<EinsatzOut>(`/planungstafel/einsaetze/${id}`, data);
  return response.data;
}

export async function stornoEinsatz(id: string): Promise<void> {
  await apiClient.post(`/planungstafel/einsaetze/${id}/storno`);
}

/** Macht Entwürfe (geplant) zu bestätigten Einsätzen — alles oder nichts. */
export async function einsaetzeBestaetigen(ids: string[]): Promise<number> {
  const response = await apiClient.post<{ bestaetigt: number }>('/planungstafel/einsaetze/bestaetigen', { ids });
  return response.data.bestaetigt;
}

export async function listMaschinen(): Promise<Option[]> {
  const response = await apiClient.get<Option[]>('/planungstafel/maschinen');
  return response.data;
}

export async function createMaschine(data: {
  name: string; nummer?: string | null; standort?: string | null;
}): Promise<Option> {
  const response = await apiClient.post<Option>('/planungstafel/maschinen', data);
  return response.data;
}

/** Anlage-Ergebnis von POST /planungstafel/ressourcen (Fahrzeug/Maschine). */
export interface PlanerRessourceOut {
  id: string;
  typ: 'fahrzeug' | 'maschine';
  name: string;
  kennzeichen: string | null;
  kategorie: string | null;
}

export async function createPlanerRessource(data: {
  typ: 'fahrzeug' | 'maschine';
  name: string;
  kennzeichen?: string | null;
  kategorie?: string | null;
}): Promise<PlanerRessourceOut> {
  const response = await apiClient.post<PlanerRessourceOut>('/planungstafel/ressourcen', data);
  return response.data;
}

export interface Ansicht {
  id: string;
  name: string;
  konfig: Record<string, unknown> | null;
}

export async function listAnsichten(): Promise<Ansicht[]> {
  const response = await apiClient.get<Ansicht[]>('/planungstafel/ansichten');
  return response.data;
}

export async function createAnsicht(name: string, konfig: Record<string, unknown>): Promise<Ansicht> {
  const response = await apiClient.post<Ansicht>('/planungstafel/ansichten', { name, konfig });
  return response.data;
}

export async function updateAnsicht(id: string, name: string, konfig: Record<string, unknown>): Promise<Ansicht> {
  const response = await apiClient.put<Ansicht>(`/planungstafel/ansichten/${id}`, { name, konfig });
  return response.data;
}

export async function deleteAnsicht(id: string): Promise<void> {
  await apiClient.delete(`/planungstafel/ansichten/${id}`);
}

export * from './planungstafelMonitorService';
export * from './planungstafelAssistentService';
