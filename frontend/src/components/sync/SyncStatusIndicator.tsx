import React from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  type LucideIcon,
  RefreshCw,
  WifiOff,
} from 'lucide-react';

export type SyncStatus =
  | 'SYNCED'
  | 'SYNC_PENDING'
  | 'CONFLICTS_PENDING'
  | 'OFFLINE'
  | 'SYNCING';

interface SyncStatusIndicatorProps {
  status: SyncStatus;
  pendingOperations?: number;
  unresolvedConflicts?: number;
  lastSyncAt?: string;
  onSync?: () => void;
}

const statusConfig: Record<
  SyncStatus,
  {
    Icon: LucideIcon;
    label: string;
    color: string;
    bg: string;
    spin?: boolean;
  }
> = {
  SYNCED: {
    Icon: CheckCircle2,
    label: 'Synchronisiert',
    color: 'text-success-600',
    bg: 'border border-success-600/30 bg-success-50',
  },
  SYNC_PENDING: {
    Icon: Clock,
    label: 'Ausstehend',
    color: 'text-warning-600',
    bg: 'border border-warning-600/30 bg-warning-50',
  },
  CONFLICTS_PENDING: {
    Icon: AlertTriangle,
    label: 'Konflikte',
    color: 'text-danger-600',
    bg: 'border border-danger-600/30 bg-danger-50',
  },
  OFFLINE: {
    Icon: WifiOff,
    label: 'Offline',
    color: 'text-ink-muted',
    bg: 'border border-ink-border bg-surface-sunken',
  },
  SYNCING: {
    Icon: RefreshCw,
    label: 'Synchronisiere...',
    color: 'text-primary-ink',
    bg: 'border border-primary-600/30 bg-primary-50',
    spin: true,
  },
};

export const SyncStatusIndicator: React.FC<SyncStatusIndicatorProps> = ({
  status,
  pendingOperations = 0,
  unresolvedConflicts = 0,
  lastSyncAt,
  onSync,
}) => {
  const { Icon, label, color, bg, spin } = statusConfig[status];

  return (
    <div
      role="status"
      aria-live="polite"
      className={`flex items-center gap-3 rounded-lg px-4 py-2 ${bg}`}
    >
      <Icon
        aria-hidden={true}
        className={`h-5 w-5 shrink-0 ${spin ? 'animate-spin ' : ''}${color}`}
      />
      <div className="flex-1 min-w-0">
        <p className={`font-medium ${color}`}>{label}</p>
        {lastSyncAt && (
          <p className="text-xs text-ink-muted">
            Letzte Sync: {new Date(lastSyncAt).toLocaleString('de-DE')}
          </p>
        )}
      </div>
      <div className="flex items-center gap-3 text-sm">
        {pendingOperations > 0 && (
          <span className="rounded bg-warning-50 px-2 py-1 font-medium text-warning-600">
            {pendingOperations} ausstehend
          </span>
        )}
        {unresolvedConflicts > 0 && (
          <span className="rounded bg-danger-50 px-2 py-1 font-medium text-danger-600">
            {unresolvedConflicts} Konflikte
          </span>
        )}
        {onSync && status !== 'SYNCING' && (
          <button
            type="button"
            onClick={onSync}
            className="min-h-[44px] rounded bg-primary-600 px-3 py-2 font-medium text-primary-contrast transition-colors hover:bg-primary-700"
          >
            Sync
          </button>
        )}
      </div>
    </div>
  );
};
