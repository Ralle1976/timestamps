/**
 * Aussendienst Pro (MS 14)
 * Typen für Fahrtzeit/Kilometer/VMA/Ausloese an Auftragsbuchungen und
 * digitale Kunden-Regieberichte mit Signatur + PDF.
 */

/** Modul-Status für alle Rollen (Frontend-Gating, kein Admin nötig). */
export interface AussendienstStatus {
  aktiv: boolean;
  vma_8h_eur: string;
  vma_24h_eur: string;
}

/** VMA-Vorschlag aus der Dauer der beendeten Auftragsbuchung (R 9.11 LStR). */
export interface Vorschlag {
  dauer_minuten: number;
  vma_typ: 'kein' | '8h' | '24h';
  vma_eur: string;
}

export type VmaTyp = 'kein' | '8h' | '24h';

/** Gespeicherte Aussendienst-Felder zu einer Auftragsbuchung. */
export interface AussendienstFelder {
  zeitbuchung_id: string;
  auftrag_id?: string;
  fahrtzeit_minuten?: number;
  fahrtzeit_bezahlt?: boolean;
  kilometer?: string;
  vma_typ: VmaTyp;
  vma_eur?: string;
  ausloese_eur?: string;
  material_notiz?: string;
  uebernachtung?: boolean;
  uebernachtung_pauschale_eur?: string | null;
  uebernachtung_ort?: string | null;
  updated_at?: string;
}

/**
 * Upsert-Body: ausgelassene Felder bleiben unverändert. Der VMA-Betrag
 * wird serverseitig fixiert — ein Client-Betrag existiert bewusst nicht.
 */
export interface AussendienstFelderPut {
  fahrtzeit_minuten?: number;
  fahrtzeit_bezahlt?: boolean;
  kilometer?: string;
  vma_typ?: VmaTyp;
  vorschlag?: boolean;
  ausloese_eur?: string;
  material_notiz?: string;
  uebernachtung?: boolean;
  uebernachtung_pauschale_eur?: string | null;
  uebernachtung_ort?: string | null;
}

export interface BranchenPreset {
  key: string;
  name: string;
  beschreibung: string;
  aussendienst_pro_aktiv: boolean;
}

export interface AussendienstSettings {
  aussendienst_pro_aktiv: boolean;
  presets: BranchenPreset[];
}

/** Position im Dokument-Snapshot (nach Signatur unveränderlich). */
export interface RegiePosition {
  beschreibung: string;
  menge?: string;
  einheit?: string;
  einzelpreis?: string;
}

export type RegieberichtStatus = 'offen' | 'signiert' | 'storniert';

export interface Regiebericht {
  id: string;
  auftrag_id: string;
  zeitbuchung_id?: string;
  bericht_nummer: string;
  titel?: string;
  positionen?: RegiePosition[];
  material_notiz?: string;
  ist_produktiv?: boolean;
  uebernachtung?: boolean;
  kilometer?: string | null;
  status: RegieberichtStatus;
  unterschrift_vorhanden: boolean;
  unterzeichner_name?: string;
  unterschrift_zeitpunkt?: string;
  pdf_vorhanden: boolean;
  pdf_erzeugt_am?: string;
  storno_grund?: string;
  storniert_am?: string;
  created_at?: string;
}

export interface RegieberichtCreatePayload {
  auftrag_id: string;
  zeitbuchung_id?: string;
  titel: string;
  positionen?: RegiePosition[];
  material_notiz?: string;
  ist_produktiv?: boolean;
  uebernachtung?: boolean;
  kilometer?: string | null;
}

export interface RegieberichtUpdatePayload {
  titel?: string;
  positionen?: RegiePosition[];
  material_notiz?: string;
  ist_produktiv?: boolean;
  uebernachtung?: boolean;
  kilometer?: string | null;
}

/** Signatur als PNG data-URL + Unterzeichner; Zeitpunkt gibt der Server. */
export interface RegieberichtSignaturPayload {
  unterschrift_png: string;
  unterzeichner_name: string;
}
