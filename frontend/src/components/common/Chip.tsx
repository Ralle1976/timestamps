import * as React from 'react';
import { useI18n } from '../../i18n';
import { cn, wrapBidiTextRuns } from '../../utils';

export interface ChipProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  /** Zustand der Umschalttaste; sichtbar und als aria-pressed gesetzt. */
  aktiv: boolean;
}

/** Umschalttaste in Pillenform für Filter- und Spaltenauswahl ( >= 44px Touch-Ziel). */
export const Chip = React.forwardRef<HTMLButtonElement, ChipProps>(({ aktiv, className, children, ...props }, ref) => {
  const { isRtl } = useI18n();
  return (
    <button
      ref={ref}
      type="button"
      aria-pressed={aktiv}
      className={cn(
        'inline-flex min-h-[44px] items-center rounded-full border px-3 py-1.5 text-sm font-medium transition-colors duration-150 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--zr-focus)]',
        aktiv
          ? 'border-primary-600 bg-primary-50 text-primary-ink'
          : 'border-ink-border bg-surface text-ink-muted hover:bg-surface-sunken',
        className
      )}
      {...props}
    >
      {isRtl ? wrapBidiTextRuns(children) : children}
    </button>
  );
});
Chip.displayName = 'Chip';
