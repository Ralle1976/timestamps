/**
 * MS3-Typen: Kalender/Matrix, Nachkorrektur-Workflow, Klonen, Audit-Viewer.
 * Gespiegelt aus app/schemas/{korrektur,kalender,klonen}.py und
 * app/routers/audit_objekt.py.
 */

// ===== Kalender / Team-Matrix =====
export type MatrixStatus =
  | 'vollstaendig'
  | 'offen'
  | 'unvollstaendig'
  | 'arbzg'
  | 'fehlt'
  | 'abwesend'
  | 'frei'
  | 'zukunft';

export type MatrixTon = 'gruen' | 'blau' | 'orange' | 'rot' | 'violett' | 'grau';

export interface MatrixTag {
  datum: string;
  wochentag: string;
  ist_wochenende: boolean;
  ist_feiertag: boolean;
  feiertag?: string | null;
  ist_heute: boolean;
}

export interface MatrixZelle {
  status: MatrixStatus;
  netto_stunden: number;
  pausen_minuten: number;
  fehlbuchungen: string[];
  hinweise: string[];
  export_gesperrt: boolean;
  export_sperre_grund?: string | null;
  korrektur_offen: number;
}

export interface MatrixMitarbeiter {
  id: string;
  name: string;
  kolonne_id?: string | null;
  kolonne_name?: string | null;
  tage: Record<string, MatrixZelle>;
}

export interface MatrixLegendeEintrag {
  label: string;
  ton: MatrixTon;
  beschreibung: string;
}

export interface TeamMatrix {
  von_datum: string;
  bis_datum: string;
  tage: MatrixTag[];
  mitarbeiter: MatrixMitarbeiter[];
  legende: Record<MatrixStatus, MatrixLegendeEintrag>;
  generiert_am: string;
}

// ===== Nachkorrektur-Workflow =====
export type KorrekturStatus =
  | 'offen'
  | 'rueckfrage'
  | 'gegenvorschlag'
  | 'freigegeben'
  | 'abgelehnt'
  | 'zurueckgezogen';

export type KorrekturFeld = 'timestamp' | 'typ' | 'notiz';

export interface ArbZGWert {
  netto_stunden: number;
  pausen_minuten: number;
  max_ueberschreitung: boolean;
  pausen_pflicht_minuten: number;
  pausen_fehlbetrag_minuten: number;
}

export interface ArbZGWirkung {
  schweregrad: 'ok' | 'hinweis' | 'verstoss';
  vorher_schweregrad: 'ok' | 'hinweis' | 'verstoss';
  tag?: string | null;
  vorher?: ArbZGWert | null;
  nachher?: ArbZGWert | null;
  regeln: string[];
  hinweise: string[];
}

export interface KorrekturDiffZeile {
  feld: string;
  label: string;
  alt: unknown;
  neu: unknown;
}

export interface KorrekturZeiteintragKurz {
  id?: string | null;
  typ?: string | null;
  timestamp?: string | null;
  timestamp_gerundet?: string | null;
  notiz?: string | null;
  is_storniert: boolean;
  herkunft?: string | null;
  event_timezone?: string | null;
}

export interface KorrekturAntrag {
  id: string;
  zeiteintrag_id?: string | null;
  user_id?: string | null;
  user_name?: string | null;
  feld: KorrekturFeld;
  alt_wert: Record<string, unknown>;
  neu_wert: Record<string, unknown>;
  grund: string;
  status: KorrekturStatus;
  rueckfrage?: string | null;
  antwort?: string | null;
  entscheidung_notiz?: string | null;
  entschieden_von?: string | null;
  entschieden_von_name?: string | null;
  entschieden_am?: string | null;
  created_at: string;
  updated_at: string;
  diff: KorrekturDiffZeile[];
  arbzg?: ArbZGWirkung | null;
  zeiteintrag?: KorrekturZeiteintragKurz | null;
  korrigierter_eintrag_id?: string | null;
  gegenvorschlag_wert?: string | { wert?: unknown } | Record<string, unknown> | null;
  gegenvorschlag_grund?: string | null;
  gegenvorschlag_am?: string | null;
  gegenvorschlag_von_name?: string | null;
}

export interface KorrekturListe {
  items: KorrekturAntrag[];
  gesamt: number;
  offen: number;
  rueckfrage: number;
}

export interface KorrekturCreatePayload {
  zeiteintrag_id: string;
  feld: KorrekturFeld;
  neuer_wert: string;
  grund: string;
}

// ===== Klonen =====
export interface KlonKonflikt {
  schwere: 'blockierend' | 'hinweis';
  code: string;
  text: string;
}

export interface KlonVorschau {
  quelle_id: string;
  quelle_user_id: string;
  ziel_user_id: string;
  ziel_user_name?: string | null;
  ziel_datum: string;
  neuer_timestamp: string;
  blockiert: boolean;
  konflikte: KlonKonflikt[];
}

export interface KlonResponse extends KlonVorschau {
  entry_id?: string | null;
  herkunft?: string | null;
}

export interface KlonPayload {
  ziel_user_id?: string;
  ziel_datum?: string;
  grund: string;
  dry_run?: boolean;
}

// ===== Audit / Objekt-Historie =====
export interface AuditLogDetail {
  id: string;
  sequence_number?: number | null;
  aktion: string;
  entitaet_typ: string;
  entitaet_id: string;
  user_id?: string | null;
  user_name?: string | null;
  timestamp: string;
  alt_wert?: Record<string, unknown> | null;
  neuer_wert?: Record<string, unknown> | null;
  previous_hash?: string | null;
  current_hash?: string | null;
  hash_version?: number | null;
  ip_adresse?: string | null;
}

export interface ObjektHistorie {
  entitaet_typ: string;
  entitaet_id: string;
  gesamt: number;
  items: AuditLogDetail[];
}

export type AuditBereich =
  | 'zeiterfassung'
  | 'antraege'
  | 'kolonnen'
  | 'auftraege'
  | 'planung'
  | 'auswertung'
  | 'stundenzettel'
  | 'arbeitsunfaelle'
  | 'kiosk'
  | 'branchen'
  | 'einstellungen'
  | 'saetze';

export interface BereichsHistorie {
  bereich: AuditBereich;
  titel: string;
  nur_eigene: boolean;
  gesamt: number;
  items: AuditLogDetail[];
}

export interface AuditChainEintrag {
  id: string;
  tenant_id: string;
  sequence_number: number;
  aktion: string;
  entitaet_typ: string;
  entitaet_id: string;
  user_id?: string | null;
  user_name?: string | null;
  timestamp: string;
  previous_hash: string;
  current_hash: string;
  block_type: string;
  neuer_wert?: Record<string, unknown> | null;
}

export interface IntegrityCheckEintrag {
  entry_id: string;
  sequence_number: number;
  is_valid: boolean;
  error_message?: string | null;
  timestamp: string;
}

export interface IntegrityReport {
  tenant_id: string;
  total_entries: number;
  valid_entries: number;
  invalid_entries: number;
  integrity_percentage: number;
  first_tampered_entry?: string | null;
  check_timestamp: string;
  entries: IntegrityCheckEintrag[];
}

export interface AuditHealth {
  total_entries: number;
  valid_entries: number;
  invalid_entries: number;
  integrity_percentage: number;
}
