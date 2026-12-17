/**
 * AuditTimelineList — gemeinsame Timeline-Darstellung fuer Objekt- und Bereichs-Historien.
 */
import React from 'react';
import { Link } from 'react-router-dom';
import { formatDateTime } from '../../utils';
import type { AuditLogDetail } from '../../types';
import { aktionLabel } from './auditLabels';

const KEY_LABELS: Record<string, string> = {
  flags: 'Aktive Module',
  preset: 'Branchenvorlage',
  einrichtung_abgeschlossen: 'Ersteinrichtung',
  ueberschrieben: 'Einzelanpassungen',
  mindestlohn_eur: 'Mindestlohn (€/h)',
  gaeb: 'GAEB',
  kiosk: 'Kiosk',
  kolonnen: 'Kolonnen',
  maschinen: 'Maschinen',
  stempeluhr: 'Stempeluhr',
  schichtplan: 'Schichtplan',
  zertifikate: 'Zertifikate',
  stundenzettel: 'Stundenzettel',
  auftragsbuchung: 'Auftragsbuchung',
  event_timezone: 'Einsatz-Zeitzone',
  bau_handwerk: 'Bau & Handwerk',
  buero_agentur: 'Büro & Agentur',
  einzelbetrieb: 'Einzelbetrieb',
  industrie_schicht: 'Industrie & Schichtbetrieb',
  gastro_pflege: 'Gastro & Pflege',
};

function labelForKey(key: string): string {
  return KEY_LABELS[key] ?? key.replace(/_/g, ' ');
}

function renderWertInhalt(wert: unknown): React.ReactNode {
  if (wert === null || wert === undefined) return '—';
  if (typeof wert === 'boolean') {
    return (
      <span
        className={
          wert
            ? 'inline-flex rounded bg-emerald-50 px-1.5 py-0.5 text-[11px] font-medium text-emerald-800'
            : 'inline-flex rounded bg-surface-sunken px-1.5 py-0.5 text-[11px] font-medium text-ink-muted'
        }
      >
        {wert ? 'Aktiv' : 'Aus'}
      </span>
    );
  }
  if (typeof wert === 'string') {
    return <span className="break-words">{labelForKey(wert)}</span>;
  }
  if (typeof wert === 'number') {
    return <span className="tabular-nums">{wert}</span>;
  }
  if (Array.isArray(wert)) {
    return <span className="break-words">{wert.map((v) => String(v)).join(', ') || '—'}</span>;
  }
  if (typeof wert === 'object') {
    const subEntries = Object.entries(wert as Record<string, unknown>);
    if (subEntries.length === 0) return '—';
    return (
      <div className="flex flex-wrap gap-1.5">
        {subEntries.map(([subKey, subVal]) => {
          const activeBool = typeof subVal === 'boolean';
          return (
            <span
              key={subKey}
              className={
                activeBool
                  ? subVal
                    ? 'inline-flex items-center gap-1 whitespace-nowrap rounded border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[11px] text-emerald-900'
                    : 'inline-flex items-center gap-1 whitespace-nowrap rounded border border-ink-border bg-surface-sunken px-1.5 py-0.5 text-[11px] text-ink-muted'
                  : 'inline-flex items-center gap-1 rounded border border-ink-border bg-surface px-1.5 py-0.5 text-[11px] text-ink'
              }
            >
              <span className="font-medium">{labelForKey(subKey)}:</span>
              <span>
                {activeBool ? (subVal ? 'Aktiv' : 'Aus') : String(subVal ?? '—')}
              </span>
            </span>
          );
        })}
      </div>
    );
  }
  return <span className="break-words">{String(wert)}</span>;
}

function FeldTabelle({
  titel,
  daten,
}: {
  titel: string;
  daten?: Record<string, unknown> | null;
}) {
  const eintraege = Object.entries(daten ?? {});
  if (eintraege.length === 0) return null;
  return (
    <div className="mt-1.5 min-w-0 max-w-full">
      <p className="text-[10px] font-semibold uppercase tracking-wide text-ink-muted">{titel}</p>
      <dl className="mt-1 grid min-w-0 gap-x-3 gap-y-1.5 text-xs sm:grid-cols-[minmax(120px,auto)_1fr]">
        {eintraege.map(([schluessel, wert]) => (
          <React.Fragment key={schluessel}>
            <dt className="min-w-0 break-words font-medium text-ink">
              {labelForKey(schluessel)}
            </dt>
            <dd className="min-w-0 break-words text-ink">{renderWertInhalt(wert)}</dd>
          </React.Fragment>
        ))}
      </dl>
    </div>
  );
}

export const AuditTimelineList: React.FC<{
  items: AuditLogDetail[];
  showObjectLink?: boolean;
}> = ({ items, showObjectLink = false }) => (
  <ol className="relative min-w-0 max-w-full space-y-3 border-s border-ink-border ps-4">
    {items.map((eintrag) => (
      <li key={eintrag.id} className="relative min-w-0">
        <span
          className="absolute -start-[21px] top-1.5 h-2.5 w-2.5 rounded-full border border-white bg-primary-600"
          aria-hidden
        />
        <div className="min-w-0 max-w-full overflow-hidden rounded-lg border border-ink-border bg-surface p-3">
          <div className="flex min-w-0 flex-wrap items-center justify-between gap-2">
            <div className="flex min-w-0 flex-wrap items-center gap-1.5 text-sm font-semibold text-ink">
              <span className="break-words">{aktionLabel(eintrag.aktion)}</span>
              <span className="inline-flex max-w-full truncate rounded bg-surface-sunken px-1.5 py-0.5 text-xs font-medium text-ink">
                {eintrag.entitaet_typ}
              </span>
              {eintrag.sequence_number != null && (
                <span className="inline-flex rounded bg-surface-sunken px-1.5 py-0.5 text-xs font-medium tabular-nums text-ink-muted">
                  Seq. {eintrag.sequence_number}
                </span>
              )}
            </div>
            <p className="min-w-0 break-words text-xs tabular-nums text-ink-muted">
              {formatDateTime(eintrag.timestamp)} ·{' '}
              {eintrag.user_name ?? (eintrag.user_id ? 'Mitarbeiter' : 'System')}
            </p>
          </div>
          <FeldTabelle titel="Alt" daten={eintrag.alt_wert} />
          <FeldTabelle titel="Neu" daten={eintrag.neuer_wert} />
          <div className="mt-1.5 flex min-w-0 flex-wrap items-center justify-between gap-2">
            <p className="min-w-0 break-all font-mono text-[10px] text-ink-muted">
              Hash {eintrag.current_hash?.slice(0, 16) ?? '—'}…{' '}
              {eintrag.hash_version ? `· v${eintrag.hash_version}` : ''}
            </p>
            {showObjectLink && (
              <Link
                to={`/audit?objekt=${encodeURIComponent(eintrag.entitaet_typ)}&id=${encodeURIComponent(eintrag.entitaet_id)}`}
                className="text-xs font-medium text-primary-ink hover:underline"
              >
                Objekt im GoBD-Audit prüfen →
              </Link>
            )}
          </div>
        </div>
      </li>
    ))}
  </ol>
);
