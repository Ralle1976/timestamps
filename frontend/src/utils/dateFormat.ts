/**
 * Date and Time Formatting Utilities
 * Uses date-fns for consistent date/time handling
 */

import { format, formatDistance, formatRelative, isValid, parseISO, differenceInMinutes } from 'date-fns';
import { de } from 'date-fns/locale';

/**
 * Parse a date input into a valid Date object, or return null for missing/invalid values.
 */
export function parseValidDate(date: string | Date | null | undefined): Date | null {
  if (date === null || date === undefined || date === '') {
    return null;
  }
  const dateObj = typeof date === 'string' ? parseISO(date) : date;
  return dateObj instanceof Date && isValid(dateObj) ? dateObj : null;
}

/**
 * Format a date to German locale string
 * @param date - Date string or Date object
 * @param formatString - date-fns format string (default: 'dd.MM.yyyy')
 * @param fallback - Returned when date is missing or invalid (default: '—')
 */
export function formatDate(
  date: string | Date | null | undefined,
  formatString: string = 'dd.MM.yyyy',
  fallback: string = '—'
): string {
  const dateObj = parseValidDate(date);
  if (!dateObj) return fallback;
  return format(dateObj, formatString, { locale: de });
}

/**
 * Format a time to German locale string
 * @param date - Date string or Date object
 * @param formatString - date-fns format string (default: 'HH:mm')
 * @param fallback - Returned when date is missing or invalid (default: '—')
 */
export function formatTime(
  date: string | Date | null | undefined,
  formatString: string = 'HH:mm',
  fallback: string = '—'
): string {
  const dateObj = parseValidDate(date);
  if (!dateObj) return fallback;
  return format(dateObj, formatString, { locale: de });
}

/**
 * Format a datetime to German locale string
 * @param date - Date string or Date object
 * @param formatString - date-fns format string (default: 'dd.MM.yyyy HH:mm')
 * @param fallback - Returned when date is missing or invalid (default: '—')
 */
export function formatDateTime(
  date: string | Date | null | undefined,
  formatString: string = 'dd.MM.yyyy HH:mm',
  fallback: string = '—'
): string {
  const dateObj = parseValidDate(date);
  if (!dateObj) return fallback;
  return format(dateObj, formatString, { locale: de });
}

/**
 * Format a date relative to now (e.g., "vor 2 Stunden")
 * @param date - Date string or Date object
 * @param fallback - Returned when date is missing or invalid (default: '—')
 */
export function formatRelativeDate(
  date: string | Date | null | undefined,
  fallback: string = '—'
): string {
  const dateObj = parseValidDate(date);
  if (!dateObj) return fallback;
  return formatDistance(dateObj, new Date(), { addSuffix: true, locale: de });
}

/**
 * Format a date relative with context (e.g., "gestern um 14:30")
 * @param date - Date string or Date object
 * @param fallback - Returned when date is missing or invalid (default: '—')
 */
export function formatRelativeDateTime(
  date: string | Date | null | undefined,
  fallback: string = '—'
): string {
  const dateObj = parseValidDate(date);
  if (!dateObj) return fallback;
  return formatRelative(dateObj, new Date(), { locale: de });
}

/**
 * Calculate duration between two dates in minutes
 * @param start - Start date
 * @param end - End date (default: now)
 */
export function calculateDurationMinutes(start: string | Date, end?: string | Date): number {
  const startObj = typeof start === 'string' ? parseISO(start) : start;
  const endObj = end ? (typeof end === 'string' ? parseISO(end) : end) : new Date();
  return differenceInMinutes(endObj, startObj);
}

/**
 * Calculate duration between two dates in hours
 * @param start - Start date
 * @param end - End date (default: now)
 */
export function calculateDurationHours(start: string | Date, end?: string | Date): number {
  const minutes = calculateDurationMinutes(start, end);
  return Math.round((minutes / 60) * 100) / 100; // Round to 2 decimal places
}

/**
 * Format duration in minutes to human-readable string
 * @param minutes - Duration in minutes
 */
export function formatDuration(minutes: number): string {
  const totalMinutes = Math.max(0, Math.round(minutes));
  const hours = Math.floor(totalMinutes / 60);
  const mins = totalMinutes % 60;

  if (hours === 0) {
    return `${mins} Min`;
  }

  if (mins === 0) {
    return `${hours} Std`;
  }

  return `${hours} Std ${mins} Min`;
}

/**
 * Format hours to human-readable string
 * @param hours - Duration in hours (can be decimal)
 */
export function formatHours(hours: number): string {
  // Erst auf Gesamtminuten runden, dann aufteilen: sonst kann die
  // Rundung 60 Minuten ergeben ("1 Std 60 Min" bei 1.999 Stunden).
  const totalMinutes = Math.max(0, Math.round(hours * 60));
  const wholeHours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;

  if (minutes === 0) {
    return `${wholeHours} Std`;
  }

  return `${wholeHours} Std ${minutes} Min`;
}

/**
 * Check if a date is today
 * @param date - Date string or Date object
 */
export function isToday(date: string | Date): boolean {
  const dateObj = typeof date === 'string' ? parseISO(date) : date;
  const today = new Date();
  return format(dateObj, 'yyyy-MM-dd') === format(today, 'yyyy-MM-dd');
}

/**
 * Get start of today
 */
export function getStartOfToday(): Date {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  return today;
}

/**
 * Get end of today
 */
export function getEndOfToday(): Date {
  const today = new Date();
  today.setHours(23, 59, 59, 999);
  return today;
}

/**
 * Local date as ISO day string (yyyy-MM-dd) — NOT toISOString(), das
 * liefert UTC und verschiebt Tagesgrenzen (Backend nutzt Europe/Berlin).
 */
export function toDateString(date: Date): string {
  return format(date, 'yyyy-MM-dd', { locale: de });
}
