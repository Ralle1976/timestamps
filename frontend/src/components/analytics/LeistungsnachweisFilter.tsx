/**
 * Filterleiste des Leistungsnachweises: Zeitraum, Bereich, Mitarbeiter,
 * Auswertungstiefe und die Exportknoepfe (CSV, XLSX, PDF).
 */

import React from 'react';
import { Download, FileSpreadsheet, Printer } from 'lucide-react';
import { Card, CardContent } from '../common';
import type { LeistungsnachweisResponse } from '../../services';

export interface LeistungsnachweisFilterWerte {
  von: string;
  bis: string;
  bereich: 'laufend' | 'abgeschlossen' | 'alle';
  modus: 'kompakt' | 'detail';
}

export type LeistungsnachweisAenderung = Partial<LeistungsnachweisFilterWerte> & {
  auftragId?: string;
  userId?: string;
};

interface Props {
  filter: LeistungsnachweisFilterWerte;
  auftragId: string;
  userId: string;
  mitarbeiter: LeistungsnachweisResponse['auswaehlbare_mitarbeiter'];
  exporting: boolean;
  canExport: boolean;
  onChange: (aenderung: LeistungsnachweisAenderung) => void;
  onExport: (format: 'csv' | 'xlsx' | 'pdf') => void;
}

const EINGABE =
  'min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink';
const EXPORT_KNOPF =
  'inline-flex min-h-[42px] items-center gap-1 rounded border border-ink-strong bg-surface px-2.5 text-xs font-semibold text-ink hover:bg-surface-sunken';

export const LeistungsnachweisFilter: React.FC<Props> = ({
  filter,
  auftragId,
  userId,
  mitarbeiter,
  exporting,
  canExport,
  onChange,
  onExport,
}) => (
  <Card variant="bordered">
    <CardContent className="space-y-3 py-4">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <div>
          <label htmlFor="ln-von" className="mb-1 block text-xs font-medium text-ink-muted">
            Von
          </label>
          <input
            id="ln-von"
            type="date"
            value={filter.von}
            onChange={(e) => onChange({ von: e.target.value })}
            className={EINGABE}
          />
        </div>
        <div>
          <label htmlFor="ln-bis" className="mb-1 block text-xs font-medium text-ink-muted">
            Bis
          </label>
          <input
            id="ln-bis"
            type="date"
            value={filter.bis}
            onChange={(e) => onChange({ bis: e.target.value })}
            className={EINGABE}
          />
        </div>
        <div>
          <label htmlFor="ln-bereich" className="mb-1 block text-xs font-medium text-ink-muted">
            Bereich / Status
          </label>
          <select
            id="ln-bereich"
            value={filter.bereich}
            onChange={(e) => onChange({ bereich: e.target.value as LeistungsnachweisFilterWerte['bereich'] })}
            className={EINGABE}
          >
            <option value="laufend">Laufende Aufträge</option>
            <option value="abgeschlossen">Abgeschlossene Aufträge</option>
            <option value="alle">Alle Aufträge</option>
          </select>
        </div>
        <div>
          <label htmlFor="ln-ma" className="mb-1 block text-xs font-medium text-ink-muted">
            Mitarbeiter
          </label>
          <select
            id="ln-ma"
            value={userId}
            onChange={(e) => onChange({ userId: e.target.value })}
            className={EINGABE}
          >
            <option value="">Alle Mitarbeiter</option>
            {mitarbeiter.map((m) => (
              <option key={m.user_id} value={m.user_id}>
                {m.name} {m.personalnummer ? `(#${m.personalnummer})` : ''}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="ln-modus" className="mb-1 block text-xs font-medium text-ink-muted">
            Auswertungstiefe
          </label>
          <select
            id="ln-modus"
            value={filter.modus}
            onChange={(e) => onChange({ modus: e.target.value as LeistungsnachweisFilterWerte['modus'] })}
            className={EINGABE}
          >
            <option value="detail">Detailauswertung (Leistung / Team)</option>
            <option value="kompakt">Kompaktauswertung (Summen)</option>
          </select>
        </div>
        <div className="flex flex-wrap items-end gap-1.5">
          {canExport && (
            <>
              <button type="button" disabled={exporting} onClick={() => onExport('csv')} className={EXPORT_KNOPF}>
                <FileSpreadsheet className="h-3.5 w-3.5 text-success-600" aria-hidden="true" />
                CSV
              </button>
              <button type="button" disabled={exporting} onClick={() => onExport('xlsx')} className={EXPORT_KNOPF}>
                <Download className="h-3.5 w-3.5 text-primary-600" aria-hidden="true" />
                XLSX
              </button>
              <button type="button" disabled={exporting} onClick={() => onExport('pdf')} className={EXPORT_KNOPF}>
                <Printer className="h-3.5 w-3.5 text-danger-600" aria-hidden="true" />
                PDF
              </button>
            </>
          )}
        </div>
      </div>

      {auftragId && (
        <div className="flex items-center justify-between rounded bg-primary-50 px-3 py-1.5 text-xs text-primary-800">
          <span>Gefiltert auf einen konkreten Auftrag.</span>
          <button
            type="button"
            onClick={() => onChange({ auftragId: '' })}
            className="font-semibold underline"
          >
            Filter aufheben (alle im Bereich)
          </button>
        </div>
      )}
    </CardContent>
  </Card>
);
