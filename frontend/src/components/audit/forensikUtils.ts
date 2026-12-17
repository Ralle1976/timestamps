/**
 * Reine Hilfen der Forensik-Zeitachse: Formen der Anomalie-Marker, Klartexte,
 * Gruppierung nach Tag und der Vergleich des Filters. Keine Requests.
 *
 * Ein Marker trägt sein Gewicht drei fach: als Form (Achteck, Dreieck, Kreis),
 * als Farbe über Design-Tokens und als Text. Nie nur Farbe.
 */
import { format, parseISO } from 'date-fns';
import { de } from 'date-fns/locale';
import { AlertOctagon, AlertTriangle, Info } from 'lucide-react';
import type { ForensikAnomalie, ForensikEreignis } from '../../services/auditService';
import { heuteString } from '../../utils/planung';
import { verschiebeTag } from '../../utils/zeitraum';

/** Ereignisse je Suche; das Backend meldet, wenn eine Quelle mehr hatte */
export const LIMIT = 200;

export const FORENSIK_TYPEN: ReadonlyArray<{ value: ForensikEreignis['typ']; label: string }> = [
  { value: 'stempel', label: 'Stempel' },
  { value: 'storno', label: 'Storno' },
  { value: 'korrektur', label: 'Korrekturantrag' },
  { value: 'entscheidung', label: 'Entscheidung' },
  { value: 'satz', label: 'Lohnsatz' },
  { value: 'zeitmodell', label: 'Zeitmodell' },
  { value: 'stammdaten', label: 'Stammdaten' },
  { value: 'vier_augen', label: '4-Augen-Freigabe' },
  { value: 'konto', label: 'Kontobewegung' },
  { value: 'aenderung', label: 'Sonstige Änderung' },
  { value: 'abschluss', label: 'Monatsabschluss' },
];

export const TYP_LABEL: Record<ForensikEreignis['typ'], string> = Object.fromEntries(
  FORENSIK_TYPEN.map((t) => [t.value, t.label])
) as Record<ForensikEreignis['typ'], string>;

export type ForensikGrad = ForensikAnomalie['grad'];

interface MarkerForm {
  icon: React.ComponentType<{ className?: string }>;
  /** Schichtkante, Rahmen und Grund der Markierung */
  flaeche: string;
  iconKlasse: string;
  badge: string;
}

export const GRAD_FORM: Record<ForensikGrad, MarkerForm> = {
  hoch: {
    icon: AlertOctagon,
    flaeche: 'zr-schichtkante-blockiert border-danger-600/30 bg-danger-50',
    iconKlasse: 'text-danger-600',
    badge: 'border-danger-600/40 text-danger-600',
  },
  mittel: {
    icon: AlertTriangle,
    flaeche: 'zr-schichtkante-pause border-warning-600/30 bg-warning-50',
    iconKlasse: 'text-warning-600',
    badge: 'border-warning-600/40 text-warning-600',
  },
  niedrig: {
    icon: Info,
    flaeche: 'zr-schichtkante-akzent border-ink-border bg-surface-sunken',
    iconKlasse: 'text-primary-ink',
    badge: 'border-ink-border text-ink-muted',
  },
};

/** Reihenfolge der Gewichte: je kleiner, je schwerer */
export const GRAD_FOLGE: Record<ForensikGrad, number> = { hoch: 0, mittel: 1, niedrig: 2 };

/** Das höchste Gewicht eines Ereignisses; null ohne Fund. */
export function hoechsterGrad(anomalien: ForensikAnomalie[]): ForensikGrad | null {
  return anomalien.reduce<ForensikGrad | null>(
    (bisher, fund) =>
      bisher === null || GRAD_FOLGE[fund.grad] < GRAD_FOLGE[bisher] ? fund.grad : bisher,
    null
  );
}

/** Rahmen der Ereigniskarte nach dem höchsten Gewicht, damit Auffälligkeiten beim Scrollen ins Auge fallen. */
export function kartenRahmen(grad: ForensikGrad | null): string {
  if (grad === 'hoch') return 'border-danger-600/50';
  if (grad === 'mittel') return 'border-warning-600/50';
  if (grad === 'niedrig') return 'border-primary-600/40';
  return 'border-ink-border';
}

