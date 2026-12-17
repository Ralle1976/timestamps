/**
 * LogikCheckBanner — Sichtbares Diagnose- & Klärungsbanner für Plausibilitätsprüfungen.
 * Zeigt immer konkret: Was fehlt/blockiert -> Warum -> Nächster Schritt (+ 1-Klick-Aktion
 * oder direkter Einstieg in den passenden Schritt-für-Schritt-Assistenten).
 */
import React from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, AlertTriangle, HelpCircle, Info } from 'lucide-react';
import { cn } from '../../utils';
import { startHelpWizard } from '../hilfe/helpWizardUtils';
import type { LogikAuditFinding, LogikAuditSeverity } from '../../utils/logikAudit';

const SEVERITY_STYLE: Record<
  LogikAuditSeverity,
  { wrap: string; bar: string; icon: React.ComponentType<{ className?: string }>; iconColor: string }
> = {
  info: {
    wrap: 'border-primary-300 bg-primary-50/70',
    bar: 'zr-schichtkante-arbeit',
    icon: Info,
    iconColor: 'text-primary-ink',
  },
  warning: {
    wrap: 'border-warning-600/40 bg-warning-50',
    bar: 'zr-schichtkante-pause',
    icon: AlertTriangle,
    iconColor: 'text-warning-600',
  },
  error: {
    wrap: 'border-danger-600/40 bg-danger-50',
    bar: 'zr-schichtkante-fehler',
    icon: AlertCircle,
    iconColor: 'text-danger-600',
  },
};

export interface LogikCheckBannerProps {
  findings: ReadonlyArray<LogikAuditFinding>;
  onAction?: (actionId: string, finding: LogikAuditFinding) => void;
  className?: string;
  'data-testid'?: string;
}

export const LogikCheckBanner: React.FC<LogikCheckBannerProps> = ({
  findings,
  onAction,
  className,
  'data-testid': dataTestId = 'logik-check-banner',
}) => {
  if (findings.length === 0) return null;

  return (
    <div className={cn('space-y-2', className)} data-testid={dataTestId} role="status" aria-live="polite">
      {findings.map((finding) => {
        const cfg = SEVERITY_STYLE[finding.severity];
        const Icon = cfg.icon;
        return (
          <div
            key={finding.id}
            data-finding-id={finding.id}
            className={cn(
              'rounded-lg border px-3.5 py-3 text-sm text-ink',
              cfg.wrap,
              cfg.bar,
            )}
          >
            <div className="flex flex-col gap-2.5 sm:flex-row sm:items-start sm:justify-between">
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex items-center gap-2 font-semibold text-ink">
                  <Icon className={cn('h-4 w-4 shrink-0', cfg.iconColor)} aria-hidden="true" />
                  <span>{finding.titel}</span>
                </div>
                <p className="text-xs leading-relaxed text-ink">
                  <strong className="font-semibold">Warum:</strong> {finding.warum}
                </p>
                <p className="text-xs leading-relaxed text-ink-muted">
                  <strong className="font-semibold text-ink">Nächster Schritt:</strong>{' '}
                  {finding.naechsterSchritt}
                </p>
              </div>

              {(finding.actions?.length || finding.wizardSlug) && (
                <div className="flex flex-wrap items-center gap-2 sm:shrink-0">
                  {finding.actions?.map((action) =>
                    action.to ? (
                      <Link
                        key={action.id}
                        to={action.to}
                        className="inline-flex min-h-[44px] items-center rounded-md border border-ink-border bg-surface px-3 text-xs font-semibold text-primary-ink transition-colors duration-150 hover:bg-surface-sunken"
                      >
                        {action.label}
                      </Link>
                    ) : (
                      <button
                        key={action.id}
                        type="button"
                        onClick={() => onAction?.(action.id, finding)}
                        className={cn(
                          'inline-flex min-h-[44px] items-center rounded-md border px-3 text-xs font-semibold transition-colors duration-150',
                          action.variant === 'primary'
                            ? 'border-primary-700 bg-primary-600 text-primary-contrast hover:bg-primary-700'
                            : 'border-ink-border bg-surface text-ink hover:bg-surface-sunken',
                        )}
                      >
                        {action.label}
                      </button>
                    ),
                  )}

                  {finding.wizardSlug && (
                    <button
                      type="button"
                      onClick={() => startHelpWizard(finding.wizardSlug!, 0)}
                      className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-border bg-surface px-3 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken"
                    >
                      <HelpCircle className="h-3.5 w-3.5 shrink-0 text-primary-ink" aria-hidden="true" />
                      <span>{finding.wizardLabel ?? 'Beispiel-Assistent'}</span>
                    </button>
                  )}
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
};
