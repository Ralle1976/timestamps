import React, { Suspense } from 'react';
import { Route } from 'react-router-dom';
import { ProtectedRoute } from '../components/auth';
import {
  AbwesenheitenPage,
  AnalyticsPage,
  AntraegePage,
  ArbeitsunfaellePage,
  AuftragAktePage,
  AuftraegePage,
  AuditPage,
  CockpitPage,
  DashboardPage,
  HilfePage,
  InboxPage,
  KalenderPage,
  KorrekturenPage,
  MeineTerminePage,
  MonatsabschlussPage,
  PasswortPage,
  TeamsPage,
  TimeTrackingPage,
  UrlaubskontoPage,
} from '../pages';
import { RegieberichtPage } from '../pages/RegieberichtPage';

const VrAdminCockpitPage = React.lazy(() =>
  import('../pages/VrAdminCockpitPage').then((m) => ({ default: m.VrAdminCockpitPage }))
);

const BACKOFFICE_ROLES = [
  'admin',
  'disponent',
  'projektleiter',
  'sachbearbeiter_lohn',
  'pruefer_readonly',
] as const;

export const coreAppRoutes = (
  <>
    <Route
      path="/cockpit"
      element={
        <ProtectedRoute allowedRoles={[...BACKOFFICE_ROLES]}>
          <CockpitPage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/cockpit/vr"
      element={
        <ProtectedRoute allowedRoles={[...BACKOFFICE_ROLES]}>
          <Suspense
            fallback={
              <div className="flex min-h-screen items-center justify-center bg-surface-canvas text-sm text-ink-muted">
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
        <ProtectedRoute allowedRoles={[...BACKOFFICE_ROLES]}>
          <InboxPage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/m/stempeln"
      element={
        <ProtectedRoute requiresStamp moduleFlag="stempeluhr" ausweichRoute="/zeitkarten">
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
        <ProtectedRoute requiresStamp moduleFlag="stempeluhr" ausweichRoute="/zeitkarten">
          <TimeTrackingPage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/auswertung"
      element={
        <ProtectedRoute allowedRoles={[...BACKOFFICE_ROLES]}>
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
        <ProtectedRoute allowedRoles={['admin', 'sachbearbeiter_lohn', 'pruefer_readonly']}>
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
        <ProtectedRoute allowedRoles={['admin', 'sachbearbeiter_lohn', 'pruefer_readonly']}>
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
  </>
);
