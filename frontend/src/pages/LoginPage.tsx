/**
 * LoginPage
 * Login page with centered form
 */

import React from 'react';
import { LoginForm } from '../components/auth';
import { DemoBanner } from '../components/layout/DemoBanner';
import { isAdminPortalHost } from '../utils/adminPortal';
import { BUILD_LABEL } from '../utils/buildInfo';
import { AdminLoginPage } from './AdminLoginPage';

export const LoginPage: React.FC = () => {
  if (isAdminPortalHost()) {
    return <AdminLoginPage />;
  }
  return (
    <div className="flex min-h-screen flex-col bg-surface-canvas">
      <DemoBanner />
      <div className="flex flex-1 items-center justify-center px-4 py-8">
        <LoginForm portal="employee" />
      </div>
      <footer
        data-testid="app-build-version"
        className="border-t border-ink-border bg-surface/90 px-4 py-2.5 text-center text-xs tabular-nums text-ink-muted"
      >
        {BUILD_LABEL}
      </footer>
    </div>
  );
};
