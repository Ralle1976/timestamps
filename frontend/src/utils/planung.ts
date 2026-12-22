/**
 * Planung: Beschriftungen, Formatierung und Regeln der Stammdaten
 * (pur, ohne DOM/React). Gültigkeits- und Formularregeln liegen hier und
 * nicht in den Komponenten, damit sie ohne Browser testbar bleiben.
 */

import type {
  Arbeitstag,
  PlanStatus,
  PlanungEinstellung,
  Ressource,
  RessourcePatch,
  RessourceQualifikation,
  RessourceStundensatz,
  RessourceTyp,
  SperrzeitTyp,
} from '../types/planung';
import { addDays, format } from 'date-fns';
import { de } from 'date-fns/locale';
import { formatDate, parseValidDate } from './dateFormat';

export const PLAN_STATUS_LABEL: Record<PlanStatus, string> = {
  entwurf: 'Entwurf',
  vorgemerkt: 'Vorgemerkt',
  freigegeben: 'Freigegeben',
  bestaetigt: 'Bestätigt',
  abgeschlossen: 'Abgeschlossen',
  entfallen: 'Entfallen',
};

export const RESSOURCE_TYP_LABEL: Record<RessourceTyp, string> = {
  mitarbeiter: 'Mitarbeiter',
  fahrzeug: 'Fahrzeug',
  maschine: 'Maschine',
  extern: 'Extern',
};

/** Wie die Konflikt-Meldungen des Backends, damit Tabelle und Warnung gleich sprechen. */
export const SPERRZEIT_TYP_LABEL: Record<SperrzeitTyp, string> = {
  wartung: 'Wartung',
  tuev_uvv: 'TÜV/UVV-Prüfung',
  abwesenheit: 'Abwesenheit',
  sonstiges: 'Sonstige Sperrzeit',
};

export const ARBEITSTAGE: readonly Arbeitstag[] = ['mo', 'di', 'mi', 'do', 'fr', 'sa', 'so'];

export const ARBEITSTAG_LABEL: Record<Arbeitstag, string> = {
  mo: 'Mo',
  di: 'Di',
  mi: 'Mi',
  do: 'Do',
  fr: 'Fr',
  sa: 'Sa',
  so: 'So',
};

/** Heutiger Kalendertag der Ortszeit (yyyy-MM-dd). */
export function heuteString(now: Date = new Date()): string {
  return formatDate(now, 'yyyy-MM-dd');
}

/** Kalendertag verschieben (ISO yyyy-MM-dd um n Tage). Nutzt lokale Tage, nicht UTC. */
export function verschiebeTag(iso: string, tage: number): string {
  const d = parseValidDate(iso);
  if (!d) return iso;
  return format(addDays(d, tage), 'yyyy-MM-dd', { locale: de });
}

/** "12.50" → "12,50"; fehlende Werte zeigen den Platzhalter. */
export function formatDezimal(wert: string | null | undefined, platzhalter = '–'): string {
  if (wert === null || wert === undefined || wert === '') return platzhalter;
  return wert.replace('.', ',');
}

/** Geldbetrag immer mit zwei Nachkommastellen: "12.5" → "12,50 EUR". */
export function formatEuro(wert: string | null | undefined, platzhalter = '–'): string {
  if (!wert) return platzhalter;
  const [ganz, bruch = ''] = wert.split('.');
  return `${ganz},${bruch.padEnd(2, '0')} EUR`;
}

/**
 * "12,5" → "12.5" (Dezimalpunkt der API). null bei ungültiger Eingabe oder
 * mehr als zwei Nachkommastellen — gerundet wird nicht, das macht die Säule.
 */
export function parseDezimal(eingabe: string): string | null {
  const treff = /^(\d{1,8})(?:[.,](\d{1,2}))?$/.exec(eingabe.trim());
  if (!treff) return null;
  return treff[2] ? `${treff[1]}.${treff[2]}` : treff[1];
}

/** "08.12.2026" bzw. "08.12.2026 – 11.12.2026". */
export function zeitraumText(von: string, bis: string): string {
  const vonText = formatDate(von);
  const bisText = formatDate(bis);
  return vonText === bisText ? vonText : `${vonText} – ${bisText}`;
}

