/**
 * Scenario tabs of the landing page: what each branch demo opens and with which role.
 */

import type { DemoRolle } from '../../services';

export type ScenarioKey = 'handwerk' | 'buero' | 'vr_admin' | 'api';

export const SCENARIO_TABS: ReadonlyArray<{
  key: ScenarioKey;
  label: string;
  headline: string;
  summary: string;
  bullets: string[];
  ctaLabel: string;
  ctaTo: string;
  demoRolle?: DemoRolle;
  secondaryLoginTo?: string;
  secondaryLoginLabel?: string;
  isExternalPath?: boolean;
}> = [
  {
    key: 'handwerk',
    label: 'Bau & Kolonnen',
    headline: 'Schnelle Baustellen- & Kolonnen-Erfassung auch im Funkloch',
    summary:
      'Mitarbeiter, Monteure und Kolonnenführer stempeln Arbeitszeit, Pause, Fahrtzeit und Aufträge in Sekunden — inkl. automatischem Offline-Abgleich und Bautagesbericht.',
    bullets: [
      'Eigene 60-Min.-Testumgebung direkt im Login wählbar',
      'Automatische Jugendschutz- (JArbSchG) & Feiertagsprüfung',
      'Kolonnen- & Multikolonnen-Erfassung mit Kiosk-PIN',
    ],
    ctaLabel: 'Kolonnen-Demo direkt öffnen',
    ctaTo: '/teams',
    demoRolle: 'kolonnenfuehrer',
    secondaryLoginTo: '/login',
    secondaryLoginLabel: 'Testumgebung & manuelles Login',
  },
  {
    key: 'buero',
    label: 'Einsatzplaner',
    headline: 'Aufträge, Fahrzeuge, Maschinen & Wochen-/Quartalslast auf einen Blick',
    summary:
      'Übersichtliche Plantafel mit Auslastungsmonitor, Auftragsplaner, Quartals-Vorschau und automatischer Konflikterkennung.',
    bullets: [
      '4 Ansichten: Plantafel, Auftragsplaner, Auslastungsmonitor, Arbeitspläne',
      'Interaktiver Schwellenregler für Engpass-Früherkennung',
      'Transparente Pausenautomatik mit lückenloser Protokollierung',
    ],
    ctaLabel: 'Einsatzplaner direkt öffnen',
    ctaTo: '/planer',
    demoRolle: 'admin',
  },
  {
    key: 'vr_admin',
    label: '3D-Leitstand',
    headline: 'Räumliche Chef-Übersicht direkt im Browser oder per VR-Brille',
    summary:
      'Unter /cockpit/vr stehen Live-Kennzahlen, Auslastung und offene Hinweise als übersichtliche 3D-Schaltzentrale für Büro-Bildschirme sowie optional für VR-/AR-Brillen bereit.',
    bullets: [
      'Übersichtliche 3D-Darstellung ohne Zusatzsoftware im Browser',
      'Umschaltbar zwischen Desktop-Ansicht und optionalem VR-/AR-Modus',
      'Getrennt im geschützten Verwaltungs-Portal abgesichert',
    ],
    ctaLabel: '3D-Leitstand direkt öffnen',
    ctaTo: '/cockpit/vr',
    demoRolle: 'admin',
    secondaryLoginTo: '/admin/login',
    secondaryLoginLabel: 'Zum Verwaltungs-Login',
  },
  {
    key: 'api',
    label: 'ERP- & Lohn-Schnittstelle',
    headline: 'Getrennte Testumgebung für Ihre Buchhaltungs- & Auftragsanbindung',
    summary:
      'Isolierter Testzugang für externe Lohn-, Buchhaltungs- und Handwerker-Software: Testschlüssel erzeugen, Aufträge einspielen, Zeiten auslesen und per 1-Klick wieder löschen.',
    bullets: [
      'Klare, dokumentierte Schnittstellen für Aufträge & Stundendaten',
      'Integrierter Datenschutz-Schutz gegen versehentliche Echtdaten',
      'Direkter Verbindungs- und Ergebnis-Test direkt im Browser',
    ],
    ctaLabel: 'Schnittstellen-Test öffnen',
    ctaTo: '/api-sandbox/',
    isExternalPath: true,
  },
];
