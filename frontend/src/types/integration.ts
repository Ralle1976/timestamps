/**
 * Integrations-Typen (MS 5)
 * Contract: app/schemas/lohn_export.py und app/schemas/integrations.py
 */

import type { ZeitraumTyp } from './analytics';

export type ExportModus = 'ERSTLAUF' | 'DELTA';
export type KorrekturTyp = 'NEU' | 'KORREKTUR' | 'STORNO';

export interface ExportProfilInfo {
  code: string;
  name: string;
  format: string;
  hersteller: string;
  encoding: string;
  endung: string;
  beschreibung: string;
  braucht_kopfdaten: boolean;
  spalten: string[];
}

export interface LohnExportAnfrage {
  profil: string;
  zeitraum: ZeitraumTyp;
  stichtag: string;
  modus: ExportModus;
  mit_abwesenheiten: boolean;
  beraternummer?: string;
  mandantennummer?: string;
  mandant?: string;
  notiz?: string;
}

export interface LohnExportAnzahl {
  neu: number;
  korrekturen: number;
  stornos: number;
  unveraendert: number;
}

export interface LohnExportPosition {
  personalnummer: string;
  name: string;
  lohnart: string;
  bezeichnung: string;
  wert: string;
  kostenstelle: string | null;
  korrektur_typ: KorrekturTyp;
}

export interface LohnExportVorschau {
  profil: string;
  format: string;
  zeitraum: { typ: string; label: string; von: string; bis: string };
  modus: ExportModus;
  lauf_typ: 'ERSTLAUF' | 'NACHBERECHNUNG';
  leer: boolean;
  datei_name: string | null;
  anzahl: LohnExportAnzahl;
  summe_wert: string;
  format_fehler: string[];
  hinweise: string[];
  positionen: LohnExportPosition[];
  mitarbeiter: number;
}

export interface LohnExportLauf {
  leer: boolean;
  batch_id?: string;
  batch_nummer?: number;
  datei_name?: string;
  pruefsumme_sha256?: string;
  anzahl: LohnExportAnzahl;
  summe_wert: string;
  hinweise: string[];
}

export interface ExportBatchKurz {
  id: string;
  batch_nummer: number;
  profil_code: string;
  format_code: string;
  zeitraum_von: string;
  zeitraum_bis: string;
  lauf_typ: string;
  status: string;
  positionen_anzahl: number;
  summe_wert: string;
  datei_name: string | null;
  pruefsumme_sha256: string | null;
  erstellt_am: string;
}

export interface MappingRegel {
  quelle: string;
  ziel_schluessel: string;
  ziel_bezeichnung: string;
  kostenstelle: string | null;
  gueltig_ab?: string | null;
  gueltig_bis?: string | null;
  aktiv?: boolean;
}

export interface ImportZeile {
  zeilennummer: number;
  name: string;
  nummer: string;
  kunde: string;
  adresse: string;
  start_datum: string | null;
  ende_datum: string | null;
  status: string;
  aktion: 'anlegen' | 'aktualisieren' | 'fehler';
  hinweis: string | null;
  fehler: string[];
}

export interface ImportVorschau {
  api_version: string;
  dateiname: string;
  zeilen: ImportZeile[];
  anzahl: { zeilen: number; anlegen: number; aktualisieren: number; fehler: number };
}

export interface ImportErgebnis {
  api_version: string;
  angelegt: number;
  aktualisiert: number;
  fehler: number;
}

export type ApiKeyScope = 'read' | 'read_write' | 'admin';

export interface ApiKeyCreateRequest {
  name: string;
  scope?: ApiKeyScope;
  gueltig_bis?: string | null;
}

export interface ApiKeySummary {
  id: string;
  tenant_id: string;
  name: string;
  prefix: string;
  scope: ApiKeyScope;
  erstellt_von?: string | null;
  letzte_nutzung_am?: string | null;
  gueltig_bis?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface ApiKeyCreateResponse extends ApiKeySummary {
  api_key: string;
}
