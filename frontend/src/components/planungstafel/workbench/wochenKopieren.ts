/**
 * Woche kopieren (Planer 2.0, Slice 2): der Formularstand des Dialogs —
 * reine Rechenregeln, getrennt vom Dialog und vom Server-Aufruf.
 */
import type { WocheKopierenResponse } from '../../../services/planungstafelAssistentService';
import { addTage, tagMonatJahr } from './kalenderRaster';

/** Formularstand: Die Vorschau gehört zu genau diesen beiden Wochen. */
export interface KopierForm {
  quelle: string;
  ziel: string;
  /** Letzte Antwort; null bis zur ersten Vorschau. */
  ergebnis: WocheKopierenResponse | null;
  /** true nach dem echten Kopieren — dann bleibt nur Schließen. */
  kopiert: boolean;
}

export function kopierStart(von: string): KopierForm {
  return { quelle: von, ziel: addTage(von, 7), ergebnis: null, kopiert: false };
}

/** Neues Datum: Die alte Vorschau passt nicht mehr — sie wird verworfen. */
export function kopierFeld(stand: KopierForm, feld: 'quelle' | 'ziel', wert: string): KopierForm {
  if (stand[feld] === wert) return stand;
  return { ...stand, [feld]: wert, ergebnis: null, kopiert: false };
}

/** Prüft die Mindestform der Server-Antwort, damit fehlende Listen nie beim Rendern abstürzen. */
export function istGueltigeKopierAntwort(wert: unknown): wert is WocheKopierenResponse {
  if (!wert || typeof wert !== 'object') return false;
  const r = wert as Partial<WocheKopierenResponse>;
  return Array.isArray(r.uebernommen) && Array.isArray(r.uebersprungen);
}

/** Übernehmen folgt auf eine Vorschau mit mindestens einem übernommenen Einsatz. */
export function kannUebernehmen(stand: KopierForm): boolean {
  return !stand.kopiert && Array.isArray(stand.ergebnis?.uebernommen) && stand.ergebnis.uebernommen.length > 0;
}

/** Meldung nach dem echten Kopieren — der Server nennt den Montag der Zielwoche. */
export function kopierErgebnisText(ergebnis: WocheKopierenResponse): string {
  const n = Array.isArray(ergebnis?.uebernommen) ? ergebnis.uebernommen.length : 0;
  const m = Array.isArray(ergebnis?.uebersprungen) ? ergebnis.uebersprungen.length : 0;
  const zielText = typeof ergebnis?.ziel_von === 'string' && ergebnis.ziel_von
    ? tagMonatJahr(ergebnis.ziel_von)
    : 'Zielwoche';
  return `${n} ${n === 1 ? 'Einsatz' : 'Einsätze'} in die Woche vom ${zielText} kopiert, ${m} übersprungen.`;
}

/**
 * Gehört eine Antwort noch zu den angezeigten Wochen? Wird zwischen
 * Anfrage und Antwort ein Datum geändert, passt die Antwort nicht mehr —
 * sie wird verworfen statt eine fremde Woche zu zeigen.
 */
export function antwortPasst(stand: KopierForm, quelle: string, ziel: string): boolean {
  return stand.quelle === quelle && stand.ziel === ziel;
}