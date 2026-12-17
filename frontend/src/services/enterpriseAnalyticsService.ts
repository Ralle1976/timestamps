/**
 * Enterprise Analytics Service (Contract-aligned mit feat/enterprise-analytics-be).
 * Kapselt Feldzeit-/Reise-Statistik, DSGVO-Konformitaetsaudit, Betriebsstatistik,
 * EFZG->42d-Ueberwachung sowie Mitarbeiter-Leistungsnachweis.
 */

import { apiClient, detailToMessage } from './api';
import { triggerBlobDownload } from './analyticsService';
import type { BmfAktualitaetZeitraum } from './bmfService';
import type { PortfolioExportQuery } from './analyticsService';

export type EnterpriseExportEndpoint =
  | '/analytics/arbeitsnachweis'
  | '/analytics/leistungsnachweis'
  | '/analytics/fehlzeiten'
  | '/analytics/feldzeit'
  | '/analytics/dsgvo-konformitaet'
  | '/analytics/betriebsstatistik';

export interface AuswaehlbarerMitarbeiter {
  user_id: string;
  name: string;
  personalnummer: string | null;
}

export interface FeldzeitMitarbeiterRow {
  user_id: string;
  name: string;
  personalnummer: string | null;
  baustellenzeit_stunden: number;
  fahrtzeit_bezahlt_minuten: number;
  fahrtzeit_bezahlt_stunden: number;
  fahrtzeit_unbezahlt_minuten: number;
  fahrtzeit_unbezahlt_stunden: number;
  fahrtzeit_offen_minuten: number;
  fahrtzeit_gesamt_minuten: number;
  fahrtzeit_gesamt_stunden: number;
  fahrtanteil_prozent: number;
  kilometer: number;
  vma_tage_8h: number;
  vma_tage_24h: number;
  vma_eur: number;
  uebernachtungen: number;
  uebernachtung_eur: number;
  dreimonatsfrist_warnungen_anzahl: number;
  gps_gruen: number;
  gps_gelb: number;
  gps_rot: number;
  gps_unsicher: number;
  gps_ohne: number;
  gps_compliance_prozent: number;
}

export interface FeldzeitAuftragRow {
  auftrag_id: string;
  nummer: string | null;
  name: string;
  baustellenzeit_stunden: number;
  fahrtzeit_bezahlt_minuten: number;
  fahrtzeit_unbezahlt_minuten: number;
  kilometer: number;
  vma_eur: number;
  uebernachtungen: number;
  gps_compliance_prozent: number;
}

export interface DreimonatsfristWarnung {
  user_id: string;
  name: string;
  auftrag_id: string;
  auftrag_name: string;
  erste_taetigkeit: string | null;
  ablauf_datum: string | null;
  frist_abgelaufen: boolean;
  tage_bis_ablauf: number | null;
  vma_steuerpflichtig_ab: string | null;
  warnstufe?: string;
  hinweis?: string | null;
}

export interface FeldzeitStatistikResponse {
  zeitraum: { von: string; bis: string };
  auswaehlbare_mitarbeiter: AuswaehlbarerMitarbeiter[];
  bmf_aktualitaet?: BmfAktualitaetZeitraum;
  gps_compliance: {
    gps_buchungen_gesamt: number;
    gruen: number;
    gelb: number;
    rot: number;
    unsicher: number;
    ohne_gps: number;
    compliance_quote_prozent: number;
    gruen_gelb_quote_prozent: number;
  };
  dreimonatsfrist_warnungen: DreimonatsfristWarnung[];
  mitarbeiter: FeldzeitMitarbeiterRow[];
  auftraege: FeldzeitAuftragRow[];
  summe: {
    mitarbeiter: number;
    auftraege: number;
    baustellenzeit_stunden: number;
    fahrtzeit_bezahlt_minuten: number;
    fahrtzeit_bezahlt_stunden: number;
    fahrtzeit_unbezahlt_minuten: number;
    fahrtzeit_unbezahlt_stunden: number;
    fahrtzeit_offen_minuten: number;
    fahrtzeit_gesamt_minuten: number;
    kilometer: number;
    vma_eur: number;
    uebernachtungen: number;
    uebernachtung_eur: number;
    dreimonatsfrist_warnungen: number;
    gps_compliance_prozent: number;
  };
}

export interface DsgvoKategorieRow {
  kategorie: string;
  artikel: string;
  status: 'gruen' | 'gelb' | 'rot';
  kennzahl: string;
  zielwert: string;
  problem_anzahl: number;
  hinweis: string;
}

