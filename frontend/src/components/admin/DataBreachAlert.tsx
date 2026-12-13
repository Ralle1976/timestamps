import React from 'react';
import { AlertTriangle, ShieldAlert } from 'lucide-react';
import { Button } from '../common';

type RiskLevel = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
type BreachStatus =
  | 'DETECTED'
  | 'RISK_ASSESSMENT'
  | 'NOTIFICATION_PENDING'
  | 'NOTIFICATION_DONE'
  | 'REMEDIATION_IN_PROGRESS'
  | 'CLOSED';

interface DataBreachAlertProps {
  breachId: string;
  description: string;
  riskLevel?: RiskLevel;
  status: BreachStatus;
  deadline72h?: string;
  isOverdue?: boolean;
  onViewDetails?: (breachId: string) => void;
  onNotifyAuthority?: (breachId: string) => void;
}

const RISK_STYLES: Record<RiskLevel, string> = {
  LOW: 'border-success-600/30 bg-success-50 text-success-600',
  MEDIUM: 'border-warning-600/30 bg-warning-50 text-warning-600',
  HIGH: 'border-primary-600/30 bg-primary-50 text-primary-700',
  CRITICAL: 'border-danger-600/40 bg-danger-50 text-danger-600',
};

const STATUS_LABELS: Record<BreachStatus, string> = {
  DETECTED: 'Erkannt',
  RISK_ASSESSMENT: 'Risikobewertung',
  NOTIFICATION_PENDING: 'Meldung ausstehend',
  NOTIFICATION_DONE: 'Gemeldet',
  REMEDIATION_IN_PROGRESS: 'In Bearbeitung',
  CLOSED: 'Abgeschlossen',
};

export const DataBreachAlert: React.FC<DataBreachAlertProps> = ({
  breachId,
  description,
  riskLevel,
  status,
  deadline72h,
  isOverdue = false,
  onViewDetails,
  onNotifyAuthority,
}) => {
  const riskClass = riskLevel ? RISK_STYLES[riskLevel] : RISK_STYLES.MEDIUM;
  const hoursRemaining = deadline72h
    ? Math.max(0, (new Date(deadline72h).getTime() - Date.now()) / (1000 * 60 * 60))
    : null;

  return (
    <div
      role="alert"
      className={
        isOverdue
          ? 'zr-schichtkante-blockiert rounded-lg border border-danger-600/40 bg-surface p-4'
          : 'zr-schichtkante-pause rounded-lg border border-warning-600/40 bg-surface p-4'
      }
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span
            className={
              isOverdue
                ? 'inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-danger-50 text-danger-600'
                : 'inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-warning-50 text-warning-600'
            }
          >
            {isOverdue ? (
              <ShieldAlert className="h-5 w-5" aria-hidden="true" />
            ) : (
              <AlertTriangle className="h-5 w-5" aria-hidden="true" />
            )}
          </span>
          <div>
            <h3 className="text-lg font-semibold text-ink">
              Datenpanne <span className="font-mono">{breachId.slice(0, 8)}</span>
            </h3>
            <p className="text-sm text-ink-muted">{description}</p>
          </div>
        </div>
        <div className="flex flex-col items-end gap-2">
          {riskLevel && (
            <span className={`inline-flex items-center rounded border px-2.5 py-0.5 text-xs font-semibold ${riskClass}`}>
              {riskLevel}
            </span>
          )}
          <span className="rounded border border-ink-border bg-surface-sunken px-2.5 py-0.5 text-xs font-medium text-ink">
            {STATUS_LABELS[status]}
          </span>
        </div>
      </div>

      {deadline72h && status === 'NOTIFICATION_PENDING' && (
        <div
          className={
            isOverdue
              ? 'mt-4 rounded-md border border-danger-600/30 bg-danger-50 p-3'
              : 'mt-4 rounded-md border border-warning-600/30 bg-warning-50 p-3'
          }
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className={isOverdue ? 'font-semibold text-danger-600' : 'font-semibold text-warning-600'}>
                {isOverdue ? 'Frist überschritten (DSGVO 72h)' : 'DSGVO 72h-Frist läuft'}
              </p>
              <p className="text-sm tabular-nums text-ink-muted">
                {isOverdue
                  ? 'Behördenbenachrichtigung ist überfällig.'
                  : `Noch ${hoursRemaining?.toFixed(1) ?? '?'} h bis zur Behördenbenachrichtigung`}
              </p>
            </div>
            {onNotifyAuthority && (
              <Button
                type="button"
                variant="danger"
                onClick={() => onNotifyAuthority(breachId)}
              >
                Jetzt melden
              </Button>
            )}
          </div>
        </div>
      )}

      {onViewDetails && (
        <div className="mt-4">
          <Button
            type="button"
            variant="secondary"
            onClick={() => onViewDetails(breachId)}
          >
            Details anzeigen
          </Button>
        </div>
      )}
    </div>
  );
};

export default DataBreachAlert;
