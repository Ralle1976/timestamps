/**
 * Reine Regeln des Wunschberichts: Was gehört zur Quelle, was ist gültig und
 * wie sieht die Anfrage aus, die das Backend bekommt. Keine Requests.
 */
import type {
  WunschberichtFilter,
  WunschberichtKatalog,
  WunschberichtOperator,
  WunschberichtOperatorInfo,
  WunschberichtQuelle,
  WunschberichtSpec,
  WunschberichtSpalteInfo,
} from '../../services/analyticsService';
import { heuteString } from '../../utils/planung';
import { MAX_ZEITRAUM_TAGE, anzahlTage, pruefeZeitraum, verschiebeTag } from '../../utils/zeitraum';

/** Welcher Schritt einen Fehler gemeldet hat; entscheidet, wo er steht */
export type FehlerQuelle = 'katalog' | 'berechnen' | 'export' | null;

const STANDARD_TAGE = 30;

/** Spalten, mit denen ein neuer Bericht beginnt: eine Zeile, die etwas erzählt */
const VORGABE: Record<WunschberichtQuelle, string[]> = {
  buchungen: ['mitarbeiter', 'tag', 'auftrag', 'kunde', 'dauer_stunden'],
  stempelungen: ['mitarbeiter', 'tag', 'typ', 'zeit', 'herkunft'],
};

/** Maximal gruppiert das Backend in einer Anfrage */
export const MAX_GRUPPEN = 6;

export function standardSpec(): WunschberichtSpec {
  return {
    quelle: 'buchungen',
    spalten: [],
    filter: [],
    gruppiere_nach: [],
    von: verschiebeTag(heuteString(), -STANDARD_TAGE),
    bis: heuteString(),
  };
}

export function verfuegbareSpalten(
  katalog: WunschberichtKatalog,
  quelle: WunschberichtQuelle
): WunschberichtSpalteInfo[] {
  return katalog.spalten.filter((spalte) => spalte.quellen.includes(quelle));
}

export function vorgabeSpalten(katalog: WunschberichtKatalog, quelle: WunschberichtQuelle): string[] {
  const erlaubt = new Set(verfuegbareSpalten(katalog, quelle).map((spalte) => spalte.key));
  return VORGABE[quelle].filter((key) => erlaubt.has(key));
}

export function operatorenFuer(
  katalog: WunschberichtKatalog | null,
  spalte: string
): WunschberichtOperatorInfo[] {
  if (!katalog) return [];
  const art = katalog.spalten.find((s) => s.key === spalte)?.art;
  const erlaubt = art ? katalog.operatoren_je_art[art] : undefined;
  if (!erlaubt) return [];
  return katalog.operatoren.filter((operator) => erlaubt.includes(operator.key));
}

export function ersterOperator(katalog: WunschberichtKatalog | null, spalte: string): WunschberichtOperator {
  // Der Katalog nennt nur Operatoren, die die API kennt
  const erster = operatorenFuer(katalog, spalte)[0]?.key as WunschberichtOperator | undefined;
  return erster ?? 'eq';
}

export function neuerFilter(katalog: WunschberichtKatalog, quelle: WunschberichtQuelle): WunschberichtFilter {
  const spalte = verfuegbareSpalten(katalog, quelle)[0]?.key ?? '';
  return { spalte, operator: ersterOperator(katalog, spalte) };
}

/** Wie viele Werte ein Operator verlangt: 0 (ist leer), 1, 2 (zwischen) oder eine Liste */
export function werteAnzahl(katalog: WunschberichtKatalog | null, operator: string): number {
  return katalog?.operatoren.find((o) => o.key === operator)?.werte ?? 1;
}

function spaltenName(katalog: WunschberichtKatalog | null, key: string): string {
  return katalog?.spalten.find((s) => s.key === key)?.label ?? key;
}

function operatorName(katalog: WunschberichtKatalog | null, operator: string): string {
  return katalog?.operatoren.find((o) => o.key === operator)?.label ?? operator;
}