export interface DsgvoKonformitaetResponse {
  stichtag: string;
  ampel: 'gruen' | 'gelb' | 'rot';
  score_prozent: number;
  gps_einwilligungen: {
    aktive_mitarbeiter: number;
    gps_addon_aktiv: boolean;
    gps_modus: string;
    erteilt_aktiv: number;
    widerrufen: number;
    verweigert: number;
    ohne_einwilligung: number;
    quote_prozent: number;
  };
  loeschantraege_art17: {
    gesamt: number;
    offen: number;
    ueberfaellig_30_tage: number;
    abgeschlossen: number;
    frist_tage: number;
  };
  vorfaelle_art33_34: {
    gesamt: number;
    offen: number;
    frist_72h_ueberschritten: number;
    hohes_risiko_ohne_betroffenen_info: number;
    frist_stunden: number;
  };
  foto_einwilligungen: {
    mitarbeiter_mit_foto: number;
    mit_einwilligung: number;
    ohne_einwilligung: number;
    quote_prozent: number;
  };
  zweitmonitor_pin_hygiene: {
    pin_gesetzt: boolean;
    geraete_gesamt: number;
    geraete_aktiv: number;
    geraete_abgelaufen: number;
    geraete_ohne_ablaufdatum: number;
    ungenutzt_ueber_90_tage: number;
    hinweis: string;
  };
  aufbewahrungsfristen: {
    gps_retention_days: number;
    ausgetretene_gesamt: number;
    ausgetreten_ueber_3_jahre_aktiv_oder_unpseudonymisiert: number;
  };
  kategorien: DsgvoKategorieRow[];
  summe: {
    kategorien_gesamt: number;
    gruen: number;
    gelb: number;
    rot: number;
    offene_risiken: number;
  };
}

export interface BetriebsKolonneRow {
  kolonne_id: string | null;
  name: string;
  mitarbeiter_anzahl: number;
  kalender_soll_stunden: number;
  plan_soll_stunden: number;
  stempel_ist_stunden: number;
  plan_ist_abweichung_stunden: number;
  plan_erfuellung_prozent: number | null;
  auftrags_ist_stunden: number;
  produktiv_stunden: number;
  unproduktiv_stunden: number;
  produktivitaets_quote_prozent: number;
}

export interface BetriebsMonatTrend {
  monat: string;
  kalender_soll_stunden: number;
  plan_soll_stunden: number;
  stempel_ist_stunden: number;
  plan_ist_abweichung_stunden: number;
  produktiv_stunden: number;
  unproduktiv_stunden: number;
  produktivitaets_quote_prozent: number;
}

export interface BetriebsstatistikResponse {
  zeitraum: { von: string; bis: string };
  finanzen_sichtbar: boolean;
  auswaehlbare_mitarbeiter: AuswaehlbarerMitarbeiter[];
  uebersicht: {
    mitarbeiter_anzahl: number;
    mitarbeiter_aktiv: number;
    kalender_soll_stunden: number;
    plan_soll_stunden: number;
    einsatz_plan_stunden: number;
    schicht_plan_stunden: number;
    stempel_ist_stunden: number;
    plan_ist_abweichung_stunden: number;
    plan_erfuellung_prozent: number | null;
    auftrags_ist_stunden: number;
    produktiv_stunden: number;
    unproduktiv_stunden: number;
    produktivitaets_quote_prozent: number;
    zeitkonto_saldo_stunden: number;
    zeitkonto_rueckstellung_eur: number | null;
    urlaub_rest_tage: number;
    urlaub_rueckstellung_eur: number | null;
    rueckstellung_gesamt_eur: number | null;
  };
  kolonnen: BetriebsKolonneRow[];
  monatsverlauf: BetriebsMonatTrend[];
}

export interface EfzgMitarbeiterStatus {
  user_id: string;
  name: string;
  personalnummer: string | null;
  status: 'ueberschritten' | 'kritisch' | 'beobachtung' | 'ok';
  aktuell_krank: boolean;
  aktuelle_strecke_tage: number;
  aktuelle_strecke_von: string | null;
  aktuelle_strecke_bis: string | null;
  kumulierte_tage_12m: number;
  massgebliche_tage: number;
  rest_lfz_tage: number;
  tage_ueber_lfz: number;
  lfz_ueberschritten: boolean;
  uebergang_k_zu_k0_datum: string | null;
  uebergang_typ: 'erreicht' | 'prognose' | null;
  offene_umstellung_k_zu_k0: boolean;
  episoden_12m: number;
  hinweis: string;
}

export interface EfzgUeberwachungBlock {
  stichtag: string;
  schwelle_kalendertage: number;
  rollierendes_fenster_monate: number;
  warnung_ab_rest_tagen: number;
  mitarbeiter: EfzgMitarbeiterStatus[];
  summe: {
    ueberwacht_mitarbeiter: number;
    ueberschritten: number;
    kritisch: number;
    umstellung_noetig: number;
    aktuell_krank: number;
  };
}

export interface LeistungsnachweisMitarbeiterAuftrag {
  auftrag_id: string;
  nummer: string;
  name: string;
  kunde: string | null;
  ist_stunden: number;
  produktiv_stunden: number;
  unproduktiv_stunden: number;
  fahrtzeit_stunden: number;
  kilometer: number;
  vma_eur: number;
  uebernachtungen: number;
  uebernachtung_eur: number;
  lohnkosten_eur: number | null;
  buchungen_anzahl: number;
}

