/**
 * AntragStatusBadge Component
 * Status badge für Anträge — inkl. 'angezeigt' (§5 EFZG) & 'gegenvorschlag' (Wave 3C).
 * Immer Icon + Text (DESIGN.md: nie nur Farbe).
 */

import React from 'react';
import { Ban, CheckCircle2, Clock, FileCheck2, MessageSquare, Undo2, XCircle } from 'lucide-react';
import { cn } from '../../utils';
import { useI18n } from '../../i18n';
import type { ApplicationStatus } from '../../types';

const STATUS_CONFIG: Record<
  ApplicationStatus,
  {
    label: string;
    labelKey?: string;
    className: string;
    icon: React.ComponentType<{ className?: string }>;
  }
> = {
  offen: {
    label: 'Offen',
    className: 'border-warning-600/30 bg-warning-50 text-warning-600',
    icon: Clock,
  },
  gegenvorschlag: {
    label: 'Gegenvorschlag',
    labelKey: 'antraege.counter.badge',
    className: 'border-primary-600/40 bg-primary-50 text-primary-ink',
    icon: MessageSquare,
  },
  genehmigt: {
    label: 'Genehmigt',
    className: 'border-success-600/30 bg-success-50 text-success-600',
    icon: CheckCircle2,
  },
  abgelehnt: {
    label: 'Abgelehnt',
    className: 'border-danger-600/30 bg-danger-50 text-danger-600',
    icon: XCircle,
  },
  'zurückgezogen': {
    label: 'Zurückgezogen',
    className: 'border-ink-border bg-surface-sunken text-ink-muted',
    icon: Undo2,
  },
  storniert: {
    label: 'Storniert',
    className: 'border-danger-600/30 bg-surface-sunken text-ink-muted',
    icon: Ban,
  },
  angezeigt: {
    label: 'Angezeigt',
    className: 'border-ink-strong bg-surface-sunken text-ink',
    icon: FileCheck2,
  },
};

interface AntragStatusBadgeProps {
  status: ApplicationStatus;
  className?: string;
}

export const AntragStatusBadge: React.FC<AntragStatusBadgeProps> = ({ status, className }) => {
  const { t } = useI18n();
  const config = STATUS_CONFIG[status] ?? {
    label: status,
    className: 'border-ink-border bg-surface-sunken text-ink-muted',
    icon: Clock,
  };
  const Icon = config.icon;
  const text = config.labelKey ? t(config.labelKey) : config.label;

  return (
    <span
      data-testid={`antrag-status-${status}`}
      className={cn(
        'inline-flex items-center gap-1 whitespace-nowrap rounded border px-2.5 py-1 text-xs font-semibold',
        config.className,
        className
      )}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{text}</span>
    </span>
  );
};