import type { WunschberichtDropNotice } from '../../utils/logikAudit';

export function passeQuelleAnMitHinweis(
  spec: WunschberichtSpec,
  katalog: WunschberichtKatalog | null,
  fromQuelle?: WunschberichtQuelle,
): { spec: WunschberichtSpec; dropped: WunschberichtDropNotice | null } {
  if (!katalog) return { spec, dropped: null };
  const angebot = verfuegbareSpalten(katalog, spec.quelle);
  const erlaubt = new Set(angebot.map((spalte) => spalte.key));
  const aggregate = new Set(angebot.filter((spalte) => spalte.aggregate).map((spalte) => spalte.key));
  const gruppiere_nach = spec.gruppiere_nach.filter((key) => erlaubt.has(key));
  const bleibt = spec.spalten.filter(
    (key) => erlaubt.has(key) && (gruppiere_nach.length > 0 || !aggregate.has(key))
  );
  const keptFilter = spec.filter.filter((regel) => erlaubt.has(regel.spalte));

  const droppedColumns = spec.spalten
    .filter((key) => !bleibt.includes(key))
    .map((key) => spaltenName(katalog, key));
  const droppedGroupings = spec.gruppiere_nach
    .filter((key) => !gruppiere_nach.includes(key))
    .map((key) => spaltenName(katalog, key));
  const droppedFilters = spec.filter
    .filter((regel) => !erlaubt.has(regel.spalte))
    .map((regel) => spaltenName(katalog, regel.spalte));

  const nextSpec: WunschberichtSpec = {
    ...spec,
    spalten: bleibt.length > 0 ? bleibt : vorgabeSpalten(katalog, spec.quelle),
    gruppiere_nach,
    filter: keptFilter,
  };

  const hasDrops =
    droppedColumns.length > 0 || droppedGroupings.length > 0 || droppedFilters.length > 0;

  return {
    spec: nextSpec,
    dropped: hasDrops
      ? {
          fromQuelle: fromQuelle === 'stempelungen' ? 'Stempelungen' : fromQuelle === 'buchungen' ? 'Buchungen' : 'vorherige Quelle',
          toQuelle: spec.quelle === 'stempelungen' ? 'Stempelungen' : 'Buchungen',
          droppedColumns: Array.from(new Set(droppedColumns)),
          droppedGroupings: Array.from(new Set(droppedGroupings)),
          droppedFilters: Array.from(new Set(droppedFilters)),
        }
      : null,
  };
}

/** Entfernt beim Quellenwechsel alles, was es in der neuen Quelle nicht gibt. */
export function passeQuelleAn(spec: WunschberichtSpec, katalog: WunschberichtKatalog | null): WunschberichtSpec {
  return passeQuelleAnMitHinweis(spec, katalog).spec;
}

/**
 * Die Anfrage, die das Backend bekommt:
 * Bei einer Gruppierung bilden die Gruppierungsspalten die Zeilen, dazu kommen nur
 * Zusammenfassungen (Anzahl, Summen …). Listenwerte werden erst hier getrennt -
 * im Formular bleibt eine Liste ein Text, sonst könnte man kein Komma tippen.
 * Spalten stehen in Katalogreihenfolge.
 */
export function anfrageSpec(spec: WunschberichtSpec, katalog: WunschberichtKatalog | null): WunschberichtSpec {
  if (!katalog) return spec;
  const folge = new Map(katalog.spalten.map((spalte, index) => [spalte.key, index]));
  const nachKatalog = (a: string, b: string) => (folge.get(a) ?? 0) - (folge.get(b) ?? 0);
  const spalten =
    spec.gruppiere_nach.length > 0
      ? [
          ...spec.gruppiere_nach,
          ...spec.spalten
            .filter((key) => katalog.spalten.find((s) => s.key === key)?.aggregate)
            .sort(nachKatalog),
        ]
      : [...spec.spalten].sort(nachKatalog);
  return {
    ...spec,
    spalten,
    filter: spec.filter.map((regel) => {
      if (werteAnzahl(katalog, regel.operator) !== 3 || Array.isArray(regel.wert)) return regel;
      const teile = String(regel.wert ?? '')
        .split(',')
        .map((teil) => teil.trim())
        .filter(Boolean);
      return { ...regel, wert: teile };
    }),
  };
}

