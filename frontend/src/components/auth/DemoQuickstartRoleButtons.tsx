import React from 'react';
import { Link } from 'react-router-dom';
import { ChevronDown, HardHat, Shield, Users } from 'lucide-react';
import type { DemoRolle } from '../../services/authService';
import { getEmployeePortalHref } from '../../utils/adminPortal';

interface DemoQuickstartRoleButtonsProps {
  isAdminPortal: boolean;
  isLoading: boolean;
  onDemoLogin: (rolle: DemoRolle) => void;
}

export const DemoQuickstartRoleButtons: React.FC<DemoQuickstartRoleButtonsProps> = ({
  isAdminPortal,
  isLoading,
  onDemoLogin,
}) => {
  if (isAdminPortal) {
    const employeePortalHref = getEmployeePortalHref();
    return (
      <div className="space-y-3" data-tour="demo-roles">
        <button
          type="button"
          disabled={isLoading}
          data-testid="demo-login-admin"
          onClick={() => onDemoLogin('admin')}
          className="flex min-h-[44px] w-full items-center justify-center gap-2 rounded-md border border-primary-500/60 bg-primary-600 px-3 py-2 text-xs font-semibold text-primary-contrast transition-colors hover:bg-primary-700 disabled:opacity-50"
        >
          <Shield className="h-4 w-4" aria-hidden="true" />
          <span>Als Demo-Admin anmelden</span>
        </button>
        {employeePortalHref && (
          <div className="text-center">
            {employeePortalHref.startsWith('/') ? (
              <Link
                to={employeePortalHref}
                data-testid="demo-back-employee-portal"
                className="text-xs font-medium text-primary-ink hover:underline"
              >
                ← Zurück zum Mitarbeiter- &amp; Bauleiter-Portal
              </Link>
            ) : (
              <a
                href={employeePortalHref}
                data-testid="demo-back-employee-portal"
                className="text-xs font-medium text-primary-ink hover:underline"
              >
                ← Zurück zum Mitarbeiter- &amp; Bauleiter-Portal
              </a>
            )}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2" data-tour="demo-roles">
        <button
          type="button"
          disabled={isLoading}
          onClick={() => onDemoLogin('mitarbeiter')}
          data-testid="demo-login-mitarbeiter"
          className="flex min-h-[48px] flex-col items-center justify-center rounded-md border border-ink-border bg-surface-canvas px-3 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:border-primary-600 hover:bg-primary-50 hover:text-primary-ink disabled:opacity-50"
        >
          <HardHat className="mb-1 h-4 w-4 text-primary-ink" aria-hidden="true" />
          <span className="font-semibold">Mitarbeiter</span>
          <span className="text-[10px] text-ink-muted">Kommen / Gehen</span>
        </button>
        <button
          type="button"
          disabled={isLoading}
          onClick={() => onDemoLogin('mitarbeiter_auftrag')}
          data-testid="demo-login-auftrag"
          className="flex min-h-[48px] flex-col items-center justify-center rounded-md border border-ink-border bg-surface-canvas px-3 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:border-primary-600 hover:bg-primary-50 hover:text-primary-ink disabled:opacity-50"
        >
          <HardHat className="mb-1 h-4 w-4 text-sky-600" aria-hidden="true" />
          <span className="font-semibold">Monteur</span>
          <span className="text-[10px] text-ink-muted">Auftragsbezogen</span>
        </button>
        <button
          type="button"
          disabled={isLoading}
          onClick={() => onDemoLogin('kolonnenfuehrer')}
          data-testid="demo-login-kolonne"
          className="flex min-h-[48px] flex-col items-center justify-center rounded-md border border-ink-border bg-surface-canvas px-3 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:border-primary-600 hover:bg-primary-50 hover:text-primary-ink disabled:opacity-50"
        >
          <Users className="mb-1 h-4 w-4 text-primary-ink" aria-hidden="true" />
          <span className="font-semibold">Kolonnenführer</span>
          <span className="text-[10px] text-ink-muted">Kolonne (Einzelwahl)</span>
        </button>
        <button
          type="button"
          disabled={isLoading}
          onClick={() => onDemoLogin('kolonnenfuehrer_multi')}
          data-testid="demo-login-multikolonne"
          className="flex min-h-[48px] flex-col items-center justify-center rounded-md border border-ink-border bg-surface-canvas px-3 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:border-primary-600 hover:bg-primary-50 hover:text-primary-ink disabled:opacity-50"
        >
          <Users className="mb-1 h-4 w-4 text-emerald-600" aria-hidden="true" />
          <span className="font-semibold">Bauleiter</span>
          <span className="text-[10px] text-ink-muted">Multikolonne</span>
        </button>
      </div>

      {/* Kaschierte/eingeklappte Admin-Vorschau */}
      <details
        data-testid="demo-admin-drawer"
        className="group rounded-md border border-ink-border bg-surface-canvas/70 px-3 py-2 text-xs"
      >
        <summary className="flex cursor-pointer list-none items-center justify-between font-medium text-ink-muted hover:text-ink">
          <span className="inline-flex items-center gap-1.5">
            <Shield className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
            <span>Backoffice &amp; Admin-Vorschau (separates Portal)</span>
          </span>
          <ChevronDown
            className="h-3.5 w-3.5 transition-transform group-open:rotate-180"
            aria-hidden="true"
          />
        </summary>
        <div className="mt-2.5 space-y-2 border-t border-ink-border pt-2.5 text-[11px] text-ink-muted">
          <p>
            Im Echtbetrieb ist der Verwaltungszugang strikt vom Mitarbeiter-Login unter{' '}
            <code>/admin/login</code> getrennt. Für Gutachter gibt es das separate Admin-Demo-Portal:
          </p>
          <div className="flex flex-wrap gap-2">
            <Link
              to="/admin/login"
              data-testid="demo-admin-portal-link"
              className="inline-flex min-h-[36px] items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surface-sunken"
            >
              <Shield className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
              <span>Zum Admin-Portal →</span>
            </Link>
          </div>
        </div>
      </details>
    </div>
  );
};
