/**
 * ComplianceBadge
 * Ampel des ArbZG-Checks (gruen/gelb/rot/keine Daten) mit Textlabel.
 */

import React from 'react';
import { AlertTriangle, CheckCircle2, HelpCircle, XCircle } from 'lucide-react';
import { cn } from '../../utils';
import { COMPLIANCE_LABEL } from '../../utils/analytics';
import type { ComplianceStatus } from '../../types/analytics';

const STYLES: Record<ComplianceStatus, string> = {
  gruen: 'bg-green-100 text-green-800 [[data-theme=dark]_&]:bg-success-50 [[data-theme=dark]_&]:text-success-600',
  gelb: 'bg-amber-100 text-amber-800 [[data-theme=dark]_&]:bg-warning-50 [[data-theme=dark]_&]:text-warning-600',
  rot: 'bg-red-100 text-red-800 [[data-theme=dark]_&]:bg-danger-50 [[data-theme=dark]_&]:text-danger-600',
  keine_daten: 'bg-surface-sunken text-ink-muted',
};

const ICONS: Record<ComplianceStatus, React.ComponentType<{ className?: string }>> = {
  gruen: CheckCircle2,
  gelb: AlertTriangle,
  rot: XCircle,
  keine_daten: HelpCircle,
};

interface ComplianceBadgeProps {
  status: ComplianceStatus;
  className?: string;
  compact?: boolean;
  title?: string;
}

export const ComplianceBadge: React.FC<ComplianceBadgeProps> = ({
  status,
  className,
  compact = false,
  title,
}) => {
  const Icon = ICONS[status];
  const label = COMPLIANCE_LABEL[status];
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium',
        STYLES[status],
        className
      )}
      role={compact ? 'img' : undefined}
      aria-label={compact ? `Compliance: ${label}` : undefined}
      title={title}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      {!compact && (
        <>
          <span className="sr-only">Compliance: </span>
          {label}
        </>
      )}
    </span>
  );
};
