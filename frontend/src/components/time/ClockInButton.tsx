/**
 * ClockInButton Component — Kristallklare Stempel-UX (Handwerk-/Bau-Cockpit)
 *
 * Zeigt jederzeit unmissverstaendlich den aktuellen Arbeitsstatus (Icon + Text,
 * nie nur Farbe) und bietet selbsterklaerende, touch-taugliche (>= 44px) Aktionen:
 *   - Nicht eingestempelt  -> "Arbeit starten (Kommen)"
 *   - Arbeitszeit laeuft   -> "Pause starten" & "Feierabend (Gehen)"
 *   - In Pause             -> "Pause beenden" & "Feierabend (Gehen)"
 */

import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, Briefcase, Clock, LogIn, LogOut, Coffee, Play, Minus, MapPin } from 'lucide-react';
import { useGpsStamp, useMeineZeitStatus, useTimeEntry } from '../../hooks';
import { useI18n } from '../../i18n';
import { Button } from '../common';
import { TimezoneSelector } from './TimezoneSelector';
import { toastClockDriftWarnung } from './clockDriftToast';
import { GpsConsentModal } from './GpsConsentModal';
import { cn } from '../../utils';
import { getErrorMessage } from '../../services';
import { formatGpsStatusLabel } from '../gps/osmUtils';
import toast from 'react-hot-toast';
import type { GpsCaptureFields, TimeEntryType } from '../../types';

interface ClockInButtonProps {
  kolonneId?: string;
  auftragId?: string;
  className?: string;
}

