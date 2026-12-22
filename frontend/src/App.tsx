/**
 * App Component
 * Main application component with routing
 */

import React from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';
import { ErrorBoundary } from './components/common';
import { SitzungNichtGeprueft } from './components/auth';
import { HelpWizardOverlay } from './components/hilfe';
import { LandingPage, NotFoundPage } from './pages';
import { publicRoutes } from './routes/publicRoutes';
import { coreAppRoutes } from './routes/coreAppRoutes';
import { planningAndAdminRoutes } from './routes/planningAndAdminRoutes';
import { ms13Routes } from './routes/ms13Routes';
import { useAuth } from './hooks';
import { I18nProvider } from './i18n';
import { ThemeProvider } from './theme';
import { startrouteFor } from './types';
import { getLoginPath, isAdminPortalHost } from './utils/adminPortal';
import { installGlobalErrorHandlers, recordRouteTransition } from './utils/telemetry';
import { useDemoModeState } from './components/layout/demoUtils';

const TelemetryObserver: React.FC = () => {
  const location = useLocation();

  React.useEffect(() => {
    recordRouteTransition(location.pathname);
  }, [location.pathname]);

  React.useEffect(() => {
    return installGlobalErrorHandlers();
  }, []);

  return null;
};

const I18nBridge: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user } = useAuth();
  return <I18nProvider initialLocale={user?.preferred_locale}>{children}</I18nProvider>;
};

/**
 * "/" rollenbasiert auflösen (v2 MS 1): Backoffice → /cockpit,
 * Stempel-Rollen → /dashboard ("Meine Zeit").
 */
const Warten: React.FC = () => (
  <div className="flex h-screen items-center justify-center">
    <div className="h-12 w-12 animate-spin rounded-full border-4 border-primary-200 border-t-primary-600" />
  </div>
);

const StartrouteRedirect: React.FC = () => {
  const { isAuthenticated, isLoading, checkAuthPending, checkAuthError, user, checkAuth } = useAuth();
  const { demoMode, resolved: demoResolved } = useDemoModeState();

  React.useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  if (isLoading || checkAuthPending) {
    return <Warten />;
  }

  if (checkAuthError) {
    return <SitzungNichtGeprueft meldung={checkAuthError} erneut={checkAuth} />;
  }

  // Ohne Anmeldung entscheidet der Demo-Status zwischen Landingpage und Login.
  if (!isAuthenticated && !demoResolved) {
    return <Warten />;
  }

  if (!isAuthenticated) {
    if (demoMode && !isAdminPortalHost()) {
      return <LandingPage />;
    }
    return <Navigate to={getLoginPath(false)} replace />;
  }

  return <Navigate to={startrouteFor(user)} replace />;
};

function App() {
  return (
    <ErrorBoundary>
      <I18nBridge>
        <ThemeProvider>
          <BrowserRouter>
            <TelemetryObserver />
            <HelpWizardOverlay />
            <Toaster
              position="top-right"
              toastOptions={{
                duration: 4000,
                style: {
                  background: '#363636',
                  color: '#fff',
                },
                success: {
                  duration: 3000,
                  iconTheme: {
                    primary: '#10b981',
                    secondary: '#fff',
                  },
                },
                error: {
                  duration: 4000,
                  iconTheme: {
                    primary: '#ef4444',
                    secondary: '#fff',
                  },
                },
              }}
            />

            <Routes>
              {publicRoutes}
              {coreAppRoutes}
              {planningAndAdminRoutes}
              {ms13Routes}

              {/* Root: rollenbasierte Startroute (Cockpit vs. Meine Zeit) */}
              <Route path="/" element={<StartrouteRedirect />} />

              {/* 404 Not Found */}
              <Route path="*" element={<NotFoundPage />} />
            </Routes>
          </BrowserRouter>
        </ThemeProvider>
      </I18nBridge>
    </ErrorBoundary>
  );
}

export default App;
