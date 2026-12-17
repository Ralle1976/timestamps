/**
 * MS-13-Routen: Stundenzettel, Kiosk, Pausenautomatik, Branche, Hinweise und
 * Zertifikate. App.tsx setzt sie innerhalb von <Routes> als {ms13Routes} ein;
 * React Router legt Fragmente flach in die Routenliste.
 *
 * moduleFlag: Ist das Modul fuer den Mandanten abgeschaltet, leitet
 * ProtectedRoute auf die Ausweichroute um. /kiosk hat weder Schutz noch Layout:
 * Das Terminal arbeitet ohne angemeldeten Nutzer ueber die Kiosk-Session.
 */
import React from 'react';
import { Route } from 'react-router-dom';
import { ProtectedRoute } from '../components/auth';
import {
  BranchenPage,
  HinweisePage,
  KioskPage,
  KioskVerwaltungPage,
  PausenAutomatikPage,
  StundenzettelPage,
  ZertifikatePage,
} from '../pages';

export const ms13Routes = (
  <>
    <Route
      path="/stundenzettel"
      element={
        <ProtectedRoute requiresStampOrAdmin moduleFlag="stundenzettel">
          <StundenzettelPage />
        </ProtectedRoute>
      }
    />
    <Route path="/kiosk" element={<KioskPage />} />
    <Route
      path="/kiosk/verwaltung"
      element={
        <ProtectedRoute requiredRole="admin" moduleFlag="kiosk">
          <KioskVerwaltungPage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/pausen-automatik"
      element={
        <ProtectedRoute requiredRole="admin">
          <PausenAutomatikPage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/einstellungen/branchen"
      element={
        <ProtectedRoute requiredRole="admin">
          <BranchenPage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/hinweise"
      element={
        <ProtectedRoute>
          <HinweisePage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/zertifikate"
      element={
        <ProtectedRoute requiredRole="kolonnenführer" moduleFlag="zertifikate">
          <ZertifikatePage />
        </ProtectedRoute>
      }
    />
  </>
);