function formatDateTimeInTz(iso: string | null | undefined, timeZone: string = 'Europe/Berlin'): string {
  if (!iso) return '';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return '';
  try {
    return new Intl.DateTimeFormat('de-DE', {
      timeZone,
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(dt);
  } catch {
    return dt.toLocaleString('de-DE');
  }
}

export const ClockInButton: React.FC<ClockInButtonProps> = ({
  kolonneId,
  auftragId,
  className,
}) => {
  const { t } = useI18n();
  const {
    policy,
    platform,
    consentChoice,
    promptOpen,
    isCapturingGps,
    resolveGpsCapture,
    confirmAllow,
    confirmSkip,
    cancelPrompt,
    setConsentPreference,
  } = useGpsStamp();
  const {
    currentStatus,
    isClockingIn,
    clockIn,
    selectedTimezone,
    setSelectedTimezone,
  } = useTimeEntry();
  const meineStatus = useMeineZeitStatus(currentStatus, isClockingIn);
  const [notiz, setNotiz] = useState('');
  const [lastGpsCapture, setLastGpsCapture] = useState<GpsCaptureFields | null>(null);

  const handleClockAction = async (typ: TimeEntryType) => {
    try {
      const gpsFields = await resolveGpsCapture('Arbeitszeiterfassung');
      setLastGpsCapture(gpsFields);
      const response = await clockIn({
        typ,
        kolonne_id: kolonneId,
        auftrag_id: auftragId,
        notiz: notiz || undefined,
        event_timezone: selectedTimezone,
        ...gpsFields,
      });

      const messages: Record<TimeEntryType, string> = {
        kommen: 'Eingestempelt — Arbeitszeit läuft',
        gehen: 'Ausgestempelt — Feierabend erfasst',
        pause_start: 'Pause gestartet',
        pause_ende: 'Pause beendet — Arbeitszeit läuft weiter',
        dienstgang: 'Dienstgang erfasst',
      };

      const offline = navigator.onLine !== true;
      toast.success(
        offline
          ? 'Offline gespeichert — wird beim nächsten Sync übertragen'
          : messages[typ]
      );
      toastClockDriftWarnung(response?.clock_drift_warnung);
      setNotiz('');
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  };

  // Also while on break: after 'gehen' + 'pause_start' the server reports
  // 'pause', and "Pause beenden" is then the start of work (#38).
  const ruhezeitAktiv =
    (currentStatus === 'checked_out' || currentStatus === 'on_break') &&
    Boolean(meineStatus?.ruhezeit_aktiv);
  const ruhezeitTz = meineStatus?.arbzg_zeitzone || selectedTimezone || 'Europe/Berlin';
  const ruhezeitFreiAbLabel = formatDateTimeInTz(meineStatus?.ruhezeit_frei_ab, ruhezeitTz);
  const letztesSchichtendeLabel = formatDateTimeInTz(meineStatus?.letztes_schichtende_am, ruhezeitTz);
  // Disabled buttons are not focusable, so the reason is repeated as tooltip.
  const ruhezeitTitle =
    ruhezeitAktiv && ruhezeitFreiAbLabel
      ? `ArbZG §5 Ruhezeit aktiv bis ${ruhezeitFreiAbLabel} Uhr`
      : undefined;

  const statusMeta =
    currentStatus === 'checked_in'
      ? {
          badge: 'Eingestempelt — Arbeitszeit läuft',
          hinweis: 'Tippen Sie für eine gesetzliche Pause oder zum Schichtende auf Feierabend.',
          icon: Play,
          badgeClass: 'border-success-600/30 bg-success-50 text-success-600',
        }
      : ruhezeitAktiv
      ? {
          badge: 'Gesetzliche Ruhezeit aktiv (ArbZG §5)',
          hinweis: ruhezeitFreiAbLabel
            ? `Zwischen zwei Schichten sind mindestens 11 Stunden Pause vorgeschrieben. Nächster Arbeitsbeginn ab ${ruhezeitFreiAbLabel} Uhr.`
            : 'Zwischen zwei Schichten sind mindestens 11 Stunden Ruhezeit vorgeschrieben.',
          icon: Clock,
          badgeClass: 'border-warning-600/40 bg-warning-50 text-warning-600',
        }
      : currentStatus === 'on_break'
      ? {
          badge: 'Aktuell in der Pause',
          hinweis: 'Arbeitszeit ist pausiert. Beenden Sie die Pause, um weiterzuarbeiten, oder buchen Sie direkt Feierabend.',
          icon: Coffee,
          badgeClass: 'border-warning-600/30 bg-warning-50 text-warning-600',
        }
      : {
          badge: 'Nicht eingestempelt',
          hinweis: 'Starten Sie Ihren Arbeitstag mit einem Klick — serverseitige Uhrzeit wird revisionssicher erfasst.',
          icon: Minus,
          badgeClass: 'border-ink-border bg-surface-sunken text-ink-muted',
        };

  const StatusIcon = statusMeta.icon;

  return (
    <div
      data-tour="stamp-panel"
      className={cn(
        'zr-schichtkante-akzent w-full max-w-xl rounded-lg border border-ink-border bg-surface p-5 sm:p-6',
        className
      )}
      aria-live="polite"
    >
      {/* Offener Stempel vor heute, auch Wochen alt (#92) - bis zum Abschluss der Schicht sichtbar */}
      {meineStatus?.offener_vortag_am && (
        <div
          role="alert"
          data-testid="offener-vortag-warning"
          className="mb-4 flex flex-col gap-2 rounded-md border border-warning-600/40 bg-warning-50 p-3 text-xs text-ink sm:flex-row sm:items-center sm:justify-between"
        >
          <div className="flex items-start gap-2">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warning-600" aria-hidden="true" />
            <div>
              <p className="font-semibold text-ink">
                Offener Stempel vom {new Date(meineStatus.offener_vortag_am).toLocaleDateString('de-DE')}
              </p>
              <p className="text-ink-muted">
                Diese Schicht ist noch nicht abgeschlossen. Stempeln Sie zum Schichtende Feierabend oder holen Sie das Ausstempeln als Zeitkorrektur nach.
              </p>
            </div>
          </div>
          <Link
            to="/antraege?tab=zeit"
            data-testid="offener-vortag-fix-link"
            className="inline-flex min-h-[44px] shrink-0 items-center justify-center rounded-md border border-warning-600/40 bg-surface px-3 py-2 font-semibold text-ink hover:bg-surface-sunken"
          >
            Jetzt nachholen
          </Link>
        </div>
      )}

      {/* Hinweis bei aktiver 11-Stunden-Ruhezeit (ArbZG §5) */}
      {ruhezeitAktiv && (
        <div
          role="status"
          data-testid="arbzg-ruhezeit-banner"
          className="mb-4 rounded-md border border-warning-600/40 bg-warning-50 p-3 text-xs text-ink"
        >
          <div className="flex items-start gap-2">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warning-600" aria-hidden="true" />
            <div className="space-y-1">
              <p className="font-semibold text-ink">
                11-Stunden-Ruhezeit noch nicht abgeschlossen (ArbZG §5)
              </p>
              <p className="text-ink-muted">
                {letztesSchichtendeLabel
                  ? `Letztes Schichtende (Gehen): ${letztesSchichtendeLabel} Uhr. `
                  : ''}
                {ruhezeitFreiAbLabel
                  ? `Die Arbeit darf erst wieder ab ${ruhezeitFreiAbLabel} Uhr (${ruhezeitTz}) aufgenommen werden.`
                  : 'Ein erneutes Einstempeln ist nach Ablauf der 11-Stunden-Ruhezeit wieder möglich.'}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Klarer Zustandskontext */}
      <div className="flex flex-col items-center text-center">
        <span
          data-testid="stamp-status-badge"
          className={cn(
            'inline-flex items-center gap-2 rounded-md border px-3 py-1.5 text-sm font-semibold',
            statusMeta.badgeClass
          )}
        >
          <StatusIcon className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{statusMeta.badge}</span>
        </span>
        <p className="mt-2 max-w-md text-xs text-ink-muted sm:text-sm">
          {statusMeta.hinweis}
        </p>
      </div>

      {/* Eindeutige Aktions-Buttons (>= 44px Touch-Fläche) */}
      <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:justify-center sm:gap-2">
        {currentStatus === 'checked_out' && (
          <button
            type="button"
            onClick={() => void handleClockAction('kommen')}
            disabled={isClockingIn || ruhezeitAktiv}
            title={ruhezeitTitle}
            data-testid="stamp-btn-kommen"
            className="inline-flex min-h-[56px] w-full items-center justify-center gap-2.5 rounded-lg bg-primary-600 px-6 py-3.5 text-base font-semibold text-primary-contrast transition-colors duration-150 hover:bg-primary-700 disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto sm:min-w-[260px]"
          >
            <LogIn className="h-5 w-5 shrink-0" aria-hidden="true" />
            <span>
              {ruhezeitAktiv && ruhezeitFreiAbLabel
                ? `Ruhezeit bis ${ruhezeitFreiAbLabel}`
                : 'Arbeit starten (Kommen)'}
            </span>
          </button>
        )}

        {currentStatus === 'checked_in' && (
          <>
            <button
              type="button"
              onClick={() => void handleClockAction('pause_start')}
              disabled={isClockingIn}
              data-testid="stamp-btn-pause-start"
              className="inline-flex min-h-[52px] sm:flex-auto items-center justify-center gap-2 rounded-lg border border-ink-strong bg-surface px-3 py-3 text-base font-semibold text-ink transition-colors duration-150 hover:bg-surface-sunken disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Coffee className="h-5 w-5 shrink-0 text-warning-600" aria-hidden="true" />
              <span className="whitespace-nowrap">Pause starten</span>
            </button>
            <button
              type="button"
              onClick={() => void handleClockAction('dienstgang')}
              disabled={isClockingIn}
              data-testid="stamp-btn-dienstgang"
              className="inline-flex min-h-[52px] sm:flex-auto items-center justify-center gap-2 rounded-lg border border-ink-strong bg-surface px-3 py-3 text-base font-semibold text-ink transition-colors duration-150 hover:bg-surface-sunken disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Briefcase className="h-5 w-5 shrink-0 text-primary-600" aria-hidden="true" />
              <span className="whitespace-nowrap">Dienstgang</span>
            </button>
            <button
              type="button"
              onClick={() => void handleClockAction('gehen')}
              disabled={isClockingIn}
              data-testid="stamp-btn-gehen"
              className="inline-flex min-h-[52px] sm:flex-auto items-center justify-center gap-2 rounded-lg bg-danger-600 px-3 py-3 text-base font-semibold text-[var(--zr-danger-contrast)] transition-colors duration-150 hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <LogOut className="h-5 w-5 shrink-0" aria-hidden="true" />
              <span className="whitespace-nowrap">Feierabend (Gehen)</span>
            </button>
          </>
        )}

        {currentStatus === 'on_break' && (
          <>
            <button
              type="button"
              onClick={() => void handleClockAction('pause_ende')}
              disabled={isClockingIn || ruhezeitAktiv}
              title={ruhezeitTitle}
              data-testid="stamp-btn-pause-ende"
              className="inline-flex min-h-[52px] flex-1 items-center justify-center gap-2 rounded-lg bg-primary-600 px-5 py-3 text-base font-semibold text-primary-contrast transition-colors duration-150 hover:bg-primary-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Play className="h-5 w-5 shrink-0" aria-hidden="true" />
              <span>
                {ruhezeitAktiv && ruhezeitFreiAbLabel
                  ? `Ruhezeit bis ${ruhezeitFreiAbLabel}`
                  : 'Pause beenden'}
              </span>
            </button>
            <Button
              type="button"
              variant="danger"
              size="lg"
              onClick={() => void handleClockAction('gehen')}
              disabled={isClockingIn}
              data-testid="stamp-btn-gehen"
              className="min-h-[52px] flex-1"
            >
              <LogOut className="mr-2 h-5 w-5 shrink-0" aria-hidden="true" />
              <span className="whitespace-nowrap">Feierabend (Gehen)</span>
            </Button>
          </>
        )}
      </div>

      {/* Optionale Notiz & Zeitzone */}
      <div className="mt-4 space-y-3">
        <div>
          <label htmlFor="clockin-notiz" className="sr-only">
            Optionale Notiz zum Stempel
          </label>
          <input
            id="clockin-notiz"
            type="text"
            value={notiz}
            onChange={(e) => setNotiz(e.target.value)}
            placeholder="Notiz zum Stempel (z. B. Baustelle)"
            className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted"
            disabled={isClockingIn}
          />
        </div>

        {meineStatus?.rundung_einstellung && (
          <div
            data-testid="stamp-rundung-info"
            className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-ink-border bg-surface-sunken/70 px-3 py-2 text-xs text-ink-muted"
          >
            <span className="inline-flex items-center gap-1.5 font-medium text-ink">
              <Clock className="h-3.5 w-3.5 shrink-0 text-primary-600" aria-hidden="true" />
              Zeittakt (Rundung):
            </span>
            <span className="font-semibold text-ink">
              {(() => {
                const raw = meineStatus.rundung_einstellung;
                if (raw === 'keine' || raw?.includes('KEINE')) return 'Minutengenau (keine Rundung)';
                if (raw === '5_min' || raw?.includes('FUENF_MIN')) return '5-Min.-Takt';
                if (raw === '15_min' || raw?.includes('FUENFZEHN_MIN')) return '15-Min.-Takt';
                if (raw === '30_min' || raw?.includes('DREISSIG_MIN')) return '30-Min.-Takt';
                return raw;
              })()}
            </span>
          </div>
        )}

        <TimezoneSelector
          value={selectedTimezone}
          onChange={setSelectedTimezone}
          disabled={isClockingIn}
          compact
        />

        {policy?.effective_enabled && (
          <div className="space-y-1.5 rounded-md border border-ink-border bg-surface-sunken px-3 py-2 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-ink-muted">
                <MapPin className="h-3.5 w-3.5 text-primary-600" aria-hidden="true" />
                {isCapturingGps
                  ? t('gps.capture.capturing')
                  : consentChoice === true
                    ? t('gps.capture.enabledBadge')
                    : consentChoice === false
                      ? t('gps.capture.skippedBadge')
                      : t('gps.capture.askOnStampBadge')}
              </span>
              <button
                type="button"
                onClick={() => setConsentPreference(consentChoice !== true)}
                className="min-h-[44px] rounded px-3 py-2 font-medium text-primary-ink hover:bg-surface"
              >
                {consentChoice === true ? t('gps.capture.turnOff') : t('gps.capture.turnOn')}
              </button>
            </div>
            {lastGpsCapture?.gps_status && (
              <div
                data-testid="stamp-last-gps-status"
                className="flex flex-wrap items-center gap-1.5 text-[11px] text-ink-muted"
              >
                <span>{formatGpsStatusLabel(t, lastGpsCapture.gps_status)}</span>
                {lastGpsCapture.gps_accuracy_m != null && (
                  <span className="tabular-nums">
                    · ±{Math.round(lastGpsCapture.gps_accuracy_m)} m
                  </span>
                )}
                {lastGpsCapture.gps_platform && (
                  <span>· {t(`gps.platforms.${lastGpsCapture.gps_platform}`)}</span>
                )}
              </div>
            )}
          </div>
        )}
      </div>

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