export interface LeistungsnachweisMitarbeiterRow {
  user_id: string;
  name: string;
  personalnummer: string | null;
  kolonne_name: string | null;
  auftraege_anzahl: number;
  buchungen_anzahl: number;
  ist_stunden: number;
  produktiv_stunden: number;
  unproduktiv_stunden: number;
  produktivitaet_prozent: number;
  fahrtzeit_stunden: number;
  kilometer: number;
  vma_eur: number;
  uebernachtungen: number;
  uebernachtung_eur: number;
  soll_stunden: number;
  arbeitszeit_ist_stunden: number;
  saldo_stunden: number;
  ueberstunden_stunden: number;
  lohnkosten_eur: number | null;
  auftraege: LeistungsnachweisMitarbeiterAuftrag[];
}

export interface LeistungsnachweisMitarbeiterResponse {
  zeitraum: { von: string; bis: string };
  perspektive: 'mitarbeiter';
  bereich: string;
  modus: string;
  finanzen_sichtbar: boolean;
  bmf_aktualitaet: BmfAktualitaetZeitraum;
  auswaehlbare_mitarbeiter: AuswaehlbarerMitarbeiter[];
  mitarbeiter: LeistungsnachweisMitarbeiterRow[];
  summe: {
    mitarbeiter: number;
    auftraege_zuordnungen: number;
    ist_stunden: number;
    produktiv_stunden: number;
    unproduktiv_stunden: number;
    produktivitaet_prozent: number;
    fahrtzeit_stunden: number;
    kilometer: number;
    vma_eur: number;
    uebernachtungen: number;
    uebernachtung_eur: number;
    ueberstunden_stunden: number;
    lohnkosten_eur: number | null;
  };
}

export interface RequestOptions {
  signal?: AbortSignal;
}

export async function fetchFeldzeitStatistik(
  query: PortfolioExportQuery,
  options?: RequestOptions
): Promise<FeldzeitStatistikResponse> {
  const { data } = await apiClient.get<FeldzeitStatistikResponse>('/analytics/feldzeit', {
    params: { ...query, format: 'json' },
    ...(options?.signal ? { signal: options.signal } : {}),
  });
  return data;
}

export async function fetchDsgvoKonformitaet(
  stichtag?: string,
  options?: RequestOptions
): Promise<DsgvoKonformitaetResponse> {
  const { data } = await apiClient.get<DsgvoKonformitaetResponse>('/analytics/dsgvo-konformitaet', {
    params: { ...(stichtag ? { stichtag } : {}), format: 'json' },
    ...(options?.signal ? { signal: options.signal } : {}),
  });
  return data;
}

export async function fetchBetriebsstatistik(
  query: PortfolioExportQuery,
  options?: RequestOptions
): Promise<BetriebsstatistikResponse> {
  const { data } = await apiClient.get<BetriebsstatistikResponse>('/analytics/betriebsstatistik', {
    params: { ...query, format: 'json' },
    ...(options?.signal ? { signal: options.signal } : {}),
  });
  return data;
}

export async function fetchLeistungsnachweisMitarbeiter(
  query: PortfolioExportQuery,
  options?: RequestOptions
): Promise<LeistungsnachweisMitarbeiterResponse> {
  const { data } = await apiClient.get<LeistungsnachweisMitarbeiterResponse>('/analytics/leistungsnachweis', {
    params: { ...query, perspektive: 'mitarbeiter', format: 'json' },
    ...(options?.signal ? { signal: options.signal } : {}),
  });
  return data;
}

async function parseBlobError(error: unknown): Promise<unknown> {
  const data = (error as { response?: { data?: unknown } } | null)?.response?.data;
  if (!(data instanceof Blob)) return error;
  try {
    const parsed = JSON.parse(await data.text()) as { detail?: unknown };
    const msg = detailToMessage(parsed.detail);
    if (msg) return new Error(msg);
  } catch {
    // Blob ohne gueltiges JSON
  }
  return error;
}

export async function saveEnterpriseExport(
  endpoint: EnterpriseExportEndpoint,
  fmt: 'csv' | 'xlsx' | 'pdf',
  query: Record<string, string | undefined>
): Promise<string> {
  try {
    const response = await apiClient.get(endpoint, {
      params: { ...query, format: fmt },
      responseType: 'blob',
      timeout: 60000,
    });
    const header = response.headers?.['content-disposition'] as string | undefined;
    const match = header?.match(/filename="?([^";]+)"?/i);
    const filename = match?.[1] ?? `TimeStamps_Bericht.${fmt}`;
    triggerBlobDownload(response.data as Blob, filename);
    return filename;
  } catch (error) {
    throw await parseBlobError(error);
  }
}