// ===== Qualifikationen =====

/** Ein Nachweis gilt am Gültigkeitsdatum selbst noch — erst danach ist er abgelaufen. */
export function istAbgelaufen(gueltigBis: string | null | undefined, heute: string = heuteString()): boolean {
  if (!gueltigBis) return false;
  return gueltigBis.slice(0, 10) < heute;
}

export function zaehleAbgelaufene(
  qualifikationen: readonly RessourceQualifikation[],
  heute: string = heuteString()
): number {
  return qualifikationen.filter((nachweis) => istAbgelaufen(nachweis.gueltig_bis, heute)).length;
}

// ===== Stundensätze =====

export type Gueltigkeit = 'abgelaufen' | 'gueltig' | 'zukuenftig';

export const GUELTIGKEIT_LABEL: Record<Gueltigkeit, string> = {
  abgelaufen: 'Abgelaufen',
  gueltig: 'Gültig',
  zukuenftig: 'Zukünftig',
};

export function satzGueltigkeit(
  satz: Pick<RessourceStundensatz, 'gueltig_von' | 'gueltig_bis'>,
  heute: string = heuteString()
): Gueltigkeit {
  if (istAbgelaufen(satz.gueltig_bis, heute)) return 'abgelaufen';
  return satz.gueltig_von.slice(0, 10) > heute ? 'zukuenftig' : 'gueltig';
}

// ===== Stammdaten-Formular =====

/** Formularwerte der Stammdaten — Textfelder unverändert, wie eingegeben. */
export interface StammdatenForm {
  name: string;
  kennzeichen: string;
  kategorie: string;
  benoetigteQualifikationId: string;
  arbeitstage: Arbeitstag[];
  tagesSollStunden: string;
  istAktiv: boolean;
}

export const NEUES_STAMMDATEN_FORM: StammdatenForm = {
  name: '',
  kennzeichen: '',
  kategorie: '',
  benoetigteQualifikationId: '',
  arbeitstage: [],
  tagesSollStunden: '',
  istAktiv: true,
};

export function stammdatenForm(detail: Ressource): StammdatenForm {
  return {
    name: detail.name,
    kennzeichen: detail.kennzeichen ?? '',
    kategorie: detail.kategorie ?? '',
    benoetigteQualifikationId: detail.benoetigte_qualifikation?.id ?? '',
    arbeitstage: detail.arbeitstage ? [...detail.arbeitstage] : [],
    tagesSollStunden: formatDezimal(detail.tages_soll_stunden, ''),
    istAktiv: detail.ist_aktiv,
  };
}

/** Erste Regelverletzung als Hinweistext; null, wenn das Formular gültig ist. */
export function pruefeStammdaten(typ: RessourceTyp, form: StammdatenForm): string | null {
  if (typ !== 'mitarbeiter' && form.name.trim() === '') {
    return 'Bitte einen Namen angeben.';
  }
  if (form.tagesSollStunden.trim() !== '') {
    const stunden = parseDezimal(form.tagesSollStunden);
    if (stunden === null) {
      return 'Tages-Soll-Stunden bitte mit höchstens zwei Nachkommastellen eingeben.';
    }
    if (Number(stunden) <= 0 || Number(stunden) > 24) {
      return 'Tages-Soll-Stunden müssen größer als 0 und höchstens 24 sein.';
    }
  }
  return null;
}

/**
 * Normalisierter Body zum Anlegen und Ändern: nicht passende Felder entfallen
 * (undefined), geleerte optionale Felder werden null statt "" — die API weist
 * leere Zeichenketten und leere Arbeitstag-Listen ab.
 */
