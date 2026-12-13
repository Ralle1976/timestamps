/**
 * Work statistics derived from time entry history.
 *
 * Es gibt keine /stats- oder /duration-Endpoints im Backend — alle Werte
 * werden client-seitig aus GET /zeiterfassung/history abgeleitet
 * (Anzeige-Ableitung, nicht Abrechnungsgrundlage).
 *
 * Modell pro Tag (chronologisch): kommen/dienstgang öffnet ein
 * Arbeitssegment, pause_start schließt es und öffnet eine Pause,
 * pause_ende schließt die Pause und öffnet ein neues Arbeitssegment,
 * gehen schließt alles. Offene Segmente werden für den laufenden Tag
 * bis "jetzt" gezählt; für vergangene Tage bis zum letzten Event des
 * Tages (keine Schätzung vergangener Tage).
 */

import { format, startOfMonth, startOfWeek } from 'date-fns';
import { de } from 'date-fns/locale';
import type { ZeitEntry, DashboardStats } from '../types';

export type ClockStatus = 'checked_in' | 'checked_out' | 'on_break';

function byTimestampAsc(a: ZeitEntry, b: ZeitEntry): number {
  return new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime();
}

function byTimestampDesc(a: ZeitEntry, b: ZeitEntry): number {
  return new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime();
}

/** Stempel-Status aus dem jüngsten Eintrag ableiten */
export function deriveCurrentStatus(entries: ZeitEntry[]): ClockStatus {
  const last = [...entries].sort(byTimestampDesc)[0];
  if (!last) return 'checked_out';
  switch (last.typ) {
    case 'gehen':
      return 'checked_out';
    case 'pause_start':
      return 'on_break';
    default:
      // kommen, dienstgang, pause_ende
      return 'checked_in';
  }
}

export interface DayStats {
  workMinutes: number;
  pauseMinutes: number;
}

/** Netto-Arbeits-/Pausenminuten eines Tages (Einträge dieses Tages, gemischt sortiert) */
export function computeDayStats(dayEntries: ZeitEntry[], closeAt: Date): DayStats {
  let workMs = 0;
  let pauseMs = 0;
  let workStart: number | null = null;
  let pauseStart: number | null = null;

  for (const entry of [...dayEntries].sort(byTimestampAsc)) {
    const t = new Date(entry.timestamp).getTime();
    switch (entry.typ) {
      case 'kommen':
      case 'dienstgang':
        if (workStart === null) workStart = t;
        break;
      case 'pause_start':
        if (workStart !== null) {
          workMs += t - workStart;
          workStart = null;
        }
        if (pauseStart === null) pauseStart = t;
        break;
      case 'pause_ende':
        if (pauseStart !== null) {
          pauseMs += t - pauseStart;
          pauseStart = null;
        }
        if (workStart === null) workStart = t;
        break;
      case 'gehen':
        if (workStart !== null) {
          workMs += t - workStart;
          workStart = null;
        }
        if (pauseStart !== null) {
          pauseMs += t - pauseStart;
          pauseStart = null;
        }
        break;
    }
  }

  // Offene Segmente nur für den laufenden Tag bis jetzt zählen
  const closeTs = closeAt.getTime();
  if (workStart !== null) workMs += Math.max(0, closeTs - workStart);
  if (pauseStart !== null) pauseMs += Math.max(0, closeTs - pauseStart);

  return { workMinutes: workMs / 60000, pauseMinutes: pauseMs / 60000 };
}

function groupByDay(entries: ZeitEntry[]): Map<string, ZeitEntry[]> {
  const days = new Map<string, ZeitEntry[]>();
  for (const entry of entries) {
    const key = format(new Date(entry.timestamp), 'yyyy-MM-dd');
    const list = days.get(key);
    if (list) {
      list.push(entry);
    } else {
      days.set(key, [entry]);
    }
  }
  return days;
}

/**
 * Fenstermarken der Statistik: heute, Monatsanfang, Wochenanfang
 * (Montag-Start wie date-fns de) und der fruehere der beiden Anfaenge.
 *
 * Der fruehere Anfang ist der Ladebereich: am Monatsanfang beginnt die
 * Woche vor dem Monatsanfang. Laedt man nur ab Monatsanfang, fehlen die
 * Tage der vorigen Woche in der Wochenstatistik (week_hours unterzaehlt).
 */
export function statistik_fenster(now = new Date()) {
  const todayKey = format(now, 'yyyy-MM-dd');
  const monthStart = format(startOfMonth(now), 'yyyy-MM-dd');
  const weekStart = format(startOfWeek(now, { locale: de }), 'yyyy-MM-dd');
  return {
    todayKey,
    monthStart,
    weekStart,
    von: monthStart < weekStart ? monthStart : weekStart,
  };
}

/**
 * Dashboard-Statistiken aus einem Monats-Fenster von History-Einträgen
 * ableiten (heute/Woche/Monat, Woche = Montag-Start wie date-fns de).
 */
export function computeDashboardStats(entries: ZeitEntry[], now = new Date()): DashboardStats {
  const { todayKey, weekStart, monthStart } = statistik_fenster(now);

  let todayMinutes = 0;
  let todayWorkMinutes = 0;
  let todayPauseMinutes = 0;
  let weekMinutes = 0;
  let monthMinutes = 0;

  for (const [dayKey, dayEntries] of groupByDay(entries)) {
    const dayDate = new Date(`${dayKey}T00:00:00`);
    const isToday = dayKey === todayKey;
    // Vergangene Tage: offene Segmente bis zum letzten Event schließen
    const sorted = [...dayEntries].sort(byTimestampAsc);
    const closeAt = isToday
      ? now
      : new Date(sorted[sorted.length - 1]?.timestamp ?? dayDate);

    const stats = computeDayStats(dayEntries, closeAt);

    if (isToday) {
      todayMinutes = stats.workMinutes;
      todayWorkMinutes = stats.workMinutes;
      todayPauseMinutes = stats.pauseMinutes;
    }
    // dayKey, weekStart und monthStart sind 'yyyy-MM-dd' - der Vergleich
    // der Tagesmarken genügt und ist unabhaengig von der Zeitzone.
    if (dayKey >= weekStart) weekMinutes += stats.workMinutes;
    if (dayKey >= monthStart) monthMinutes += stats.workMinutes;
  }

  return {
    today_hours: todayMinutes / 60,
    today_work_hours: todayWorkMinutes / 60,
    today_pause_hours: todayPauseMinutes / 60,
    week_hours: weekMinutes / 60,
    month_hours: monthMinutes / 60,
    current_status: deriveCurrentStatus(entries),
  };
}
