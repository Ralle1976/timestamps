/**
 * App Component
 * Main application component with routing
 */

import React, { Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';
import { ProtectedRoute } from './components/auth';
import {
  LoginPage,
  LandingPage,
  AdminLoginPage,
  CockpitPage,
  RechtskompassPage,
  InboxPage,
  PasswortForgotPage,
  PasswortResetPage,
  DashboardPage,
  TimeTrackingPage,
  TeamsPage,
  AuftraegePage,
  AntraegePage,
  PasswortPage,
  EinstellungenPage,
  AnalyticsPage,
  SaetzePage,
  HilfePage,
  KalenderPage,
  KorrekturenPage,
  AuditPage,
  IntegrationenPage,
  ZeitmodellePage,
  PlanerPage,
  PrintPage,
  MonitorPage,
  SchichtplanPage,
  PlanungPage,
  RessourcenPage,
  MeineTerminePage,
  AbwesenheitenPage,
  UrlaubskontoPage,
  MonatsabschlussPage,
  ArbeitsunfaellePage,
  AuftragAktePage,
  MitarbeiterPage,
  MerkmalePage,
} from './pages';
import { RegieberichtPage } from './pages/RegieberichtPage';
import { DemoVideosPage } from './pages/DemoVideosPage';

const VrAdminCockpitPage = React.lazy(() =>
  import('./pages/VrAdminCockpitPage').then((m) => ({ default: m.VrAdminCockpitPage }))
);
import { ms13Routes } from './routes/ms13Routes';
import { useAuth } from './hooks';
import { I18nProvider } from './i18n';
import { ThemeProvider } from './theme';
import { startrouteFor } from './types';
import { getLoginPath, isAdminPortalHost } from './utils/adminPortal';
import { useDemoModeState } from './components/layout/demoUtils';

const I18nBridge: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user } = useAuth();
  return <I18nProvider initialLocale={user?.preferred_locale}>{children}</I18nProvider>;
};

/**
 * "/" rollenbasiert auflösen (v2 MS 1): Backoffice → /cockpit,
 * Stempel-Rollen → /dashboard ("Meine Zeit").
 */
