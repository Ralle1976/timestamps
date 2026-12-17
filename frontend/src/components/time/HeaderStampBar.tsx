/**
 * HeaderStampBar — Persistente 1-Klick-Stempelleiste im Header (D-R1).
 *
 * Erlaubt jeder angemeldeten Rolle mit Stempelrecht (Admin, Sachbearbeiter,
 * Projektleiter, Kolonnenfuehrer, Mitarbeiter) direkt aus jeder Ansicht
 * heraus ein-/auszustempeln oder Pause zu buchen — ohne Zweit-Konto oder
 * Kiosk-Umweg. Status immer mit Icon + Text (nie nur Farbe), >= 44px Touch-Ziel.
 *
 * Gehoert zum Modul „Stempeluhr": hat der Mandant es abgeschaltet, erscheint
 * die Leiste nicht (GitHub #43); der Server nimmt dann auch keine Stempel an.
 */
import React from 'react';
import { Coffee, Clock, LogIn, LogOut, Minus, Play } from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuth, useGpsStamp, useMeineZeitStatus, useModuleFlags, useTimeEntry } from '../../hooks';
import { getErrorMessage } from '../../services';
import type { TimeEntryType } from '../../types';
import { cn } from '../../utils';
import { GpsConsentModal } from './GpsConsentModal';
import { toastClockDriftWarnung } from './clockDriftToast';

export const HeaderStampBar: React.FC = () => {
  const { user, canStampTime, isAuthenticated, isAdmin } = useAuth();
  const { geladen, istAktiv } = useModuleFlags();

  if (
    !isAuthenticated ||
    !canStampTime ||
    isAdmin ||
    (geladen && !istAktiv('stempeluhr')) ||
    (user?.erfassungsmodus ?? 'kommen_gehen') !== 'kommen_gehen'
  ) {
    return null;
  }

  return <HeaderStampBarInner />;
};

const HeaderStampBarInner: React.FC = () => {
  const { currentStatus, isClockingIn, clockIn } = useTimeEntry();
  const meineStatus = useMeineZeitStatus(currentStatus, isClockingIn);
  const {
    policy,
    platform,
    promptOpen,
    resolveGpsCapture,
    confirmAllow,
    confirmSkip,
    cancelPrompt,
  } = useGpsStamp();

  // Also while on break: after 'gehen' + 'pause_start' the server reports
  // 'pause', and "Pause beenden" is then the start of work (#38).
  const ruhezeitAktiv =
    (currentStatus === 'checked_out' || currentStatus === 'on_break') &&
    Boolean(meineStatus?.ruhezeit_aktiv);
  const ruhezeitFreiAbText = (() => {
    const iso = meineStatus?.ruhezeit_frei_ab;
    if (!iso) return '';
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return '';
    try {
      return new Intl.DateTimeFormat('de-DE', {
        timeZone: meineStatus?.arbzg_zeitzone || 'Europe/Berlin',
        day: '2-digit',
        month: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
      }).format(d);
    } catch {
      return '';
    }
  })();

  const handleStamp = async (typ: TimeEntryType) => {
    try {
      const gpsFields = await resolveGpsCapture('Schnell-Stempeluhr Header');
      const response = await clockIn({ typ, ...gpsFields });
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
      toastClockDriftWarnung(response?.clock_drift_warnung);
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
          primaryClass: 'bg-danger-600 text-[var(--zr-danger-contrast)] hover:opacity-90',
        }
      : ruhezeitAktiv
      ? {
          label: 'Ruhezeit aktiv',
          fullLabel: ruhezeitFreiAbText
            ? `ArbZG §5 Ruhezeit bis ${ruhezeitFreiAbText} Uhr`
            : 'ArbZG §5 11-Stunden-Ruhezeit aktiv',
          icon: Clock,
          chipClass: 'border-warning-600/40 bg-warning-50 text-warning-600',
          primaryTyp: (currentStatus === 'on_break' ? 'pause_ende' : 'kommen') as TimeEntryType,
          // Below sm the status chip is hidden and the row has room, so the
          // button names the reason itself. From sm on the row is too tight
          // (landscape phones): short label, the chip follows from md.
          primaryLabel: ruhezeitFreiAbText ? (
            <>
              <span className="sm:hidden">Ruhezeit bis </span>
              <span className="hidden sm:inline">Ab </span>
              {ruhezeitFreiAbText}
            </>
          ) : (
            'Ruhezeit'
          ),
          primaryIcon: Clock,
          // Legible although disabled: on phones this is the only header statement of the deadline.
          primaryClass:
            'bg-surface-sunken text-ink border border-ink-border disabled:opacity-100',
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
          primaryClass: 'bg-primary-600 text-primary-contrast hover:bg-primary-700',
        }
      : {
              label: 'Nicht gestempelt',
              fullLabel: 'Aktuell nicht eingestempelt',
              icon: Minus,
              chipClass: 'border-ink-border bg-surface-sunken text-ink-muted',
              primaryTyp: 'kommen' as TimeEntryType,
              primaryLabel: 'Arbeit starten',
              primaryIcon: LogIn,
              primaryClass: 'bg-primary-600 text-primary-contrast hover:bg-primary-700',
            };

  const StatusIcon = statusMeta.icon;
  const PrimaryIcon = statusMeta.primaryIcon;

  return (
    <div
      data-tour="header-stempeln"
      className="flex min-w-0 flex-wrap items-center gap-1.5"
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
        disabled={isClockingIn || ruhezeitAktiv}
        onClick={() => void handleStamp(statusMeta.primaryTyp)}
        title={ruhezeitAktiv ? statusMeta.fullLabel : undefined}
        // Names the reason where the chip is hidden and the label stays short.
        aria-label={ruhezeitAktiv ? statusMeta.fullLabel : undefined}
        data-testid="header-stamp-primary"
        className={cn(
          'inline-flex min-h-[44px] items-center gap-1 rounded-md px-2 py-2 text-xs font-semibold transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-60 sm:gap-1.5 sm:px-3 sm:text-sm',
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
