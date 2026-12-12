/**
 * Pure formatting helper for GoBD correction values (JSONB `{"wert": ...}` or primitives).
 */
import { formatDateTime } from '../../utils';

export function formatKorrekturWert(raw: unknown, feld: string): string {
  if (raw === null || raw === undefined || raw === '') return '—';
  const unpacked =
    typeof raw === 'object' && 'wert' in (raw as Record<string, unknown>)
      ? (raw as Record<string, unknown>).wert
      : raw;
  if (unpacked === null || unpacked === undefined || unpacked === '') return '—';
  if (feld === 'timestamp' && typeof unpacked === 'string') {
    return formatDateTime(unpacked, 'dd.MM.yyyy HH:mm');
  }
  return String(unpacked);
}
