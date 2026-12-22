import { getErrorMessage, getErrorStatus, getKontoStand } from '../services';
import type { KontoMitStand, KontoStand, Urlaubskonto } from '../services/urlaubskontoService';
import { formatNumberDe } from '../utils/numberFormat';

export interface MeinUrlaubskontoErgebnis {
  konto: KontoMitStand | null;
  fehler: string;
}

/** Wie ein Vertreter in Liste und Formular heißt; `ausgeschieden` nennt den Stand des Stammsatzes. */
export interface VertreterAnzeige {
  id: string;
  name: string;
  ausgeschieden: boolean;
}

/**
 * Der Vertreter eines Kontos für Liste und Formular, oder null ohne Vertreter.
 * Name und Stand kommen aus der Antwort des Kontos (#222): Sie kennt auch eine
 * ausgeschiedene Person, die in der Auswahl der aktiven Mitarbeiter fehlt. Erst
 * ohne diese Felder (älteres Backend) greift die Auswahl; ohne Stammsatz im
 * Mandanten bleibt die Kennung unbenannt.
 */
export function vertreterAnzeige(
  konto: Urlaubskonto,
  nameLookup?: Map<string, string>,
): VertreterAnzeige | null {
  if (!konto.vertreter_id) return null;
  return {
    id: konto.vertreter_id,
    name: konto.vertreter_name ?? nameLookup?.get(konto.vertreter_id) ?? 'Person nicht im Mandant',
    ausgeschieden: konto.vertreter_aktiv === false,
  };
}

/** Die Option des Vertreter-Selects: der Name, bei einem Ausgeschiedenen mit Zusatz. */
export function vertreterLabel(vertreter: VertreterAnzeige): string {
  return vertreter.ausgeschieden ? `${vertreter.name} (ausgeschieden)` : vertreter.name;
}

/**
 * Optionen des Vertreter-Selects der Bearbeitung: die Mitarbeiter ohne den
 * Kontoinhaber, davor der eingetragene Vertreter, wenn er nicht darunter ist.
 * Ohne eigene Option zeigte das Select „kein Vertreter“ und sendete beim
 * Speichern doch seine Kennung (#222).
 */
export function vertreterOptionen(
  konto: Urlaubskonto,
  mitarbeiter: { id: string; name: string }[],
  nameLookup?: Map<string, string>,
): { id: string; name: string }[] {
  const wahl = mitarbeiter.filter((m) => m.id !== konto.user_id);
  const vertreter = vertreterAnzeige(konto, nameLookup);
  if (!vertreter || wahl.some((m) => m.id === vertreter.id)) return wahl;
  return [{ id: vertreter.id, name: vertreterLabel(vertreter) }, ...wahl];
}

/** API-Wert zu endlicher Zahl; fehlend/NaN wird 0, damit nie "NaN" erscheint. */
export function parseSafeNum(val: unknown): number {
  if (val === null || val === undefined || val === '' || typeof val === 'boolean') return 0;
  const num = Number(val);
  return Number.isFinite(num) ? num : 0;
}

/** Urlaubstage mit Komma; `signed` setzt ein führendes + bzw. -. */
export function fmtDeTage(val: unknown, signed = false): string {
  const num = parseSafeNum(val);
  const abs = formatNumberDe(Math.abs(num));
  if (signed) return `${num >= 0 ? '+' : '-'}${abs} Tage`;
  return `${num < 0 ? '-' : ''}${abs} Tage`;
}

/** Negativer Rest ist kein Erfolg: Farbe nach Vorzeichen (das Vorzeichen steht im Text). */
export function verbleibendTon(val: unknown): string {
  const num = parseSafeNum(val);
  return num < 0 ? 'text-danger-600' : num > 0 ? 'text-success-600' : 'text-ink';
}

/**
 * Unterscheidet echtes "Kein Urlaubskonto vorhanden" (HTTP 404) von echten
 * Server-/Netzwerkfehlern (5xx, Timeout, Offline), damit Fehler niemals als
 * leerer Zustand getarnt werden (#56).
 */
export async function fetchMeinKontoOrError(
  jahr: number,
  fetcher: (j?: number) => Promise<KontoMitStand>,
): Promise<MeinUrlaubskontoErgebnis> {
  const { wert, fehler } = await ladeOderFehler(() => fetcher(jahr));
  return { konto: wert, fehler };
}

export interface UrlaubStandErgebnis {
  stand: KontoStand | null;
  fehler: string;
}

/** Dasselbe für den Stand im Konten-Tab des Mitarbeiter-Drawers (#108). */
export async function fetchKontoStandOrError(
  userId: string,
  jahr: number,
  fetcher: (userId: string, jahr: number) => Promise<KontoStand> = getKontoStand,
): Promise<UrlaubStandErgebnis> {
  const { wert, fehler } = await ladeOderFehler(() => fetcher(userId, jahr));
  return { stand: wert, fehler };
}

