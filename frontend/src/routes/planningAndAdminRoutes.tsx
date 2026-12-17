import React from 'react';
import { Navigate, Route } from 'react-router-dom';
import { ProtectedRoute } from '../components/auth';
import {
  EinstellungenPage,
  IntegrationenPage,
  MerkmalePage,
  MitarbeiterPage,
  MonitorPage,
  PlanerPage,
  PlanungPage,
  PrintPage,
  RessourcenPage,
  SaetzePage,
  SchichtplanPage,
  ZeitmodellePage,
} from '../pages';

const PLANNER_ROLES = ['admin', 'disponent', 'projektleiter', 'kolonnenführer'] as const;
const ADMIN_READ_ROLES = ['admin', 'pruefer_readonly'] as const;

export const planningAndAdminRoutes = (
  <>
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
        <ProtectedRoute allowedRoles={[...PLANNER_ROLES]}>
          <PlanerPage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/planer/kapazitaet"
      element={
        <ProtectedRoute allowedRoles={[...PLANNER_ROLES]}>
          <PlanungPage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/planer/ressourcen"
      element={
        <ProtectedRoute allowedRoles={[...PLANNER_ROLES]}>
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
        <ProtectedRoute allowedRoles={[...ADMIN_READ_ROLES]}>
          <MerkmalePage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/saetze"
      element={
        <ProtectedRoute allowedRoles={[...ADMIN_READ_ROLES]}>
          <SaetzePage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/mitarbeiter"
      element={
        <ProtectedRoute allowedRoles={[...ADMIN_READ_ROLES]}>
          <MitarbeiterPage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/zeitmodelle"
      element={
        <ProtectedRoute allowedRoles={[...ADMIN_READ_ROLES]}>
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
  </>
);
