/**
 * ProtectedRoute Component
 * Route wrapper that requires authentication
 */

import React, { useEffect } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth, useModuleFlags } from '../../hooks';
import { ModuleFlag, UserRole } from '../../types';
import { getLoginPath } from '../../utils/adminPortal';
import { Spinner } from '../common';

interface ProtectedRouteProps {
  children: React.ReactNode;
  requiredRole?: UserRole;
  /** Explizite Rollen-Whitelist (z.B. Backoffice ohne Feldrollen). */
  allowedRoles?: UserRole[];
  /** Route des eigenen Stempelbereichs — nur mit Stempel-Berechtigung. */
  requiresStamp?: boolean;
  /** Route eines Moduls, das das Branchen-Preset des Mandanten abschalten kann (MS 13). */
  moduleFlag?: ModuleFlag;
  /** Ziel statt "Zugriff verweigert", wenn das Modul abgeschaltet ist. */
  ausweichRoute?: string;
}

/** Zugriff verweigert — gemeinsame visuelle Sprache aller gesperrten Routen. */
const ZugriffVerweigert: React.FC<{ hinweis: string }> = ({ hinweis }) => (
  <div className="flex h-screen items-center justify-center">
    <div className="text-center">
      <h1 className="text-2xl font-bold text-gray-900">Zugriff verweigert</h1>
      <p className="mt-2 text-gray-600">{hinweis}</p>
    </div>
  </div>
);

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({
  children,
  requiredRole,
  allowedRoles,
  requiresStamp = false,
  moduleFlag,
  ausweichRoute = '/antraege',
}) => {
  const { isAuthenticated, isLoading, user, checkAuth, canStampTime } = useAuth();
  const { geladen, istAktiv } = useModuleFlags();
  const location = useLocation();

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  if (isLoading) {
    return (
      <div className="flex h-screen items-center justify-center">
        <Spinner size="xl" />
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <Navigate
        to={getLoginPath(requiredRole === 'admin')}
        state={{ from: location }}
        replace
      />
    );
  }

  // Check role if required
  if (requiredRole && user?.rolle !== requiredRole && user?.rolle !== 'admin') {
    return <ZugriffVerweigert hinweis="Sie haben keine Berechtigung für diese Seite." />;
  }
  if (allowedRoles && (!user?.rolle || !allowedRoles.includes(user.rolle))) {
    return <ZugriffVerweigert hinweis="Sie haben keine Berechtigung für diese Seite." />;
  }

  // Der Stempelbereich ist exklusiv für Stempel-Konten: Verwaltungsrollen
  // und Konten ohne Flag bekommen die Seite auch per Direkt-URL nicht.
  if (requiresStamp && !canStampTime) {
    return (
      <ZugriffVerweigert hinweis="Diese Seite benötigt den Stempel-Zugang (Meine Zeit)." />
    );
  }

  // Presets steuern nur die sichtbare Komplexitaet. Bis der Mandantenstand
  // geladen ist bleibt die Route offen (fail-open wie in der Navigation).
  if (moduleFlag && geladen && !istAktiv(moduleFlag)) {
    return <Navigate to={ausweichRoute} replace />;
  }

  return <>{children}</>;
};