/** Klartext, wenn die Anfrage nicht trägt; null heißt gültig. */
export function pruefeSpec(spec: WunschberichtSpec, katalog: WunschberichtKatalog | null): string | null {
  if (spec.spalten.length === 0) return 'Mindestens eine Spalte wählen.';
  const zeitraum = pruefeZeitraum(spec.von, spec.bis, katalog?.max_zeitraum_tage ?? MAX_ZEITRAUM_TAGE);
  if (zeitraum) return zeitraum;

  const aggregate = new Set(katalog?.spalten.filter((s) => s.aggregate).map((s) => s.key) ?? []);
  const gruppiert = spec.gruppiere_nach.length > 0;
  if (!gruppiert && spec.spalten.some((key) => aggregate.has(key))) {
    return 'Anzahl, Summen und Mittelwerte brauchen eine Gruppierung („Gruppieren nach“).';
  }
  if (gruppiert) {
    const fremd = spec.spalten.filter((key) => !aggregate.has(key) && !spec.gruppiere_nach.includes(key));
    if (fremd.length > 0) {
      const namen = fremd.map((key) => spaltenName(katalog, key)).join(', ');
      return `Bei einer Gruppierung müssen diese Spalten auch zur Gruppierung gehören: ${namen}.`;
    }
  }
  for (const [index, regel] of spec.filter.entries()) {
    const meldung = pruefeFilter(regel, katalog);
    if (meldung) return `Filter ${index + 1}${meldung}`;
  }
  return null;
}

function pruefeFilter(regel: WunschberichtFilter, katalog: WunschberichtKatalog | null): string | null {
  if (!regel.spalte) return ': Spalte wählen.';
  const anzahl = werteAnzahl(katalog, regel.operator);
  if (anzahl === 0) return null;
  const name = `${spaltenName(katalog, regel.spalte)} ${operatorName(katalog, regel.operator)}`;
  if (!hatWert(regel.wert)) return ` (${name}): Wert eingeben.`;
  if (anzahl === 2 && !hatWert(regel.wert_2)) return ` (${name}): zweite Grenze eingeben.`;
  return null;
}

/** Leer ist: fehlend, nur Freizeichen oder eine Liste ohne Eintrag */
function hatWert(wert: WunschberichtFilter['wert'] | WunschberichtFilter['wert_2']): boolean {
  if (Array.isArray(wert)) return wert.length > 0 && wert.every((teil) => hatWert(teil));
  return wert !== undefined && wert !== null && String(wert).trim() !== '';
}

export function gleicheSpec(a: WunschberichtSpec, b: WunschberichtSpec): boolean {
  const gleich = (x: string[], y: string[]) => x.length === y.length && x.every((teil, i) => teil === y[i]);
  return (
    a.quelle === b.quelle &&
    a.von === b.von &&
    a.bis === b.bis &&
    gleich(a.spalten, b.spalten) &&
    gleich(a.gruppiere_nach, b.gruppiere_nach) &&
    JSON.stringify(a.filter) === JSON.stringify(b.filter)
  );
}

/** Zeitraum als Text für das Formular: „31 / 366 Tage“; ohne gültiges Datum ein Gedankenstrich */
export function tagesText(von: string, bis: string, maxTage: number): string {
  if (!von || !bis) return '—';
  const tage = anzahlTage(von, bis);
  return Number.isNaN(tage) || tage <= 0 ? '—' : `${tage} / ${maxTage} Tage`;
}

