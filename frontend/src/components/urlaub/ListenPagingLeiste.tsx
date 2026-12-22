/**
 * ListenPagingLeiste — Kompakte Such- & Blaetter-Steuerung fuer grosse Listen/Matrizen.
 * Haelt DOM-Knoten und Seitenhoehe auf Desktop & Smartphone klein (DESIGN.md).
 */
import React from 'react';
import { ChevronLeft, ChevronRight, Search, X } from 'lucide-react';

const STANDARD_SEITENGROESSEN = [20, 50, 100] as const;

interface SearchBarProps {
  value: string;
  onChange: (next: string) => void;
  placeholder?: string;
  ariaLabel?: string;
  testId?: string;
}

export const ListenSuche: React.FC<SearchBarProps> = ({
  value,
  onChange,
  placeholder = 'Mitarbeiter oder PNr. suchen…',
  ariaLabel = 'Mitarbeiter suchen',
  testId,
}) => (
  <div className="relative flex min-w-[200px] flex-1 sm:max-w-xs">
    <Search
      className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-muted"
      aria-hidden="true"
    />
    <input
      type="text"
      role="searchbox"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      placeholder={placeholder}
      aria-label={ariaLabel}
      data-testid={testId}
      className="min-h-[44px] w-full rounded border border-ink-strong/60 bg-surface py-1.5 pl-8 pr-10 text-xs text-ink placeholder:text-ink-muted sm:min-h-[40px]"
    />
    {value && (
      <button
        type="button"
        onClick={() => onChange('')}
        aria-label="Suche leeren"
        className="group absolute right-0 top-1/2 flex h-10 w-10 -translate-y-1/2 items-center justify-center text-ink-muted"
      >
        <span className="flex h-7 w-7 items-center justify-center rounded transition-colors duration-150 group-hover:bg-surface-sunken group-hover:text-ink">
          <X className="h-3.5 w-3.5" aria-hidden="true" />
        </span>
      </button>
    )}
  </div>
);

interface PagingProps {
  total: number;
  page: number;
  pageSize: number;
  onPageChange: (nextPage: number) => void;
  onPageSizeChange: (nextSize: number) => void;
  unitLabel?: string;
  testIdPrefix?: string;
}

export const ListenPagingLeiste: React.FC<PagingProps> = ({
  total,
  page,
  pageSize,
  onPageChange,
  onPageSizeChange,
  unitLabel = 'Einträge',
  testIdPrefix = 'paging',
}) => {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const safePage = Math.min(Math.max(0, page), totalPages - 1);
  const fromIdx = total === 0 ? 0 : safePage * pageSize + 1;
  const toIdx = Math.min(total, (safePage + 1) * pageSize);

  return (
    <div
      className="flex flex-wrap items-center justify-between gap-2 border-t border-ink-border bg-surface-canvas/70 px-3.5 py-2.5 text-xs sm:px-4"
      data-testid={`${testIdPrefix}-bar`}
    >
      <div className="flex flex-wrap items-center gap-3 text-ink-muted">
        <span className="tabular-nums" data-testid={`${testIdPrefix}-summary`}>
          {total === 0
            ? `0 ${unitLabel}`
            : `Zeige ${fromIdx}–${toIdx} von ${total} ${unitLabel}`}
        </span>
        {total > STANDARD_SEITENGROESSEN[0] && (
          <label className="inline-flex items-center gap-1.5">
            <span>Pro Seite:</span>
            <select
              aria-label={`${unitLabel} pro Seite`}
              value={pageSize}
              onChange={(e) => onPageSizeChange(Number(e.target.value))}
              data-testid={`${testIdPrefix}-size`}
              className="min-h-[44px] rounded border border-ink-strong/60 bg-surface px-2 py-0.5 text-xs font-medium text-ink tabular-nums sm:min-h-[40px]"
            >
              {STANDARD_SEITENGROESSEN.map((sz) => (
                <option key={sz} value={sz}>
                  {sz}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>

      {totalPages > 1 && (
        <div className="inline-flex items-center gap-1.5">
          <button
            type="button"
            disabled={safePage === 0}
            onClick={() => onPageChange(safePage - 1)}
            aria-label="Vorherige Seite"
            data-testid={`${testIdPrefix}-prev`}
            className="inline-flex min-h-[44px] items-center gap-1 rounded-md border border-ink-strong/60 bg-surface px-2.5 py-1 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken disabled:cursor-not-allowed disabled:opacity-45 sm:min-h-[40px]"
          >
            <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Zurück</span>
          </button>
          <span
            className="px-2 font-semibold text-ink tabular-nums"
            data-testid={`${testIdPrefix}-page`}
          >
            Seite {safePage + 1} / {totalPages}
          </span>
          <button
            type="button"
            disabled={safePage >= totalPages - 1}
            onClick={() => onPageChange(safePage + 1)}
            aria-label="Nächste Seite"
            data-testid={`${testIdPrefix}-next`}
            className="inline-flex min-h-[44px] items-center gap-1 rounded-md border border-ink-strong/60 bg-surface px-2.5 py-1 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken disabled:cursor-not-allowed disabled:opacity-45 sm:min-h-[40px]"
          >
            <span>Weiter</span>
            <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      )}
    </div>
  );
};
