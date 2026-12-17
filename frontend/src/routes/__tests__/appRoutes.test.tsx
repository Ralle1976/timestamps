import { describe, expect, it } from 'vitest';
import { createRoutesFromElements } from 'react-router-dom';
import { publicRoutes } from '../publicRoutes';
import { coreAppRoutes } from '../coreAppRoutes';
import { planningAndAdminRoutes } from '../planningAndAdminRoutes';
import { ms13Routes } from '../ms13Routes';

const EXPECTED_PATHS = [
  // Public
  '/landing',
  '/login',
  '/admin/login',
  '/demo-videos',
  '/rechtskompass',
  '/passwort-vergessen',
  '/passwort-reset',
  // Core
  '/cockpit',
  '/cockpit/vr',
  '/inbox',
  '/m/stempeln',
  '/m/zeit',
  '/m/antraege',
  '/m/kolonne',
  '/dashboard',
  '/time-tracking',
  '/auswertung',
  '/zeitkarten',
  '/zeitkarten/:employeeId/:period?',
  '/kalender',
  '/korrekturen',
  '/audit',
  '/teams',
  '/auftraege',
  '/auftraege/:orderId',
  '/antraege',
  '/regieberichte',
  '/passwort',
  '/meine-termine',
  '/abwesenheiten',
  '/urlaubskonto',
  '/monatsabschluss',
  '/arbeitsunfaelle',
  '/hilfe',
  // Planning & Admin
  '/schichtplan',
  '/planer',
  '/planer/kapazitaet',
  '/planer/ressourcen',
  '/planer/druck',
  '/planer/monitor',
  '/planung',
  '/planung/ressourcen',
  '/einstellungen',
  '/merkmale',
  '/saetze',
  '/mitarbeiter',
  '/zeitmodelle',
  '/integrationen',
  // MS13
  '/stundenzettel',
  '/kiosk',
  '/kiosk/verwaltung',
  '/pausen-automatik',
  '/einstellungen/branchen',
  '/hinweise',
  '/zertifikate',
];

describe('App Route Groups', () => {
  it('erhaelt 100 % aller erwarteten Routen ohne Duplikate oder Verluste', () => {
    const routes = [
      ...createRoutesFromElements(publicRoutes),
      ...createRoutesFromElements(coreAppRoutes),
      ...createRoutesFromElements(planningAndAdminRoutes),
      ...createRoutesFromElements(ms13Routes),
    ];

    const paths = routes.map((r) => r.path).filter((p): p is string => Boolean(p));
    expect(new Set(paths).size).toBe(paths.length);
    for (const expected of EXPECTED_PATHS) {
      expect(paths).toContain(expected);
    }
    expect(paths).toHaveLength(EXPECTED_PATHS.length);
  });
});