async function ladeOderFehler<T>(laden: () => Promise<T>): Promise<{ wert: T | null; fehler: string }> {
  try {
    return { wert: await laden(), fehler: '' };
  } catch (err) {
    if (getErrorStatus(err) === 404) {
      return { wert: null, fehler: '' };
    }
    return { wert: null, fehler: getErrorMessage(err) };
  }
}

export interface UrlaubskontoFormInput {
  userId: string;
  anspruchStr: string;
  uebertragStr: string;
  vertreterId: string;
  eintrittsdatum: string;
  austrittsdatum: string;
  notiz?: string;
  uebertragRequired?: boolean;
}

export interface ValidatedUrlaubskontoValues {
  jahresanspruch_tage: number;
  uebertrag_tage: number;
  vertreter_id: string | null;
  eintrittsdatum: string | null;
  austrittsdatum: string | null;
  notiz: string | null;
}

export type UrlaubskontoValidationResult =
  | { ok: true; values: ValidatedUrlaubskontoValues }
  | { ok: false; error: string };

function parseStrictTage(raw: string): number | null {
  const trimmed = raw.trim().replace(',', '.');
  if (!trimmed) return null;
  const num = Number(trimmed);
  return Number.isFinite(num) ? num : NaN;
}

/** Halbe Tage sind die kleinste Einheit (#226); die API lehnt andere Schritte mit 422 ab. */
function istHalberTag(num: number): boolean {
  return Number.isInteger(num * 2);
}

/**
 * Validiert Anlage- und Bearbeitungsdaten fuer Urlaubskonten (#123):
 * verhindert stilles Senden von 0 bei leerem Jahresanspruch, prueft
 * Plausibilitaetsgrenzen (0..365 Tage in halben Tagen, #226),
 * Datumsreihenfolge und Vertreter-Ausschluss.
 */
export function validateUrlaubskontoInput(
  input: UrlaubskontoFormInput,
): UrlaubskontoValidationResult {
  if (!input.userId) {
    return { ok: false, error: 'Bitte Mitarbeiter wählen.' };
  }

  const anspruch = parseStrictTage(input.anspruchStr);
  if (anspruch === null) {
    return {
      ok: false,
      error: 'Bitte Jahresanspruch angeben (Pflichtfeld, 0 bis 365 Tage).',
    };
  }
  if (Number.isNaN(anspruch) || anspruch < 0 || anspruch > 365) {
    return {
      ok: false,
      error: 'Jahresanspruch muss zwischen 0 und 365 Tagen liegen.',
    };
  }
  if (!istHalberTag(anspruch)) {
    return {
      ok: false,
      error: 'Jahresanspruch muss in halben Tagen angegeben werden (z. B. 28 oder 28,5).',
    };
  }

  const uebertragRaw = input.uebertragStr.trim();
  let uebertrag = 0;
  if (!uebertragRaw) {
    if (input.uebertragRequired) {
      return {
        ok: false,
        error: 'Bitte Übertrag angeben (0 bis 365 Tage).',
      };
    }
  } else {
    const parsedUebertrag = parseStrictTage(uebertragRaw);
    if (parsedUebertrag === null || Number.isNaN(parsedUebertrag) || parsedUebertrag < 0 || parsedUebertrag > 365) {
      return {
        ok: false,
        error: 'Übertrag muss zwischen 0 und 365 Tagen liegen.',
      };
    }
    if (!istHalberTag(parsedUebertrag)) {
      return {
        ok: false,
        error: 'Übertrag muss in halben Tagen angegeben werden (z. B. 4 oder 4,5).',
      };
    }
    uebertrag = parsedUebertrag;
  }

  const eintritt = input.eintrittsdatum.trim() || null;
  const austritt = input.austrittsdatum.trim() || null;
  if (eintritt && austritt && austritt < eintritt) {
    return {
      ok: false,
      error: 'Austrittsdatum darf nicht vor dem Eintrittsdatum liegen.',
    };
  }

  const vertreter = input.vertreterId.trim() || null;
  if (vertreter && vertreter === input.userId) {
    return {
      ok: false,
      error: 'Vertreter darf nicht dieselbe Person sein.',
    };
  }

  const notiz = input.notiz?.trim() || null;
  if (notiz && notiz.length > 500) {
    return {
      ok: false,
      error: 'Notiz darf höchstens 500 Zeichen lang sein.',
    };
  }

  return {
    ok: true,
    values: {
      jahresanspruch_tage: anspruch,
      uebertrag_tage: uebertrag,
      vertreter_id: vertreter,
      eintrittsdatum: eintritt,
      austrittsdatum: austritt,
      notiz,
    },
  };
}

export function sortKontenByName(
  items: KontoMitStand[],
  nameLookup?: Map<string, string>,
): KontoMitStand[] {
  return [...items].sort((a, b) => {
    const nameA = a.konto.mitarbeiter_name || nameLookup?.get(a.konto.user_id) || a.konto.user_id;
    const nameB = b.konto.mitarbeiter_name || nameLookup?.get(b.konto.user_id) || b.konto.user_id;
    return nameA.localeCompare(nameB, 'de');
  });
}