export function stammdatenBody(typ: RessourceTyp, form: StammdatenForm): RessourcePatch {
  const maschine = typ === 'maschine';
  const fahrzeug = typ === 'fahrzeug';
  return {
    name: typ === 'mitarbeiter' ? undefined : form.name.trim() || null,
    kennzeichen: maschine || fahrzeug ? form.kennzeichen.trim() || null : undefined,
    kategorie: fahrzeug ? form.kategorie.trim() || null : undefined,
    benoetigte_qualifikation_id: maschine ? form.benoetigteQualifikationId || null : undefined,
    arbeitstage:
      form.arbeitstage.length === 0 ? null : ARBEITSTAGE.filter((tag) => form.arbeitstage.includes(tag)),
    tages_soll_stunden: form.tagesSollStunden.trim() === '' ? null : parseDezimal(form.tagesSollStunden),
    ist_aktiv: form.istAktiv,
  };
}

function gleicheTage(a: readonly Arbeitstag[] | null, b: readonly Arbeitstag[] | null): boolean {
  const links = a ?? [];
  const rechts = b ?? [];
  return links.length === rechts.length && links.every((tag) => rechts.includes(tag));
}

function gleicheZahl(a: string | null | undefined, b: string | null | undefined): boolean {
  if (!a || !b) return !a && !b;
  return Number(a) === Number(b);
}

/** Nur die geänderten Felder als PATCH-Body; null, wenn sich nichts geändert hat. */
export function stammdatenAenderungen(detail: Ressource, form: StammdatenForm): RessourcePatch | null {
  const body = stammdatenBody(detail.typ, form);
  const aenderungen: RessourcePatch = {};

  if (body.name !== undefined && body.name !== detail.name) {
    aenderungen.name = body.name;
  }
  if (body.kennzeichen !== undefined && body.kennzeichen !== detail.kennzeichen) {
    aenderungen.kennzeichen = body.kennzeichen;
  }
  if (body.kategorie !== undefined && body.kategorie !== detail.kategorie) {
    aenderungen.kategorie = body.kategorie;
  }
  const alteQualifikation = detail.benoetigte_qualifikation?.id ?? null;
  if (body.benoetigte_qualifikation_id !== undefined && body.benoetigte_qualifikation_id !== alteQualifikation) {
    aenderungen.benoetigte_qualifikation_id = body.benoetigte_qualifikation_id;
  }
  if (!gleicheTage(body.arbeitstage ?? null, detail.arbeitstage)) {
    aenderungen.arbeitstage = body.arbeitstage ?? null;
  }
  if (!gleicheZahl(body.tages_soll_stunden, detail.tages_soll_stunden)) {
    aenderungen.tages_soll_stunden = body.tages_soll_stunden ?? null;
  }
  if (body.ist_aktiv !== undefined && body.ist_aktiv !== detail.ist_aktiv) {
    aenderungen.ist_aktiv = body.ist_aktiv;
  }

  return Object.keys(aenderungen).length > 0 ? aenderungen : null;
}

// ===== Sichtbarkeits-Horizont =====

export interface HorizontWerte {
  mandant: PlanungEinstellung;
  /** Schlüssel ist die Kolonne-ID. */
  kolonnen: Record<string, PlanungEinstellung>;
}

/** Ganze Zahl zwischen 1 und 365 (Grenze der Datenbank); sonst null. */
export function parseHorizontTage(eingabe: string): number | null {
  if (!/^\d{1,3}$/.test(eingabe.trim())) return null;
  const tage = Number(eingabe.trim());
  return tage >= 1 && tage <= 365 ? tage : null;
}

/**
 * Stand nach dem Speichern. Ein neuer Mandantenwert gilt sofort auch für alle
 * Kolonnen ohne eigenen Wert (geerbt); eine gespeicherte Kolonne führt von
 * da an einen eigenen Wert.
 */
export function horizontGespeichert(
  werte: HorizontWerte,
  kolonneId: string | null,
  horizontTage: number
): HorizontWerte {
  if (kolonneId === null) {
    const kolonnen = Object.fromEntries(
      Object.entries(werte.kolonnen).map(([id, wert]) => [
        id,
        wert.geerbt ? { ...wert, horizont_tage: horizontTage } : wert,
      ])
    );
    return { mandant: { ...werte.mandant, horizont_tage: horizontTage }, kolonnen };
  }
  return {
    ...werte,
    kolonnen: {
      ...werte.kolonnen,
      [kolonneId]: { horizont_tage: horizontTage, kolonne_id: kolonneId, geerbt: false },
    },
  };
}
