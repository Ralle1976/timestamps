/**
 * LoginPage
 * Centered login view in production; responsive Hero + Demo-Start Erklärbär Landingpage in DEMO_MODE.
 */

import React from 'react';
import { Clock, Container, RefreshCw, ShieldCheck } from 'lucide-react';
import { LoginForm } from '../components/auth';
import { DemoBanner } from '../components/layout/DemoBanner';
import { DemoLandingGuide } from '../components/layout/DemoLandingGuide';
import { useIsDemoMode } from '../components/layout/demoUtils';
import { isAdminPortalHost } from '../utils/adminPortal';
import { BUILD_LABEL } from '../utils/buildInfo';
import { AdminLoginPage } from './AdminLoginPage';

export const LoginPage: React.FC = () => {
  const demoMode = useIsDemoMode();

  if (isAdminPortalHost()) {
    return <AdminLoginPage />;
  }

  return (
    <div className="flex min-h-screen flex-col bg-surface-canvas">
      <DemoBanner />
      <main className="flex-1 px-4 py-6 sm:py-8">
        {demoMode ? (
          <div className="mx-auto w-full max-w-6xl space-y-8">
            <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12 lg:gap-8">
              <div className="space-y-5 rounded-xl border border-ink-border bg-surface p-6 shadow-sm lg:col-span-7">
                <div className="inline-flex items-center gap-2 rounded-full border border-primary-600/30 bg-primary-50/70 px-3 py-1 text-xs font-semibold text-primary-700">
                  <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Self-Hosted Arbeitszeit, Aufträge &amp; Kolonnen</span>
                </div>
                <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
                  TimeStamps — klare Zeiterfassung für Betrieb, Baustelle &amp; Büro
                </h1>
                <p className="text-sm leading-relaxed text-ink-muted sm:text-base">
                  Erfasse Arbeitszeiten, Pausen, Aufträge und komplette Kolonnen per Smartphone,
                  Desktop oder Kiosk — inklusive GoBD-Audit-Hash-Chain, automatischem
                  ArbZG-/Zeitzonen-Schutz und Offline-PWA-Synchronisierung direkt auf deinem
                  eigenen Docker-Server.
                </p>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div className="rounded-lg border border-ink-border bg-surface-canvas p-3">
                    <div className="flex items-center gap-1.5 text-xs font-bold text-ink">
                      <RefreshCw className="h-3.5 w-3.5 text-primary-600" aria-hidden="true" />
                      <span>Offline &amp; FIFO-Sync</span>
                    </div>
                    <p className="mt-1 text-[11px] leading-snug text-ink-muted">
                      Stempeln ohne Netz; automatischer Abgleich in exakter Reihenfolge.
                    </p>
                  </div>
                  <div className="rounded-lg border border-ink-border bg-surface-canvas p-3">
                    <div className="flex items-center gap-1.5 text-xs font-bold text-ink">
                      <ShieldCheck className="h-3.5 w-3.5 text-primary-600" aria-hidden="true" />
                      <span>ArbZG &amp; GoBD-sicher</span>
                    </div>
                    <p className="mt-1 text-[11px] leading-snug text-ink-muted">
                      Server-Zeitstempel, Storno statt Löschen und DATEV-Export.
                    </p>
                  </div>
                  <div className="rounded-lg border border-ink-border bg-surface-canvas p-3">
                    <div className="flex items-center gap-1.5 text-xs font-bold text-ink">
                      <Container className="h-3.5 w-3.5 text-primary-600" aria-hidden="true" />
                      <span>Docker-First Setup</span>
                    </div>
                    <p className="mt-1 text-[11px] leading-snug text-ink-muted">
                      Container-basiert auf eigener Hardware, leicht zu sichern.
                    </p>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2 pt-1 text-xs">
                  <a
                    href="#demo-landing-guide-heading"
                    className="inline-flex min-h-[36px] items-center rounded-md border border-ink-strong bg-surface-canvas px-3 py-1.5 font-semibold text-ink hover:bg-surface-sunken"
                  >
                    Demo-Einstieg &amp; Rollen ↓
                  </a>
                  <a
                    href="#landing-videos"
                    className="inline-flex min-h-[36px] items-center rounded-md border border-primary-600/40 bg-primary-50/70 px-3 py-1.5 font-semibold text-primary-700 hover:bg-primary-100"
                  >
                    Vertonte Videos ansehen ↓
                  </a>
                </div>
              </div>

              <div className="flex justify-center lg:col-span-5 lg:justify-end">
                <LoginForm portal="employee" />
              </div>
            </div>

            <DemoLandingGuide />
          </div>
        ) : (
          <div className="flex min-h-[calc(100vh-8rem)] items-center justify-center">
            <LoginForm portal="employee" />
          </div>
        )}
      </main>
      <footer
        data-testid="app-build-version"
        className="border-t border-ink-border bg-surface/90 px-4 py-2.5 text-center text-xs tabular-nums text-ink-muted"
      >
        {BUILD_LABEL}
      </footer>
    </div>
  );
};
