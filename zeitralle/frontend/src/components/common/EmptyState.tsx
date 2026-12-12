/**
 * EmptyState Primitive — DESIGN.md v2
 * Strukturierter Leerzustand: Titel + 1 erklärender Satz + optionale Aktion,
 * ohne dekorative Illustrationen oder tote weiße Flächen.
 */

import React from 'react';
import type { LucideIcon } from 'lucide-react';
import { Button } from './Button';
import { cn } from '../../utils';

export interface EmptyStateProps {
  title: string;
  description: string;
  icon?: LucideIcon;
  actionLabel?: string;
  onAction?: () => void;
  secondaryActionLabel?: string;
  onSecondaryAction?: () => void;
  className?: string;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  title,
  description,
  icon: Icon,
  actionLabel,
  onAction,
  secondaryActionLabel,
  onSecondaryAction,
  className,
}) => {
  return (
    <div
      className={cn(
        'zr-schichtkante-ruht rounded-lg border border-ink-border bg-surface-canvas px-4 py-6 text-start sm:px-5',
        className
      )}
    >
      <div className="flex items-start gap-3">
        {Icon && (
          <span className="mt-0.5 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-ink-border bg-surface text-ink-muted">
            <Icon className="h-4 w-4" aria-hidden="true" />
          </span>
        )}
        <div className="min-w-0 flex-1 space-y-1.5">
          <h3 className="text-sm font-semibold text-ink">{title}</h3>
          <p className="text-sm text-ink-muted">{description}</p>
          {(actionLabel && onAction) || (secondaryActionLabel && onSecondaryAction) ? (
            <div className="flex flex-wrap gap-2 pt-2">
              {actionLabel && onAction && (
                <Button type="button" size="sm" variant="primary" onClick={onAction}>
                  {actionLabel}
                </Button>
              )}
              {secondaryActionLabel && onSecondaryAction && (
                <Button type="button" size="sm" variant="secondary" onClick={onSecondaryAction}>
                  {secondaryActionLabel}
                </Button>
              )}
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
};
