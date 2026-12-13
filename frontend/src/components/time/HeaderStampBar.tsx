/**
 * HeaderStampBar — Persistente 1-Klick-Stempelleiste im Header (D-R1).
 *
 * Erlaubt jeder angemeldeten Rolle mit Stempelrecht (Admin, Sachbearbeiter,
 * Projektleiter, Kolonnenfuehrer, Mitarbeiter) direkt aus jeder Ansicht
 * heraus ein-/auszustempeln oder Pause zu buchen — ohne Zweit-Konto oder
 * Kiosk-Umweg. Status immer mit Icon + Text (nie nur Farbe), >= 44px Touch-Ziel.
 */
import React from 'react';
import { Coffee, LogIn, LogOut, Minus, Play } from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuth, useGpsStamp, useTimeEntry } from '../../hooks';
import { getErrorMessage } from '../../services';
import type { TimeEntryType } from '../../types';
import { cn } from '../../utils';
import { GpsConsentModal } from './GpsConsentModal';

export const HeaderStampBar: React.FC = () => {
  const { user, canStampTime, isAuthenticated, isAdmin } = useAuth();

  if (
    !isAuthenticated ||
    !canStampTime ||
    isAdmin ||
    (user?.erfassungsmodus ?? 'kommen_gehen') !== 'kommen_gehen'
  ) {
    return null;
  }

  return <HeaderStampBarInner />;
};

const HeaderStampBarInner: React.FC = () => {
  const { currentStatus, isClockingIn, clockIn } = useTimeEntry();
  const {
    policy,
    platform,
    promptOpen,
    resolveGpsCapture,
    confirmAllow,
    confirmSkip,
    cancelPrompt,
  } = useGpsStamp();

  const handleStamp = async (typ: TimeEntryType) => {
    try {
      const gpsFields = await resolveGpsCapture('Schnell-Stempeluhr Header');
      await clockIn({ typ, ...gpsFields });
      const texte: Record<TimeEntryType, string> = {
        kommen: 'Eingestempelt — Arbeitszeit läuft',
        gehen: 'Ausgestempelt — Feierabend erfasst',
        pause_start: 'Pause gestartet',
        pause_ende: 'Pause beendet — Arbeitszeit läuft',
        dienstgang: 'Dienstgang erfasst',
      };
      const offline = typeof navigator !== 'undefined' && navigator.onLine !== true;
      toast.success(
        offline ? 'Offline gespeichert — wird bei Verbindung übertragen' : texte[typ]
      );
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const statusMeta =
    currentStatus === 'checked_in'
      ? {
          label: 'Arbeitszeit läuft',
          fullLabel: 'Eingestempelt — Arbeitszeit läuft',
          icon: Play,
          chipClass: 'border-success-600/30 bg-success-50 text-success-600',
          primaryTyp: 'gehen' as TimeEntryType,
          primaryLabel: 'Feierabend',
          primaryIcon: LogOut,
          primaryClass: 'bg-danger-600 text-white hover:bg-red-800',
        }
      : currentStatus === 'on_break'
        ? {
            label: 'In Pause',
            fullLabel: 'Aktuell in Pause',
            icon: Coffee,
            chipClass: 'border-warning-600/30 bg-warning-50 text-warning-600',
            primaryTyp: 'pause_ende' as TimeEntryType,
            primaryLabel: 'Pause beenden',
            primaryIcon: Play,
            primaryClass: 'bg-primary-600 text-white hover:bg-primary-700',
          }
        : {
            label: 'Nicht gestempelt',
            fullLabel: 'Aktuell nicht eingestempelt',
            icon: Minus,
            chipClass: 'border-ink-border bg-surface-sunken text-ink-muted',
            primaryTyp: 'kommen' as TimeEntryType,
            primaryLabel: 'Arbeit starten',
            primaryIcon: LogIn,
            primaryClass: 'bg-primary-600 text-white hover:bg-primary-700',
          };

  const StatusIcon = statusMeta.icon;
  const PrimaryIcon = statusMeta.primaryIcon;

  return (
    <div
      data-tour="header-stempeln"
      className="flex shrink-0 items-center gap-1.5"
      aria-label="Schnell-Stempeluhr"
      aria-live="polite"
    >
      <span
        className={cn(
          'hidden items-center gap-1.5 rounded border px-2 py-1 text-xs font-medium md:inline-flex',
          statusMeta.chipClass
        )}
        title={statusMeta.fullLabel}
      >
        <StatusIcon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>{statusMeta.label}</span>
      </span>

      <button
        type="button"
        disabled={isClockingIn}
        onClick={() => void handleStamp(statusMeta.primaryTyp)}
        data-testid="header-stamp-primary"
        className={cn(
          'inline-flex min-h-[44px] items-center gap-1 rounded-md px-2 py-2 text-xs font-semibold transition-colors duration-150 disabled:opacity-50 sm:gap-1.5 sm:px-3 sm:text-sm',
          statusMeta.primaryClass
        )}
      >
        <PrimaryIcon className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span>{statusMeta.primaryLabel}</span>
      </button>

      {currentStatus === 'checked_in' && (
        <button
          type="button"
          disabled={isClockingIn}
          onClick={() => void handleStamp('pause_start')}
          data-testid="header-stamp-pause"
          className="hidden min-h-[44px] items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-2.5 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken disabled:opacity-50 sm:inline-flex"
        >
          <Coffee className="h-4 w-4 shrink-0 text-warning-600" aria-hidden="true" />
          <span>Pause starten</span>
        </button>
      )}

      <GpsConsentModal
        isOpen={promptOpen}
        platform={platform}
        modus={policy?.gps_modus ?? 'optional'}
        onAllow={confirmAllow}
        onSkip={confirmSkip}
        onCancel={cancelPrompt}
      />
    </div>
  );
};
