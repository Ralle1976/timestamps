/**
 * AdminLoginPage
 * Separates Anmelde-Portal fuer Administratoren (/admin/login oder admin.*-Subdomain).
 */

import React from 'react';
import { LoginForm } from '../components/auth';
import { DemoBanner } from '../components/layout/DemoBanner';
import { BUILD_LABEL } from '../utils/buildInfo';

export const AdminLoginPage: React.FC = () => {
  return (
    <div className="flex min-h-screen flex-col bg-slate-900">
      <DemoBanner />
      <div className="flex flex-1 items-center justify-center px-4 py-8">
        <LoginForm portal="admin" />
      </div>
      <footer
        data-testid="app-build-version"
        className="border-t border-slate-800 px-4 py-2.5 text-center text-xs tabular-nums text-slate-400"
      >
        {BUILD_LABEL}
      </footer>
    </div>
  );
};
