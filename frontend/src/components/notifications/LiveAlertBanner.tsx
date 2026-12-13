import React, { useEffect, useState } from 'react';
import { AlertTriangle, Bell, CheckCircle2, Clock, X } from 'lucide-react';
import { useI18n } from '../../i18n';
import { getLiveAlerts, type LiveAlertDto } from '../../services/wave2aService';
import { useAuth } from '../../hooks';
import { cn } from '../../utils';

export const LiveAlertBanner: React.FC = () => {
  const { isAuthenticated } = useAuth();
  const { t } = useI18n();
  const [alerts, setAlerts] = useState<LiveAlertDto[]>([]);
  const [dismissedCodes, setDismissedCodes] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (!isAuthenticated) return;
    let active = true;
    const load = async () => {
      try {
        const res = await getLiveAlerts();
        if (active) setAlerts(res.alerts || []);
      } catch {
        // non-blocking banner poll
      }
    };
    void load();
    const timer = window.setInterval(load, 120_000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [isAuthenticated]);

  const visible = alerts.filter((a) => !dismissedCodes[a.code]);
  if (!isAuthenticated || visible.length === 0) return null;

  return (
    <div
      className="border-b border-ink-border bg-surface-sunken px-3 py-2 sm:px-6 lg:px-8"
      role="status"
      aria-live="polite"
      data-testid="live-alert-banner"
    >
      <div className="mx-auto flex max-w-[1440px] flex-col gap-1.5">
        {visible.map((alert) => {
          const isCritical = alert.severity === 'RED';
          const isWarning = alert.severity === 'YELLOW';
          const Icon = isCritical
            ? AlertTriangle
            : isWarning
              ? Clock
              : alert.code === 'TARGET_REACHED'
                ? CheckCircle2
                : Bell;
          const netHours = (Number(alert.elapsed_min || 0) / 60).toFixed(2);
          const openHours = String(
            (alert.metadata && alert.metadata.threshold_hours) ||
              Math.floor(Number(alert.threshold_min || 660) / 60)
          );
          const message = t(`alerts.${alert.code}`, {
            net: netHours,
            hours: openHours,
          });
          return (
            <div
              key={alert.code}
              className={cn(
                'flex flex-wrap items-center justify-between gap-2 rounded-md border px-3 py-2 text-xs font-medium',
                isCritical
                  ? 'border-danger-600/40 bg-red-50 text-red-900'
                  : isWarning
                    ? 'border-warning-600/40 bg-amber-50 text-amber-900'
                    : 'border-success-600/30 bg-emerald-50 text-emerald-900'
              )}
            >
              <div className="flex min-w-0 items-center gap-2">
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span className="tabular-nums">{message}</span>
              </div>
              <button
                type="button"
                onClick={() => setDismissedCodes((prev) => ({ ...prev, [alert.code]: true }))}
                className="inline-flex min-h-[32px] shrink-0 items-center gap-1 rounded px-2 py-1 text-xs underline-offset-2 hover:underline"
                aria-label={t('alerts.dismiss')}
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{t('alerts.dismiss')}</span>
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
};
