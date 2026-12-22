/**
 * InlineAlert Primitive — DESIGN.md v2
 * Einheitliches Hinweis-/Warn-/Fehlerbanner mit 3px Schichtkante, Icon + Text
 * (nie nur Farbe) und optionaler Retry-/Sekundäraktion (>= 44px).
 */

import React from 'react';
import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from 'lucide-react';
import { Button } from './Button';
import { cn } from '../../utils';

export type InlineAlertVariant = 'info' | 'warning' | 'danger' | 'success';

export interface InlineAlertProps {
  id?: string;
  variant?: InlineAlertVariant;
  title?: string;
  children: React.ReactNode;
  actionLabel?: string;
  onAction?: () => void;
  className?: string;
  'data-testid'?: string;
}

const VARIANT_META: Record<
  InlineAlertVariant,
  {
    wrapper: string;
    icon: React.ComponentType<{ className?: string }>;
    iconClass: string;
    role: 'alert' | 'status';
  }
> = {
  info: {
    wrapper: 'zr-schichtkante-akzent border-ink-border bg-surface-sunken text-ink',
    icon: Info,
    iconClass: 'text-primary-ink',
    role: 'status',
  },
  warning: {
    wrapper: 'zr-schichtkante-pause border-warning-600/30 bg-warning-50 text-ink',
    icon: AlertTriangle,
    iconClass: 'text-warning-600',
    role: 'status',
  },
  danger: {
    wrapper: 'zr-schichtkante-blockiert border-danger-600/30 bg-danger-50 text-danger-600',
    icon: ShieldAlert,
    iconClass: 'text-danger-600',
    role: 'alert',
  },
  success: {
    wrapper: 'zr-schichtkante-laeuft border-success-600/30 bg-success-50 text-ink',
    icon: CheckCircle2,
    iconClass: 'text-success-600',
    role: 'status',
  },
};

export const InlineAlert: React.FC<InlineAlertProps> = ({
  id,
  variant = 'info',
  title,
  children,
  actionLabel,
  onAction,
  className,
  'data-testid': testId,
}) => {
  const meta = VARIANT_META[variant];
  const Icon = meta.icon;

  return (
    <div
      id={id}
      role={meta.role}
      data-testid={testId}
      className={cn('rounded-lg border px-4 py-3 text-sm', meta.wrapper, className)}
    >
      <div className="flex items-start gap-2.5">
        <Icon className={cn('mt-0.5 h-4 w-4 shrink-0', meta.iconClass)} aria-hidden="true" />
        <div className="min-w-0 flex-1 space-y-2">
          {title && <p className="font-semibold text-ink">{title}</p>}
          <div className="text-sm">{children}</div>
          {actionLabel && onAction && (
            <div>
              <Button type="button" variant="secondary" size="sm" onClick={onAction}>
                {actionLabel}
              </Button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
