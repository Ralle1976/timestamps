/**
 * Ansichtsmodell von /meine-termine (pur, ohne DOM/React): Zeitfenster je
 * Ansicht, Gruppierung nach Tagen und die je Status erlaubten Aktionen.
 */

import {
  addDays,
  addMonths,
  addWeeks,
  endOfDay,
  endOfMonth,
  endOfWeek,
  format,
  isValid,
  parseISO,
  startOfDay,
  startOfMonth,
  startOfWeek,
} from 'date-fns';
import { de } from 'date-fns/locale';
import type { Termin } from '../types/planung';
import type { ClockInRequest } from '../types/api';
import { formatDate, formatTime } from './dateFormat';
import type { ClockStatus } from './workStats';

export type TerminAnsicht = 'tag' | 'woche' | 'monat';

export const ANSICHT_LABEL: Record<TerminAnsicht, string> = {
  tag: 'Tag',
  woche: 'Woche',
  monat: 'Monat',
};

/** Beschriftung der Vor-/Zurück-Schaltflächen: { zurueck, vor }. */
export const ANSICHT_SCHRITT: Record<TerminAnsicht, { zurueck: string; vor: string }> = {
  tag: { zurueck: 'Vorheriger Tag', vor: 'Nächster Tag' },
  woche: { zurueck: 'Vorherige Woche', vor: 'Nächste Woche' },
  monat: { zurueck: 'Vorheriger Monat', vor: 'Nächster Monat' },
};

export interface AnsichtFenster {
  /** Erste und letzte Ortssekunde des Zeitraums — als Query ISO-8601 UTC. */
  von: Date;
  bis: Date;
  /** z. B. „07.12. – 13.12.2026". */
  label: string;
}

function zeitraumLabel(von: Date, bis: Date): string {
  const gleichesJahr = format(von, 'yyyy') === format(bis, 'yyyy');
  const vonText = format(von, gleichesJahr ? 'dd.MM.' : 'dd.MM.yyyy', { locale: de });
  return `${vonText} – ${format(bis, 'dd.MM.yyyy', { locale: de })}`;
}

/** Kalendertag, Woche (ab Montag) oder Monat um den Stichtag. */
export function ansichtFenster(ansicht: TerminAnsicht, stichtag: Date): AnsichtFenster {
  if (ansicht === 'tag') {
    return {
      von: startOfDay(stichtag),
      bis: endOfDay(stichtag),
      label: format(stichtag, 'dd.MM.yyyy', { locale: de }),
    };
  }
  const von = ansicht === 'woche' ? startOfWeek(stichtag, { locale: de }) : startOfMonth(stichtag);
  const bis = ansicht === 'woche' ? endOfWeek(stichtag, { locale: de }) : endOfMonth(stichtag);
  return { von, bis, label: zeitraumLabel(von, bis) };
}

/** Einen Ansichtsschritt weiter (schritt = 1) oder zurück (-1). */
export function ansichtVerschieben(stichtag: Date, ansicht: TerminAnsicht, schritt: number): Date {
  if (ansicht === 'tag') return addDays(stichtag, schritt);
  if (ansicht === 'woche') return addWeeks(stichtag, schritt);
  return addMonths(stichtag, schritt);
}

/** yyyy-MM-dd eines Datumsfeldes als Stichtag; bei ungültiger Eingabe null. */
export function stichtagAusEingabe(wert: string): Date | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(wert)) return null;
  const datum = parseISO(wert);
  return isValid(datum) ? datum : null;
}

/** „07:30 – 16:00 Uhr"; endet der Termin an einem anderen Tag, steht dessen Datum davor. */
export function terminZeitText(termin: Pick<Termin, 'start' | 'ende'>): string {
  const ende = new Date(termin.ende);
  const gleicherTag = formatDate(new Date(termin.start)) === formatDate(ende);
  const endeText = gleicherTag ? formatTime(ende) : `${formatDate(ende, 'dd.MM.')} ${formatTime(ende)}`;
  return `${formatTime(new Date(termin.start))} – ${endeText} Uhr`;
}

