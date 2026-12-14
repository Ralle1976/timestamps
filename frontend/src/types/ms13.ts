/**
 * MS 13 API types: Branchen-Presets and Projekt-Stundenzettel.
 *
 * Mirror of the backend routers /branchen and /stundenzettel. Binding
 * contract: timestamps/docs/features/ms13-design.md, section 5. Decimals
 * travel as strings (Decimal), dates as ISO YYYY-MM-DD, timestamps ISO 8601.
 */

// ===== Branchen-Presets (routers/branchen.py) =====
export type BranchePresetId =
  | 'buero_agentur'
  | 'einzelbetrieb'
  | 'bau_handwerk'
  | 'industrie_schicht'
  | 'gastro_pflege';

export type ModuleFlag =
  | 'kolonnen'
  | 'maschinen'
  | 'gaeb'
  | 'schichtplan'
  | 'stempeluhr'
  | 'stundenzettel'
  | 'kiosk'
  | 'zertifikate'
  | 'auftragsbuchung';

export type ModuleFlags = Record<ModuleFlag, boolean>;

/** Fail-open-Vorbelegung: solange der Mandantenstand nicht geladen ist, ist jedes Modul sichtbar. */
export const ALLE_MODULE_AKTIV: ModuleFlags = {
  kolonnen: true,
  maschinen: true,
  gaeb: true,
  schichtplan: true,
  stempeluhr: true,
  stundenzettel: true,
  kiosk: true,
  zertifikate: true,
  auftragsbuchung: true,
};

export interface BranchenPflichtregel {
  id: string;
  klasse: 'L' | 'B';
  titel: string;
  beschreibung: string;
  stufe: 'hinweis' | 'warnung' | 'block';
  rechtsgrundlage?: string | null;
}

export interface PresetKatalogEintrag {
  id: BranchePresetId;
  name: string;
  beschreibung: string;
  flags: ModuleFlags;
  pflichtregeln?: BranchenPflichtregel[];
}

export interface ModulBeschreibung {
  id: ModuleFlag;
  label: string;
  beschreibung: string;
}

export interface PresetKatalogResponse {
  presets: PresetKatalogEintrag[];
  module: ModulBeschreibung[];
}

export interface BranchenEinstellungen {
  preset: BranchePresetId;
  preset_name: string;
  /** Wirksame Flags (Preset-Matrix vereinigt mit den Überschreibungen). */
  flags: ModuleFlags;
  /** Nur die vom Admin abweichend gesetzten Flags. */
  ueberschrieben: Partial<ModuleFlags>;
  /** true, solange der Admin die Branche nie aktiv gewählt hat. */
  auswahl_offen: boolean;
  preset_gewaehlt_am: string | null;
  pflichtregeln?: BranchenPflichtregel[];
}

export interface PresetWaehlenRequest {
  preset: BranchePresetId;
}

export interface ModuleFlagsSetzenRequest {
  flags: Partial<ModuleFlags>;
}

// ===== Projekt-Stundenzettel (routers/stundenzettel.py) =====
export type StundenzettelStatus = 'entwurf' | 'abgegeben' | 'freigegeben' | 'storniert';

export interface StundenzettelKopf {
  id: string;
  user_id: string;
  user_name: string;
  /** Montag der ISO-Woche. */
  kw_start: string;
  status: StundenzettelStatus;
  gesamt_stunden: string;
  notiz: string | null;
  abgegeben_am: string | null;
  abgegeben_von_name: string | null;
  freigegeben_am: string | null;
  freigegeben_von_name: string | null;
  freigegeben_notiz: string | null;
  zurueckgegeben_am: string | null;
  zurueckgegeben_von_name: string | null;
  zurueckgabe_grund: string | null;
  storniert_am: string | null;
  storniert_von_name: string | null;
  storno_grund: string | null;
  erstellt_am: string | null;
  aktualisiert_am: string | null;
}

export interface StundenzettelPosition {
  id: string;
  auftrag_id: string;
  auftrag_nummer: string | null;
  auftrag_name: string;
  /** 0 = Montag … 6 = Sonntag. */
  wochentag: number;
  stunden: string;
  notiz: string | null;
}

export interface StundenzettelDetail extends StundenzettelKopf {
  positionen: StundenzettelPosition[];
  /** sieben Summen, Index = Wochentag. */
  tages_summen: string[];
  auftrag_summen: { auftrag_id: string; stunden: string }[];
}

export interface StundenzettelAnlegenRequest {
  kw_start: string;
}

export interface StundenzettelPositionEingabe {
  auftrag_id: string;
  wochentag: number;
  stunden: string;
  notiz?: string | null;
}

export interface StundenzettelPositionenRequest {
  positionen: StundenzettelPositionEingabe[];
}

export interface StundenzettelNotizRequest {
  notiz?: string | null;
}

export interface StundenzettelGrundRequest {
  grund: string;
}

/** 409 bei Abgabe: an diesen Tagen liegen bereits Stempel. */
export interface StundenzettelStempelKonflikt {
  message: string;
  stempel_tage: string[];
}
