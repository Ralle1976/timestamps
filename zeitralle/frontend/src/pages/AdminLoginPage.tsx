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
    <div className="flex min-h-screen flex-col bg-[#161513] text-[#ECEBE6]">
      <DemoBanner />
      <div className="flex flex-1 items-center justify-center px-4 py-8">
        <LoginForm portal="admin" />
      </div>
      <footer
        data-testid="app-build-version"
        className="border-t border-[#332E27] px-4 py-2.5 text-center text-xs tabular-nums text-[#A8A69E]"
      >
        {BUILD_LABEL}
      </footer>
    </div>
  );
};