export interface TerminGruppe {
  /** Kalendertag der Ortszeit (yyyy-MM-dd, sortierbar). */
  datum: string;
  /** z. B. „Dienstag, 08.12.2026". */
  label: string;
  termine: Termin[];
}

/** Nach Start aufsteigend, nach Kalendertag der Ortszeit gruppiert. */
export function gruppiereTermine(termine: Termin[]): TerminGruppe[] {
  const tage = new Map<string, Termin[]>();
  const sortiert = [...termine].sort(
    (a, b) => Date.parse(a.start) - Date.parse(b.start) || a.titel.localeCompare(b.titel, 'de')
  );
  for (const termin of sortiert) {
    // sortable ISO key; the label is built from it again below
    const datum = format(new Date(termin.start), 'yyyy-MM-dd');
    const liste = tage.get(datum);
    if (liste) {
      liste.push(termin);
    } else {
      tage.set(datum, [termin]);
    }
  }
  return [...tage.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([datum, liste]) => ({
      datum,
      label: format(parseISO(datum), 'EEEE, dd.MM.yyyy', { locale: de }),
      termine: liste,
    }));
}

export type StartHindernis =
  | 'abgeschlossen'
  | 'entfallen'
  | 'nicht_startbar'
  | 'ohne_auftrag'
  | 'schon_eingestempelt'
  | 'in_pause';

/** Warum „Zeiterfassung starten" nicht möglich ist — die API würde einen Fehler liefern. */
export const START_HINDERNIS_TEXT: Record<StartHindernis, string> = {
  abgeschlossen: 'Termin ist abgeschlossen.',
  entfallen: 'Termin ist entfallen.',
  nicht_startbar: 'Nur freigegebene oder bestätigte Termine können gestartet werden.',
  ohne_auftrag: 'Ohne Auftrag — Zeiterfassung über das Dashboard starten.',
  schon_eingestempelt: 'Sie sind bereits eingestempelt.',
  in_pause: 'Sie sind in der Pause — bitte zuerst die Pause beenden.',
};

export interface TerminAktionen {
  /** POST /planung/meine-termine/{id}/bestaetigen — nur aus „freigegeben". */
  bestaetigen: boolean;
  starten: boolean;
  hindernis: StartHindernis | null;
}

/**
 * Bestätigen nur aus „freigegeben". Starten braucht einen offenen Termin
 * (freigegeben oder bestätigt) mit Auftrag und eine beendete Schicht.
 */
export function terminAktionen(
  termin: Pick<Termin, 'status' | 'auftrag_id'>,
  stempelStatus: ClockStatus
): TerminAktionen {
  const bestaetigen = termin.status === 'freigegeben';
  const gesperrt = (hindernis: StartHindernis): TerminAktionen => ({ bestaetigen, starten: false, hindernis });

  if (termin.status === 'abgeschlossen' || termin.status === 'entfallen') return gesperrt(termin.status);
  if (termin.status !== 'freigegeben' && termin.status !== 'bestaetigt') return gesperrt('nicht_startbar');
  if (!termin.auftrag_id) return gesperrt('ohne_auftrag');
  if (stempelStatus === 'checked_in') return gesperrt('schon_eingestempelt');
  if (stempelStatus === 'on_break') return gesperrt('in_pause');
  return { bestaetigen, starten: true, hindernis: null };
}

/** Body des Einstempelns aus einem Termin: kommen auf dessen Auftrag und Kolonne. */
export function stempelAusTermin(termin: Pick<Termin, 'titel' | 'auftrag_id' | 'kolonne_id'>): ClockInRequest {
  return {
    typ: 'kommen',
    auftrag_id: termin.auftrag_id ?? undefined,
    kolonne_id: termin.kolonne_id ?? undefined,
    notiz: `Termin: ${termin.titel}`,
  };
}
