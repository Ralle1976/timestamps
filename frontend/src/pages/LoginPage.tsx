/**
 * LoginPage
 * Zentriertes Original-Login in Produktion; in DEMO_MODE sauber zweigeteilt:
 * Links unverfälschter Original-Login, rechts separater DemoQuickstartPanel
 * (60-Min.-DSGVO-Sandbox, 4 Praxis-Rollen, diskret eingeklappte Admin-Vorschau).
 */

import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Code2, PlayCircle, Scale } from 'lucide-react';
import { DemoQuickstartPanel, LoginForm } from '../components/auth';
import { DemoBanner } from '../components/layout/DemoBanner';
import { useIsDemoMode } from '../components/layout/demoUtils';
import { isAdminPortalHost } from '../utils/adminPortal';
import { BUILD_LABEL } from '../utils/buildInfo';
import { AdminLoginPage } from './AdminLoginPage';
import { PublicHeader } from '../components/layout/PublicHeader';
import { DEMO_STEP_VIDEOS } from '../data/videoGuides';

export const LoginPage: React.FC = () => {
  const demoMode = useIsDemoMode();

  if (isAdminPortalHost()) {
    return <AdminLoginPage />;
  }

  return (
    <div className="flex min-h-screen flex-col bg-surface-canvas">
      <DemoBanner />
      <PublicHeader tagline="Open-Source Zeiterfassung" />
      <main className="flex-1 px-4 py-6 sm:py-10">
        {demoMode ? (
          <div className="mx-auto w-full max-w-5xl space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-ink-border pb-3 text-xs">
              <Link
                to="/landing"
                data-testid="login-back-landing-link"
                className="inline-flex min-h-[24px] items-center gap-1.5 font-semibold text-primary-ink hover:underline"
              >
                <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Zur Produkt-Übersicht (Landingpage)</span>
              </Link>
              <div className="flex flex-wrap items-center gap-3 text-ink-muted">
                <Link
                  to="/rechtskompass"
                  className="inline-flex min-h-[24px] items-center gap-1 hover:text-ink hover:underline"
                >
                  <Scale className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
                  <span>Rechtskompass</span>
                </Link>
                <Link
                  to="/demo-videos"
                  className="inline-flex min-h-[24px] items-center gap-1 hover:text-ink hover:underline"
                >
                  <PlayCircle className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
                  <span>{DEMO_STEP_VIDEOS.length} Erklärvideos</span>
                </Link>
                <a
                  href="/api-sandbox/"
                  className="inline-flex min-h-[24px] items-center gap-1 hover:text-ink hover:underline"
                >
                  <Code2 className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
                  <span>REST-API-Sandbox</span>
                </a>
              </div>
            </div>

            <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12 lg:gap-8">
              <div className="flex flex-col items-center lg:col-span-5 lg:items-start">
                <div className="mb-2 text-xs font-semibold text-ink-muted">
                  Original-Login (wie im Echtbetrieb)
                </div>
                <LoginForm portal="employee" />
              </div>

              <div className="flex flex-col items-center lg:col-span-7 lg:items-end">
                <div className="mb-2 w-full max-w-lg text-xs font-semibold text-ink-muted">
                  Separater Demo-Schnellstart &amp; Sandbox
                </div>
                <DemoQuickstartPanel portal="employee" />
              </div>
            </div>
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
