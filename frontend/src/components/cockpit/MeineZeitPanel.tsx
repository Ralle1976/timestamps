/**
 * MeineZeitPanel — Direktes Selbst-Stempeln im Verwaltungs-Cockpit (D-R1 / W-A4).
 *
 * Signatur-Detail: 3px Schichtkante links, Status-Chip mit Icon + Text,
 * klare 1-Klick-Primaeraktion (>= 48px), Kontextbanner fuer Backoffice-Rollen
 * und direkte Opt-in-Aktivierung fuer Konten mit deaktiviertem Stempel-Flag.
 */
import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Clock,
  Coffee,
  Lock,
  LogIn,
  LogOut,
  Minus,
  Play,
  ShieldCheck,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuth, useGpsStamp, useTimeEntry } from '../../hooks';
import { getErrorMessage, setMeineStempelEinstellungen } from '../../services';
import { displayName, type TimeEntryType } from '../../types';
import { cn, formatHours } from '../../utils';
import { Button } from '../common';
import { GpsConsentModal } from '../time/GpsConsentModal';
import { toastClockDriftWarnung } from '../time/clockDriftToast';

export const MeineZeitPanel: React.FC = () => {
  const { user, isBackoffice, isReadOnly, canStampTime, canToggleOwnStamping, setUser } = useAuth();
  const { currentStatus, dashboardStats, isClockingIn, clockIn } = useTimeEntry();
  const {
    policy,
    platform,
    promptOpen,
    resolveGpsCapture,
    confirmAllow,
    confirmSkip,
    cancelPrompt,
  } = useGpsStamp();
  const [aktiviertLaedt, setAktiviertLaedt] = useState(false);

  const handleStamp = async (typ: TimeEntryType) => {
    try {
      const gpsFields = await resolveGpsCapture('Cockpit Arbeitszeit');
      const response = await clockIn({ typ, ...gpsFields });
      const meldungen: Record<TimeEntryType, string> = {
        kommen: 'Eingestempelt — Ihre Arbeitszeit läuft',
        gehen: 'Ausgestempelt — Schicht beendet',
        pause_start: 'Pause gestartet',
        pause_ende: 'Pause beendet — Arbeitszeit läuft weiter',
        dienstgang: 'Dienstgang erfasst',
      };
      const offline = typeof navigator !== 'undefined' && navigator.onLine !== true;
      toast.success(
        offline ? 'Offline gespeichert — wird automatisch synchronisiert' : meldungen[typ]
      );
      toastClockDriftWarnung(response?.clock_drift_warnung);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const handleAktivieren = async () => {
    if (!user || aktiviertLaedt) return;
    setAktiviertLaedt(true);
    try {
      const antwort = await setMeineStempelEinstellungen(true);
      setUser({ ...user, erfasst_eigene_zeit: antwort.erfasst_eigene_zeit });
      toast.success('Eigene Zeiterfassung aktiviert — Sie können jetzt direkt stempeln.');
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setAktiviertLaedt(false);
    }
  };

  // Reine Lese-Rolle (pruefer_readonly): klarer, ruhiger Hinweis
  if (isReadOnly) {
    return (
      <section
        aria-label="Meine Zeit"
        className="zr-schichtkante-ruht rounded-lg border border-ink-border bg-surface p-5"
      >
        <div className="flex items-center gap-2 text-ink">
          <Lock className="h-5 w-5 text-ink-muted" aria-hidden="true" />
          <h2 className="text-base font-semibold">Meine Zeit</h2>
        </div>
        <p className="mt-2 text-sm text-ink-muted">
          Prüfer-Konto (nur Lesezugriff) — für reine Prüfkonten ist kein Stempel-Zugang vorgesehen.
        </p>
      </section>
    );
  }

  // Schreibberechtigte Rolle mit Flag = false: 1-Klick Opt-in im Workspace
  if (!canStampTime) {
    return (
      <section
        aria-label="Meine Zeit"
        className="zr-schichtkante-ruht rounded-lg border border-ink-border bg-surface p-5"
      >
        <div className="flex items-center gap-2 text-ink">
          <Clock className="h-5 w-5 text-primary-ink" aria-hidden="true" />
          <h2 className="text-base font-semibold">Meine Zeit</h2>
        </div>
        <p className="mt-2 text-sm text-ink-muted">
          Eigene Zeiterfassung ist für Ihr Konto noch nicht aktiviert. Aktivieren Sie das
          Selbst-Stempeln direkt hier — ohne Zweit-Konto.
        </p>
        {canToggleOwnStamping && (
          <div className="mt-4">
            <Button
              type="button"
              variant="primary"
              size="md"
              fullWidth
              isLoading={aktiviertLaedt}
              onClick={() => void handleAktivieren()}
            >
              <LogIn className="mr-2 h-4 w-4" aria-hidden="true" />
              Eigene Zeiterfassung aktivieren
            </Button>
          </div>
        )}
      </section>
    );
  }

  const kanteClass =
    currentStatus === 'checked_in'
      ? 'zr-schichtkante-laeuft'
      : currentStatus === 'on_break'
        ? 'zr-schichtkante-pause'
        : 'zr-schichtkante-ruht';

  const statusConfig =
    currentStatus === 'checked_in'
      ? {
          badge: 'Arbeitszeit läuft',
          icon: Play,
          badgeClass: 'border-success-600/30 bg-success-50 text-success-600',
          primaryTyp: 'gehen' as TimeEntryType,
          primaryLabel: 'Ausstempeln (Gehen)',
          primaryVariant: 'danger' as const,
          primaryIcon: LogOut,
        }
      : currentStatus === 'on_break'
        ? {
            badge: 'In Pause',
            icon: Coffee,
            badgeClass: 'border-warning-600/30 bg-warning-50 text-warning-600',
            primaryTyp: 'pause_ende' as TimeEntryType,
            primaryLabel: 'Pause beenden',
            primaryVariant: 'primary' as const,
            primaryIcon: Play,
          }
        : {
            badge: 'Nicht gestempelt',
            icon: Minus,
            badgeClass: 'border-ink-border bg-surface-sunken text-ink-muted',
            primaryTyp: 'kommen' as TimeEntryType,
            primaryLabel: 'Einstempeln (Kommen)',
            primaryVariant: 'primary' as const,
            primaryIcon: LogIn,
          };

  const StatusIcon = statusConfig.icon;
  const PrimaryIcon = statusConfig.primaryIcon;
  const heuteStunden = dashboardStats?.today_work_hours ?? 0;
  const heutePause = dashboardStats?.today_pause_hours ?? 0;

  return (
    <section
      aria-label="Meine Zeit"
      aria-live="polite"
      data-testid="cockpit-meine-zeit-panel"
      className={cn(
        'rounded-lg border border-ink-border bg-surface p-5 shadow-sm',
        kanteClass
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Clock className="h-5 w-5 text-primary-ink" aria-hidden="true" />
          <h2 className="text-base font-semibold text-ink">Meine Zeit</h2>
        </div>
        <span
          className={cn(
            'inline-flex items-center gap-1.5 rounded border px-2.5 py-1 text-xs font-medium',
            statusConfig.badgeClass
          )}
        >
          <StatusIcon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{statusConfig.badge}</span>
        </span>
      </div>

      {isBackoffice && user && (
        <div className="mt-3 flex items-start gap-2 rounded border border-ink-border bg-surface-sunken px-3 py-2 text-xs text-ink-muted">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-primary-ink" aria-hidden="true" />
          <span>
            Sie stempeln als <strong className="text-ink">{displayName(user)}</strong> — eigene
            Arbeitszeit (nicht für andere; Freigaben bleiben im Vier-Augen-Prinzip).
          </span>
        </div>
      )}

      <div className="mt-4 grid grid-cols-2 gap-3 rounded-md border border-ink-border bg-surface-canvas px-3.5 py-3">
        <div>
          <div className="text-xs font-medium text-ink-muted">Heute gearbeitet</div>
          <div className="mt-0.5 text-2xl font-semibold tabular-nums text-ink">
            {formatHours(heuteStunden)}
          </div>
        </div>
        <div>
          <div className="text-xs font-medium text-ink-muted">Pause heute</div>
          <div className="mt-0.5 text-2xl font-semibold tabular-nums text-ink">
            {formatHours(heutePause)}
          </div>
        </div>
      </div>

      <div className="mt-4 space-y-2.5">
        <Button
          type="button"
          variant={statusConfig.primaryVariant}
          size="lg"
          fullWidth
          isLoading={isClockingIn}
          data-testid="cockpit-stamp-primary"
          onClick={() => void handleStamp(statusConfig.primaryTyp)}
        >
          <PrimaryIcon className="mr-2 h-5 w-5" aria-hidden="true" />
          {statusConfig.primaryLabel}
        </Button>

        {currentStatus === 'checked_in' && (
          <Button
            type="button"
            variant="secondary"
            size="md"
            fullWidth
            disabled={isClockingIn}
            data-testid="cockpit-stamp-pause"
            onClick={() => void handleStamp('pause_start')}
          >
            <Coffee className="mr-2 h-4 w-4 text-warning-600" aria-hidden="true" />
            Pause starten
          </Button>
        )}
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-ink-border pt-3 text-sm">
        <Link
          to="/dashboard"
          className="inline-flex min-h-[44px] items-center gap-1.5 font-medium text-primary-ink hover:text-primary-ink hover:underline"
        >
          <span>Meine Zeit öffnen</span>
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Link>
        <Link
          to="/time-tracking"
          className="inline-flex min-h-[44px] items-center font-medium text-ink-muted hover:text-ink hover:underline"
        >
          Buchungen &amp; Historie
        </Link>
      </div>

      <GpsConsentModal
        isOpen={promptOpen}
        platform={platform}
        modus={policy?.gps_modus ?? 'optional'}
        onAllow={confirmAllow}
        onSkip={confirmSkip}
        onCancel={cancelPrompt}
      />
    </section>
  );
};