/** Lesbarer Name und Erklärung je Fundart; das Gewicht legt die Regel im Backend fest. */
export const ANOMALIE_TEXT: Record<string, { label: string; grad: ForensikGrad; erklaerung: string }> = {
  NACH_FESTSCHREIBUNG: {
    label: 'Nach Festschreibung',
    grad: 'hoch',
    erklaerung: 'Erfasst, nachdem der Monat der Änderung bereits festgeschrieben war.',
  },
  RUECKWIRKEND: {
    label: 'Rückwirkend',
    grad: 'mittel',
    erklaerung: 'Wirksam ab liegt weit vor dem Zeitpunkt der Erfassung.',
  },
  SPAET_ERFASST: {
    label: 'Spät erfasst',
    grad: 'mittel',
    erklaerung: 'Manuell nachgetragen, lange nach der eigentlichen Stempelzeit.',
  },
  DRIFT_SPITZE: {
    label: 'Drift-Spitze',
    grad: 'mittel',
    erklaerung: 'Die Geräte-Uhr weicht deutlich von der Serverzeit ab.',
  },
  NACHTSTEMPEL: {
    label: 'Nachtstempel',
    grad: 'niedrig',
    erklaerung: 'Gestempelt zwischen 23 und 4 Uhr – kann eine legale Nachtschicht sein.',
  },
  EIGENENTSCHEID: {
    label: 'Eigenentscheid',
    grad: 'hoch',
    erklaerung: 'Der eigene Korrekturantrag wurde selbst entschieden.',
  },
  HAEUFUNG_STORNO: {
    label: 'Storno-Häufung',
    grad: 'mittel',
    erklaerung: 'Mehrere Stornos derselben Person in kurzer Folge.',
  },
  HAEUFUNG_KORREKTUREN: {
    label: 'Korrektur-Häufung',
    grad: 'mittel',
    erklaerung: 'Viele Korrekturanträge für eine Person im selben Monat.',
  },
};

export function fundLabel(code: string): string {
  return ANOMALIE_TEXT[code]?.label ?? code;
}

export function fundGrad(code: string): ForensikGrad {
  return ANOMALIE_TEXT[code]?.grad ?? 'mittel';
}

/** Schlüssel aus der Antwort in Prüfersprache; unbekannte stehen roh, damit nichts verschwiegen wird. */
export const SCHWELLEN_LABEL: Record<string, string> = {
  rueckwirkend_tage: 'Rückwirkend ab (Tage)',
  spaet_erfasst_stunden: 'Spät erfasst ab (Stunden)',
  drift_standard_sec: 'Uhrenabweichung, Standard (Sekunden)',
  drift_sec: 'Uhrenabweichung, gültig (Sekunden)',
  nachtstempel_von_stunde: 'Nachtstempel ab (Uhr)',
  nachtstempel_bis_stunde: 'Nachtstempel bis (Uhr)',
  haeufung_storno_anzahl: 'Storno-Häufung ab (Stornos)',
  haeufung_storno_minuten: 'Storno-Häufung innerhalb (Minuten)',
  haeufung_korrekturen_anzahl: 'Korrektur-Häufung ab (Anträgen)',
};

export interface ForensikFilter {
  von: string;
  bis: string;
  mitarbeiterId: string;
  /** leer heißt: alle Ereignistypen */
  typen: string[];
  nurAnomalien: boolean;
}

export function standardFilter(): ForensikFilter {
  return {
    von: verschiebeTag(heuteString(), -30),
    bis: heuteString(),
    mitarbeiterId: '',
    typen: [],
    nurAnomalien: false,
  };
}

export function gleicherFilter(a: ForensikFilter, b: ForensikFilter): boolean {
  return (
    a.von === b.von &&
    a.bis === b.bis &&
    a.mitarbeiterId === b.mitarbeiterId &&
    a.nurAnomalien === b.nurAnomalien &&
    a.typen.length === b.typen.length &&
    a.typen.every((typ) => b.typen.includes(typ))
  );
}

export interface TagGruppe {
  label: string;
  ereignisse: ForensikEreignis[];
}

/** Gruppiert die Zeitachse nach Tag der Erfassung, neuester Tag zuerst; innerhalb eines Tags zählt die Reihenfolge der Antwort. */
export function gruppierenNachTag(ereignisse: ForensikEreignis[]): TagGruppe[] {
  const nachTag = new Map<string, ForensikEreignis[]>();
  for (const ereignis of ereignisse) {
    const tag = format(parseISO(ereignis.zeitpunkt), 'yyyy-MM-dd', { locale: de });
    const liste = nachTag.get(tag);
    if (liste) liste.push(ereignis);
    else nachTag.set(tag, [ereignis]);
  }
  return [...nachTag.entries()]
    .sort(([a], [b]) => b.localeCompare(a))
    .map(([tag, liste]) => ({
      label: format(parseISO(tag), 'EEEE, dd.MM.yyyy', { locale: de }),
      ereignisse: liste,
    }));
}
