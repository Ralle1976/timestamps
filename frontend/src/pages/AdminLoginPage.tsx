/**
 * AdminLoginPage
 * Separates Anmelde-Portal fuer Administratoren (/admin/login oder admin.*-Subdomain).
 * Zeigt links das geschützte Original-Admin-Login und im Demo-Modus rechts den separaten
 * Admin-Demo-Schnellstart.
 */

import React from 'react';
import { DemoQuickstartPanel, LoginForm } from '../components/auth';
import { DemoBanner } from '../components/layout/DemoBanner';
import { useIsDemoMode } from '../components/layout/demoUtils';
import { BUILD_LABEL } from '../utils/buildInfo';
import { PublicHeader } from '../components/layout/PublicHeader';

export const AdminLoginPage: React.FC = () => {
  const demoMode = useIsDemoMode();

  return (
    <div className="flex min-h-screen flex-col bg-surface-canvas text-ink">
      <DemoBanner />
      <PublicHeader tagline="Admin-Portal" />
      <main className="flex flex-1 items-center justify-center px-4 py-8">
        {demoMode ? (
          <div className="grid w-full max-w-4xl grid-cols-1 items-start justify-items-center gap-6 md:grid-cols-2">
            <LoginForm portal="admin" />
            <DemoQuickstartPanel portal="admin" />
          </div>
        ) : (
          <LoginForm portal="admin" />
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
