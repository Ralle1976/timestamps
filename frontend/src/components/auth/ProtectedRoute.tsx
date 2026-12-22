/**
 * ProtectedRoute Component
 * Route wrapper that requires authentication
 */

import React, { useEffect } from 'react';
import { Link, Navigate, useLocation } from 'react-router-dom';
import { ArrowLeft, Compass, ShieldAlert } from 'lucide-react';
import { useAuth, useModuleFlags } from '../../hooks';
import { ModuleFlag, startrouteFor, UserRole } from '../../types';
import { getLoginPathForRoute } from '../../utils/adminPortal';
import { Spinner } from '../common';
import { MainLayout } from '../../layouts/MainLayout';
import { SitzungNichtGeprueft } from './SitzungNichtGeprueft';

interface ProtectedRouteProps {
  children: React.ReactNode;
  requiredRole?: UserRole;
  /** Explizite Rollen-Whitelist (z.B. Backoffice ohne Feldrollen). */
  allowedRoles?: UserRole[];
  /** Route des eigenen Stempelbereichs — nur mit Stempel-Berechtigung. */
  requiresStamp?: boolean;
  /** Route des Stempelbereichs ODER der Admin-Verwaltung (z. B. /stundenzettel). */
  requiresStampOrAdmin?: boolean;
  /** Route eines Moduls, das das Branchen-Preset des Mandanten abschalten kann (MS 13). */
  moduleFlag?: ModuleFlag;
  /** Ziel statt "Zugriff verweigert", wenn das Modul abgeschaltet ist. */
  ausweichRoute?: string;
}

const PLANNER_ROLES: readonly UserRole[] = ['admin', 'disponent', 'projektleiter', 'kolonnenführer'];

/** Zugriff verweigert — gemeinsame visuelle Sprache aller gesperrten Routen mit Rückweg. */
const ZugriffVerweigert: React.FC<{
  hinweis: string;
  hauptZiel: string;
  istBackoffice: boolean;
  hatPlanerRecht: boolean;
}> = ({
  hinweis,
  hauptZiel,
  istBackoffice,
  hatPlanerRecht,
}) => (
  <MainLayout>
    <div className="flex min-h-[60vh] items-center justify-center py-4 sm:py-8">
      <div className="w-full max-w-md rounded-xl border border-ink-border bg-surface p-6 text-center shadow-sm">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200">
          <ShieldAlert className="h-6 w-6" aria-hidden="true" />
        </div>
        <h1 className="text-2xl font-bold text-ink">Zugriff verweigert</h1>
        <p className="mt-2 text-sm text-ink-muted">{hinweis}</p>
        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          <Link
            to={hauptZiel}
            className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-lg bg-primary-600 px-4 py-2 text-sm font-semibold text-primary-contrast transition hover:bg-primary-700"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>{istBackoffice ? 'Zur Leitstelle' : 'Zurück zu meinem Bereich'}</span>
          </Link>
          {istBackoffice && hatPlanerRecht && (
            <Link
              to="/planer"
              className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-lg border border-ink-border bg-canvas px-4 py-2 text-sm font-medium text-ink transition hover:bg-surface-sunken"
            >
              <Compass className="h-4 w-4" aria-hidden="true" />
              <span>Planer öffnen</span>
            </Link>
          )}
          {istBackoffice && !hatPlanerRecht && (
            <Link
              to="/auswertung"
              className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-lg border border-ink-border bg-canvas px-4 py-2 text-sm font-medium text-ink transition hover:bg-surface-sunken"
            >
              <Compass className="h-4 w-4" aria-hidden="true" />
              <span>Auswertung öffnen</span>
            </Link>
          )}
        </div>
      </div>
    </div>
  </MainLayout>
);

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({
  children,
  requiredRole,
  allowedRoles,
  requiresStamp = false,
  requiresStampOrAdmin = false,
  moduleFlag,
  ausweichRoute = '/antraege',
}) => {
  const {
    isAuthenticated,
    isLoading,
    checkAuthPending,
    checkAuthError,
    user,
    checkAuth,
    canStampTime,
  } = useAuth();
  const { geladen, istAktiv } = useModuleFlags();
  const location = useLocation();

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  if (isLoading || checkAuthPending) {
    return (
      <div className="flex h-screen items-center justify-center">
        <Spinner size="xl" />
      </div>
    );
  }

  if (checkAuthError) {
    return <SitzungNichtGeprueft meldung={checkAuthError} erneut={checkAuth} />;
  }

  if (!isAuthenticated) {
    return (
      <Navigate
        to={getLoginPathForRoute(requiredRole, allowedRoles)}
        state={{ from: location }}
        replace
      />
    );
  }

  const hauptZiel = startrouteFor(user);
  const istBackoffice = hauptZiel === '/cockpit';
  const hatPlanerRecht = Boolean(user?.rolle && PLANNER_ROLES.includes(user.rolle));

  // Check role if required
  if (requiredRole && user?.rolle !== requiredRole && user?.rolle !== 'admin') {
    return (
      <ZugriffVerweigert
        hinweis="Sie haben keine Berechtigung für diese Seite."
        hauptZiel={hauptZiel}
        istBackoffice={istBackoffice}
        hatPlanerRecht={hatPlanerRecht}
      />
    );
  }
  if (allowedRoles && (!user?.rolle || !allowedRoles.includes(user.rolle))) {
    return (
      <ZugriffVerweigert
        hinweis="Sie haben keine Berechtigung für diese Seite."
        hauptZiel={hauptZiel}
        istBackoffice={istBackoffice}
        hatPlanerRecht={hatPlanerRecht}
      />
    );
  }

  // Der Stempelbereich ist exklusiv für Stempel-Konten: Verwaltungsrollen
  // und Konten ohne Flag bekommen die Seite auch per Direkt-URL nicht.
  // Bei requiresStampOrAdmin darf der Admin zusätzlich seine Verwaltung (Inbox/Nachweis) öffnen.
  if (
    (requiresStamp || requiresStampOrAdmin) &&
    !canStampTime &&
    !(requiresStampOrAdmin && user?.rolle === 'admin')
  ) {
    return (
      <ZugriffVerweigert
        hinweis="Diese Seite benötigt den Stempel-Zugang (Meine Zeit). Verwaltungs- und Dispositionskonten arbeiten über Leitstelle und Planer."
        hauptZiel={hauptZiel}
        istBackoffice={istBackoffice}
        hatPlanerRecht={hatPlanerRecht}
      />
    );
  }

  // Presets steuern nur die sichtbare Komplexitaet. Bis der Mandantenstand
  // geladen ist bleibt die Route offen (fail-open wie in der Navigation).
  if (moduleFlag && geladen && !istAktiv(moduleFlag)) {
    return <Navigate to={ausweichRoute} replace />;
  }

  return <>{children}</>;
};
