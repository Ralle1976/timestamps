/**
 * Praesentations-Bausteine des Korrektur-Workflows: Status-Chip, Diff
 * „Alt vs. Neu" und ArbZG-Auswirkung. Bewusst ohne eigene Datenlogik,
 * damit Inbox und Mitarbeiterliste dieselbe Darstellung nutzen.
 */

import React from 'react';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  HelpCircle,
  Info,
  MessageSquare,
  ShieldAlert,
  Undo2,
  XCircle,
} from 'lucide-react';
import { cn, formatDateTime } from '../../utils';
import type { ArbZGWirkung, KorrekturAntrag, KorrekturStatus } from '../../types';

const STATUS_CHIP: Record<
  KorrekturStatus,
  { label: string; klassen: string; icon: React.ComponentType<{ className?: string }> }
> = {
  offen: {
    label: 'Offen',
    klassen: 'border-ink-strong bg-surface-sunken text-ink',
    icon: Clock,
  },
  rueckfrage: {
    label: 'Rückfrage',
    klassen: 'border-warning-600/30 bg-warning-50 text-warning-600',
    icon: HelpCircle,
  },
  gegenvorschlag: {
    label: 'Gegenvorschlag',
    klassen: 'border-primary-600/40 bg-primary-50 text-primary-700',
    icon: MessageSquare,
  },
  freigegeben: {
    label: 'Freigegeben',
    klassen: 'border-success-600/30 bg-success-50 text-success-600',
    icon: CheckCircle2,
  },
  abgelehnt: {
    label: 'Abgelehnt',
    klassen: 'border-danger-600/30 bg-danger-50 text-danger-600',
    icon: XCircle,
  },
  zurueckgezogen: {
    label: 'Zurückgezogen',
    klassen: 'border-ink-border bg-surface-sunken text-ink-muted',
    icon: Undo2,
  },
};

export const KorrekturStatusChip: React.FC<{ status: KorrekturStatus }> = ({ status }) => {
  const meta = STATUS_CHIP[status] ?? STATUS_CHIP.offen;
  const Icon = meta.icon;
  return (
    <span
      data-testid={`korrektur-status-${status}`}
      className={cn(
        'inline-flex items-center gap-1 rounded border px-2.5 py-1 text-xs font-semibold',
        meta.klassen
      )}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{meta.label}</span>
    </span>
  );
};

import { formatKorrekturWert } from './korrekturFormat';

function wertAnzeigen(wert: unknown, feld: string): string {
  return formatKorrekturWert(wert, feld);
}

export const KorrekturDiff: React.FC<{ antrag: KorrekturAntrag }> = ({ antrag }) => (
  <div className="overflow-x-auto rounded-lg border border-ink-border">
    <table className="min-w-full text-sm">
      <caption className="sr-only">Alt gegen Neu</caption>
      <thead className="bg-surface-sunken">
        <tr>
          <th scope="col" className="px-3 py-2 text-start text-xs font-semibold text-ink-muted">
            Feld
          </th>
          <th scope="col" className="px-3 py-2 text-start text-xs font-semibold text-ink-muted">
            Alt
          </th>
          <th scope="col" className="px-3 py-2 text-start text-xs font-semibold text-ink-muted">
            Neu
          </th>
        </tr>
      </thead>
      <tbody>
        {antrag.diff.map((zeile) => (
          <tr key={zeile.feld} className="border-t border-ink-border">
            <td className="px-3 py-2 font-medium text-ink">{zeile.label}</td>
            <td className="px-3 py-2 tabular-nums text-ink-muted line-through">
              {wertAnzeigen(zeile.alt, zeile.feld)}
            </td>
            <td className="px-3 py-2 font-semibold tabular-nums text-primary-700">
              <span className="inline-flex items-center gap-1">
                <ArrowRight className="h-3.5 w-3.5 text-ink-muted" aria-hidden />
                {wertAnzeigen(zeile.neu, zeile.feld)}
              </span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  </div>
);

const SCHWEREGRAD_META = {
  ok: { icon: CheckCircle2, klassen: 'zr-schichtkante-laeuft border-success-600/30 bg-success-50 text-ink', label: 'Keine ArbZG-Auswirkung' },
  hinweis: { icon: Info, klassen: 'zr-schichtkante-pause border-warning-600/30 bg-warning-50 text-ink', label: 'ArbZG-Hinweis' },
  verstoss: { icon: ShieldAlert, klassen: 'zr-schichtkante-blockiert border-danger-600/30 bg-danger-50 text-danger-600', label: 'ArbZG-Verstoß' },
} as const;

export const ArbZGWirkungAnzeige: React.FC<{ wirkung: ArbZGWirkung }> = ({ wirkung }) => {
  const meta = SCHWEREGRAD_META[wirkung.schweregrad];
  const Icon = meta.icon;
  return (
    <div className={cn('rounded-lg border p-3', meta.klassen)}>
      <p className="flex items-center gap-1.5 text-sm font-semibold">
        <Icon className="h-4 w-4" aria-hidden />
        {meta.label}
        {wirkung.tag && <span className="font-normal">— {formatDateTime(wirkung.tag, 'dd.MM.yyyy')}</span>}
      </p>
      {(wirkung.vorher || wirkung.nachher) && (
        <div className="mt-2 grid gap-2 sm:grid-cols-2">
          {(['vorher', 'nachher'] as const).map((seite) => {
            const wert = wirkung[seite];
            if (!wert) return null;
            return (
              <div key={seite} className="rounded border border-ink-border bg-surface p-2 text-ink">
                <p className="text-xs font-semibold text-ink-muted">
                  {seite === 'vorher' ? 'Vorher' : 'Nachher'}
                </p>
                <dl className="mt-1 space-y-0.5 text-xs">
                  <div className="flex justify-between gap-2">
                    <dt>Netto</dt>
                    <dd className="font-semibold tabular-nums">
                      {wert.netto_stunden.toFixed(2).replace('.', ',')} h
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt>Pause</dt>
                    <dd className="tabular-nums">{wert.pausen_minuten} Min</dd>
                  </div>
                  {wert.pausen_pflicht_minuten > 0 && (
                    <div className="flex justify-between gap-2">
                      <dt>Pausenpflicht</dt>
                      <dd className="tabular-nums">{wert.pausen_pflicht_minuten} Min</dd>
                    </div>
                  )}
                  {wert.pausen_fehlbetrag_minuten > 0 && (
                    <div className="flex justify-between gap-2 font-semibold text-danger-600">
                      <dt>Fehlt</dt>
                      <dd className="tabular-nums">{wert.pausen_fehlbetrag_minuten} Min</dd>
                    </div>
                  )}
                </dl>
              </div>
            );
          })}
        </div>
      )}
      {wirkung.hinweise.length > 0 && (
        <ul className="mt-2 space-y-1 text-xs">
          {wirkung.hinweise.map((hinweis) => (
            <li key={hinweis} className="flex items-start gap-1">
              <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 opacity-70" aria-hidden />
              <span>{hinweis}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};

export const ArbZGPlatzhalter: React.FC = () => (
  <p className="flex items-center gap-1.5 rounded-lg border border-ink-border bg-surface-canvas p-2 text-xs text-ink-muted">
    <AlertTriangle className="h-3.5 w-3.5" aria-hidden />
    Keine ArbZG-Bewertung (z. B. reine Notiz-Korrektur).
  </p>
);
