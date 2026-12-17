/**
 * Filter einer gespeicherten Planer-Ansicht.
 * „abwesend“ war kein Einsatz-Status, sondern eine Vermischung mit den
 * Abwesenheiten, und ist als Statusfilter entfallen — alte Ansichten werden
 * beim Laden bereinigt, statt am Server (422) zu scheitern.
 */
import type { BoardFilter, EinsatzStatus } from '../../services/planungstafelService';

const STATUSSE: ReadonlySet<string> = new Set<EinsatzStatus>(['geplant', 'bestaetigt', 'abgesagt']);

/** Der Filter-Teil einer Ansicht; ohne brauchbaren Filter `undefined`. */
export function filterAusAnsicht(
  konfig: Record<string, unknown> | null | undefined,
): BoardFilter | undefined {
  const raw = konfig?.filter;
  if (typeof raw !== 'object' || raw === null || Array.isArray(raw)) return undefined;
  const { status, ...ohneStatus } = raw as BoardFilter;
  return status === undefined || STATUSSE.has(status) ? (raw as BoardFilter) : ohneStatus;
}