const StartrouteRedirect: React.FC = () => {
  const { isAuthenticated, isLoading, user, checkAuth } = useAuth();
  const { demoMode, resolved: demoResolved } = useDemoModeState();

  React.useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  if (isLoading || (!isAuthenticated && !demoResolved)) {
    return (
      <div className="flex h-screen items-center justify-center">
        <div className="h-12 w-12 animate-spin rounded-full border-4 border-primary-200 border-t-primary-600" />
      </div>
    );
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
    <I18nBridge>
      <ThemeProvider>
        <BrowserRouter>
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
        {/* Public Routes */}
        <Route path="/landing" element={<LandingPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/admin/login" element={<AdminLoginPage />} />
        <Route path="/demo-videos" element={<DemoVideosPage />} />
        <Route path="/rechtskompass" element={<RechtskompassPage />} />
        <Route path="/passwort-vergessen" element={<PasswortForgotPage />} />
        <Route path="/passwort-reset" element={<PasswortResetPage />} />

        {/* Protected Routes; moduleFlag = Modul, das das Branchen-Preset abschaltet */}
        <Route
          path="/cockpit"
          element={
            <ProtectedRoute allowedRoles={['admin', 'disponent', 'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly']}>
              <CockpitPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/cockpit/vr"
          element={
            <ProtectedRoute allowedRoles={['admin', 'disponent', 'projektleiter', 'sachbearbeiter_lohn', 'pruefer_readonly']}>
              <Suspense
                fallback={
                  <div className="flex min-h-screen items-center justify-center bg-[#161513] text-sm text-[#ECEBE6]">
                    VR/AR-Schaltzentrale wird geladen…
                  </div>
                }
              >
                <VrAdminCockpitPage />
              </Suspense>
            </ProtectedRoute>
          }
        />
        <Route
          path="/inbox"
          element={
            <ProtectedRoute
              allowedRoles={[
                'admin',
                'disponent',
                'projektleiter',
                'sachbearbeiter_lohn',
                'pruefer_readonly',
              ]}
            >
              <InboxPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/m/stempeln"
          element={
            <ProtectedRoute requiresStamp moduleFlag="stempeluhr" ausweichRoute="/stundenzettel">
              <TimeTrackingPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/m/zeit"
          element={
            <ProtectedRoute requiresStamp moduleFlag="stempeluhr" ausweichRoute="/stundenzettel">
              <DashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/m/antraege"
          element={
            <ProtectedRoute>
              <AntraegePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/m/kolonne"
          element={
            <ProtectedRoute
              allowedRoles={['kolonnenführer', 'disponent', 'projektleiter']}
              moduleFlag="kolonnen"
            >
              <TeamsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/dashboard"
          element={
            <ProtectedRoute requiresStamp moduleFlag="stempeluhr" ausweichRoute="/stundenzettel">
              <DashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/time-tracking"
          element={
            <ProtectedRoute requiresStamp moduleFlag="stempeluhr" ausweichRoute="/stundenzettel">
              <TimeTrackingPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/auswertung"
          element={
            <ProtectedRoute
              allowedRoles={[
                'admin',
                'disponent',
                'projektleiter',
                'sachbearbeiter_lohn',
                'pruefer_readonly',
              ]}
            >
              <AnalyticsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/zeitkarten"
          element={
            <ProtectedRoute>
              <AnalyticsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/zeitkarten/:employeeId/:period?"
          element={
            <ProtectedRoute>
              <AnalyticsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/kalender"
          element={
            <ProtectedRoute>
              <KalenderPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/korrekturen"
          element={
            <ProtectedRoute>
              <KorrekturenPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/audit"
          element={
            <ProtectedRoute
              allowedRoles={['admin', 'sachbearbeiter_lohn', 'pruefer_readonly']}
            >
              <AuditPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/teams"
          element={
            <ProtectedRoute
              allowedRoles={['admin', 'disponent', 'projektleiter', 'kolonnenführer']}
              moduleFlag="kolonnen"
            >
              <TeamsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/auftraege"
          element={
            <ProtectedRoute
              allowedRoles={['admin', 'disponent', 'projektleiter']}
              moduleFlag="auftragsbuchung"
            >
              <AuftraegePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/auftraege/:orderId"
          element={
            <ProtectedRoute
              allowedRoles={['admin', 'disponent', 'projektleiter', 'kolonnenführer', 'mitarbeiter']}
              moduleFlag="auftragsbuchung"
            >
              <AuftragAktePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/antraege"
          element={
            <ProtectedRoute>
              <AntraegePage />
            </ProtectedRoute>
          }
        />
        {/* MS 14: Aussendienst Pro — Regieberichte (Modul-Gating im Flag) */}
        <Route
          path="/regieberichte"
          element={
            <ProtectedRoute
              allowedRoles={[
                'admin',
                'disponent',
                'projektleiter',
                'kolonnenführer',
                'mitarbeiter',
                'sachbearbeiter_lohn',
                'pruefer_readonly',
              ]}
            >
              <RegieberichtPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/schichtplan"
          element={
            <ProtectedRoute moduleFlag="schichtplan">
              <SchichtplanPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/planer"
          element={
            <ProtectedRoute
              allowedRoles={['admin', 'disponent', 'projektleiter', 'kolonnenführer']}
            >
              <PlanerPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/planer/kapazitaet"
          element={
            <ProtectedRoute
              allowedRoles={['admin', 'disponent', 'projektleiter', 'kolonnenführer']}
            >
              <PlanungPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/planer/ressourcen"
          element={
            <ProtectedRoute
              allowedRoles={['admin', 'disponent', 'projektleiter', 'kolonnenführer']}
            >
              <RessourcenPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/planer/druck"
          element={
            <ProtectedRoute
              allowedRoles={[
                'admin',
                'disponent',
                'projektleiter',
                'sachbearbeiter_lohn',
                'pruefer_readonly',
              ]}
            >
              <PrintPage />
            </ProtectedRoute>
          }
        />
        <Route path="/planer/monitor" element={<MonitorPage />} />
        <Route
          path="/passwort"
          element={
            <ProtectedRoute>
              <PasswortPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/meine-termine"
          element={
            <ProtectedRoute>
              <MeineTerminePage />
            </ProtectedRoute>
          }
        />
        {/* alte Pfade bleiben als Redirect erreichbar */}
        <Route path="/planung" element={<Navigate to="/planer/kapazitaet" replace />} />
        <Route path="/planung/ressourcen" element={<Navigate to="/planer/ressourcen" replace />} />
        <Route
          path="/einstellungen"
          element={
            <ProtectedRoute requiredRole="admin">
              <EinstellungenPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/merkmale"
          element={
            <ProtectedRoute allowedRoles={['admin', 'pruefer_readonly']}>
              <MerkmalePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/saetze"
          element={
            <ProtectedRoute allowedRoles={['admin', 'pruefer_readonly']}>
              <SaetzePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/mitarbeiter"
          element={
            <ProtectedRoute allowedRoles={['admin', 'pruefer_readonly']}>
              <MitarbeiterPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/zeitmodelle"
          element={
            <ProtectedRoute allowedRoles={['admin', 'pruefer_readonly']}>
              <ZeitmodellePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/integrationen"
          element={
            <ProtectedRoute requiredRole="admin">
              <IntegrationenPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/abwesenheiten"
          element={
            <ProtectedRoute>
              <AbwesenheitenPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/urlaubskonto"
          element={
            <ProtectedRoute>
              <UrlaubskontoPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/monatsabschluss"
          element={
            <ProtectedRoute
              allowedRoles={['admin', 'sachbearbeiter_lohn', 'pruefer_readonly']}
            >
              <MonatsabschlussPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/arbeitsunfaelle"
          element={
            <ProtectedRoute
              allowedRoles={[
                'admin',
                'disponent',
                'projektleiter',
                'kolonnenführer',
                'sachbearbeiter_lohn',
              ]}
            >
              <ArbeitsunfaellePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/hilfe"
          element={
            <ProtectedRoute>
              <HilfePage />
            </ProtectedRoute>
          }
        />

        {ms13Routes}

        {/* Root: rollenbasierte Startroute (Cockpit vs. Meine Zeit) */}
        <Route path="/" element={<StartrouteRedirect />} />

        {/* 404 Not Found */}
        <Route
          path="*"
          element={
            <div className="flex min-h-screen items-center justify-center">
              <div className="text-center">
                <h1 className="text-4xl font-bold text-ink">404</h1>
                <p className="mt-2 text-ink-muted">Seite nicht gefunden</p>
              </div>
            </div>
          }
        />
      </Routes>
      </BrowserRouter>
      </ThemeProvider>
    </I18nBridge>
  );
}

export default App;
