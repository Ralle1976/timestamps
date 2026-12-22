/**
 * DSGVO-Standortabfrage & Plattform-Hilfe (iOS Safari / Android Chrome / Desktop).
 * Blockiert die Zeiterfassung niemals: Mitarbeiter koennen Standort teilen
 * oder den Stempel jederzeit ohne GPS fortsetzen (sofern Mandanten-Policy es zulaesst).
 */
import React from 'react';
import { createPortal } from 'react-dom';
import { HelpCircle, MapPin, ShieldCheck, Smartphone, X } from 'lucide-react';
import { Button } from '../common';
import { useI18n } from '../../i18n';
import type { GpsPlatform } from '../../types';

interface GpsConsentModalProps {
  isOpen: boolean;
  platform: GpsPlatform;
  modus: string;
  onAllow: () => void;
  onSkip: () => void;
  onCancel: () => void;
}

export const GpsConsentModal: React.FC<GpsConsentModalProps> = ({
  isOpen,
  platform,
  modus,
  onAllow,
  onSkip,
  onCancel,
}) => {
  const { t } = useI18n();
  if (!isOpen) return null;

  const isHardMandatory = modus === 'immer_pflicht_mit_consent' || modus === 'aussendienst_pflicht';

  const dialog = (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="gps-consent-title"
    >
      <div className="w-full max-w-md rounded-lg border border-ink-border bg-surface p-5 text-ink">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2">
            <MapPin className="h-5 w-5 shrink-0 text-primary-ink" aria-hidden="true" />
            <h2 id="gps-consent-title" className="text-base font-semibold">
              {t('gps.consent.title')}
            </h2>
          </div>
          <button
            type="button"
            onClick={onCancel}
            aria-label={t('common.close') !== 'common.close' ? t('common.close') : 'Dialog schließen'}
            className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-md text-ink-muted hover:bg-surface-sunken"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <p className="mt-3 text-sm text-ink-muted">{t('gps.consent.description')}</p>

        <div className="mt-3 rounded-md border border-ink-border bg-surface-sunken p-3 text-xs text-ink">
          <div className="flex items-center gap-1.5 font-semibold">
            <ShieldCheck className="h-4 w-4 text-success-600" aria-hidden="true" />
            <span>{t('gps.consent.gdprTitle')}</span>
          </div>
          <p className="mt-1 text-ink-muted">{t('gps.consent.gdprBody')}</p>
        </div>

        <div className="mt-3 rounded-md border border-ink-border bg-surface p-3 text-xs">
          <div className="flex items-center gap-1.5 font-semibold text-ink">
            <Smartphone className="h-4 w-4 text-primary-ink" aria-hidden="true" />
            <span>
              {platform === 'ios'
                ? t('gps.consent.helpIosTitle')
                : platform === 'android'
                  ? t('gps.consent.helpAndroidTitle')
                  : t('gps.consent.helpDesktopTitle')}
            </span>
          </div>
          <p className="mt-1 text-ink-muted">
            {platform === 'ios'
              ? t('gps.consent.helpIosBody')
              : platform === 'android'
                ? t('gps.consent.helpAndroidBody')
                : t('gps.consent.helpDesktopBody')}
          </p>
        </div>

        {isHardMandatory && (
          <div className="mt-3 flex items-start gap-2 rounded-md border border-warning-600/30 bg-warning-50 p-2.5 text-xs text-warning-600">
            <HelpCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{t('gps.consent.mandatoryNote')}</span>
          </div>
        )}

        <div className="mt-5 flex flex-col gap-2 sm:flex-row sm:justify-end">
          <Button variant="secondary" onClick={onSkip} data-testid="gps-consent-skip" className="min-h-[44px]">
            {t('gps.consent.skipButton')}
          </Button>
          <Button variant="primary" onClick={onAllow} data-testid="gps-consent-allow" className="min-h-[44px]">
            <MapPin className="me-1.5 h-4 w-4" aria-hidden="true" />
            {t('gps.consent.allowButton')}
          </Button>
        </div>
      </div>
    </div>
  );

  // Mounted in a header or a card the prompt hung on that surface (glass rule of the default
  // design, #152) and disappeared under a confirm dialog that waits below <body> for this
  // answer ("Buchung wechseln"). There is no document on the server; there it renders in place.
  return typeof document !== 'undefined' ? createPortal(dialog, document.body) : dialog;
};
