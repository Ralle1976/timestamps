/**
 * MainLayout Component — DESIGN.md v2 + UI Screen Spec § 1
 * Warmes Papier Canvas (#F7F5F0), Skip-Link, Header mit Schnell-Stempeluhr,
 * geräte-adaptive Navigation (Smartphone Bottom-Bar / Tablet Rail / Desktop Sidebar),
 * Live-Warnbanner (§ 12.1) & GoBD-Footer.
 */

import React from 'react';
import { Header } from './Header';
import { HinweisToaster } from './HinweisToaster';
import { Navigation } from './Navigation';
import { DemoBanner } from '../components/layout/DemoBanner';
import { DemoScenarioGuide } from '../components/layout/DemoScenarioGuide';
import { useIsDemoMode } from '../components/layout/demoUtils';
import { DemoTourOverlay } from '../components/layout/DemoTourOverlay';
import { LiveAlertBanner } from '../components/notifications/LiveAlertBanner';
import { QuickStampDial } from '../components/time/QuickStampDial';
import PresetOnboardingDialog from '../components/branchen/PresetOnboardingDialog';
import { isPresetOnboardingDismissed } from '../components/branchen/presetOnboardingStorage';
import { useAuthStore, useModuleFlagsStore } from '../store';
import { useI18n } from '../i18n';
import { BUILD_LABEL } from '../utils/buildInfo';

interface MainLayoutProps {
  children: React.ReactNode;
}

export const MainLayout: React.FC<MainLayoutProps> = ({ children }) => {
  const { t } = useI18n();
  const demoMode = useIsDemoMode();
  const user = useAuthStore((s) => s.user);
  const flagsGeladen = useModuleFlagsStore((s) => s.geladen);
  const storedEinstellungen = useModuleFlagsStore((s) => s.einstellungen);
  const [presetResolvedKey, setPresetResolvedKey] = React.useState<string | null>(null);
  const presetUserKey = user?.id ?? user?.email ?? 'admin';
  // Beim ersten Admin-Login hat das Branchen-Onboarding Vorrang vor der Demo-Tour (#301).
  const presetMightBlock =
    user?.rolle === 'admin' &&
    !isPresetOnboardingDismissed() &&
    !(flagsGeladen && !storedEinstellungen?.auswahl_offen);
  const presetBlocking = presetMightBlock && presetResolvedKey !== presetUserKey;
  const handlePresetResolved = React.useCallback(() => {
    setPresetResolvedKey(presetUserKey);
  }, [presetUserKey]);
  const footerCompliance = t('brand.footerCompliance');
  const resolvedFooterCompliance =
    footerCompliance !== 'brand.footerCompliance'
      ? footerCompliance
      : 'DSGVO- & GoBD-konforme Zeiterfassung';
  return (
    <div className="flex min-h-[100dvh] flex-col overflow-x-clip bg-surface-canvas text-ink">
      <a
        href="#hauptinhalt"
        className="sr-only focus:not-sr-only focus:fixed focus:start-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-ink focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-surface"
      >
        Zum Hauptinhalt springen
      </a>
      <DemoBanner />
      <Header />
      <HinweisToaster />
      <div className="flex min-h-0 min-w-0 flex-1 flex-col md:flex-row">
        <Navigation />
        <div className="flex min-w-0 flex-1 flex-col">
          <LiveAlertBanner />
          <main
            id="hauptinhalt"
            className="mx-auto w-full min-w-0 max-w-[1440px] flex-1 px-4 py-6 pb-24 sm:px-6 md:pb-16 lg:px-8"
          >
            {children}
          </main>
          <footer
            data-testid="app-build-version"
            className="mb-16 border-t border-ink-border bg-surface/90 px-4 py-3 text-xs text-ink-muted sm:px-6 md:mb-0 lg:px-8"
          >
            <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2 tabular-nums">
              <span>{BUILD_LABEL}</span>
              <span>{resolvedFooterCompliance}</span>
            </div>
          </footer>
        </div>
      </div>
      {/* Hier und nicht in App.tsx: das Kiosk-Terminal laeuft ohne MainLayout und darf den Dialog nie zeigen. */}
      <PresetOnboardingDialog onResolved={handlePresetResolved} />
      <QuickStampDial />
      {demoMode && <DemoScenarioGuide />}
      {demoMode && (
        <DemoTourOverlay
          scope="app"
          active={demoMode}
          role={user?.rolle}
          deferAutoStart={presetBlocking}
        />
      )}
    </div>
  );
};
