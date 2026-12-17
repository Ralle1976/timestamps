import { Container, Cpu, Database, HardHat, Layers, ShieldCheck, Users } from 'lucide-react';
import type { DemoRolle } from '../../services';

export interface DemoRoleCardDef {
  icon: typeof HardHat;
  title: string;
  routeHint: string;
  points: string[];
  actions: ReadonlyArray<{
    testId: string;
    label: string;
    demoRolle: DemoRolle;
    targetRoute: string;
  }>;
}

export const DEMO_ROLE_CARDS: ReadonlyArray<DemoRoleCardDef> = [
  {
    icon: HardHat,
    title: '1. Kommen/Gehen & Auftrag (Einzelrollen)',
    routeHint: 'Mitarbeiter (Zeit) oder Monteur (Auftrag)',
    points: [
      'Mitarbeiter (Kommen/Gehen): Einstempeln, Pause, Dienstgang & Schnellwahl-Stern (★)',
      'Monteur (Auftragsbezogen): Direkt auf Projekte buchen, Vortag & Bautagesbericht erfassen',
      'Jeder Mitarbeiter sieht strikt nur seinen freigeschalteten Erfassungsmodus',
    ],
    actions: [
      {
        testId: 'landing-role-mitarbeiter',
        label: 'Mitarbeiter (Zeit)',
        demoRolle: 'mitarbeiter',
        targetRoute: '/dashboard?modus=kommen_gehen',
      },
      {
        testId: 'landing-role-auftrag',
        label: 'Monteur (Auftrag)',
        demoRolle: 'mitarbeiter_auftrag',
        targetRoute: '/dashboard?modus=auftrag',
      },
    ],
  },
  {
    icon: Users,
    title: '2. Kolonne & Bauleiter (Multikolonne)',
    routeHint: 'Kolonnenführer (Kolonne) oder Bauleiter (Multikolonne)',
    points: [
      'Kolonnenführer: Eigene Kolonne mit allen Mitgliedern geschlossen buchen',
      'Bauleiter: Mehrere Kolonnen parallel steuern & Leistungsnachweise prüfen',
      'Fahrtzeiten, VMA (inkl. BMF-Auslandspauschalen) & Regieberichte unterwegs erfassen',
    ],
    actions: [
      {
        testId: 'landing-role-kolonne',
        label: 'Kolonne (Kolonnenführer)',
        demoRolle: 'kolonnenfuehrer',
        targetRoute: '/teams',
      },
      {
        testId: 'landing-role-bauleiter',
        label: 'Multikolonne (Bauleiter)',
        demoRolle: 'kolonnenfuehrer_multi',
        targetRoute: '/teams',
      },
    ],
  },
  {
    icon: ShieldCheck,
    title: '3. Klick auf „Admin“',
    routeHint: 'Verwaltungs-Cockpit, Auswertungen & GoBD-Audit',
    points: [
      'Links im Menü: Mitarbeiter (/mitarbeiter, Erfassungsmodus), Zeitmodelle & Schichtplan',
      'Auswertungen (/auswertung): Arbeitsnachweis, Auftrags-Leistungsnachweis & Fehlzeiten-Diagramme',
      'Revisionssichere Ereignis-Suche, GoBD Z1/Z2/Z3-ZIP (/audit) & Hilfe (/hilfe)',
    ],
    actions: [
      {
        testId: 'landing-role-admin',
        label: 'Admin-Cockpit',
        demoRolle: 'admin',
        targetRoute: '/cockpit',
      },
      {
        testId: 'landing-role-admin-planer',
        label: 'Planer',
        demoRolle: 'admin',
        targetRoute: '/planer',
      },
      {
        testId: 'landing-role-admin-auswertung',
        label: 'Auswertung',
        demoRolle: 'admin',
        targetRoute: '/auswertung',
      },
    ],
  },
];

export const DEMO_TECH_STACK = [
  {
    name: 'Web-App & Mobilbetrieb',
    detail: 'Läuft auf Smartphone, Tablet und PC — inkl. Offline-Speicher für Baustellen ohne Netz',
    icon: Layers,
  },
  {
    name: 'Server & Geschäftslogik',
    detail: 'Berechnet Arbeitszeiten, Pausen, ArbZG-Grenzen, Zuschläge und BMF-Pauschalen zentral',
    icon: Cpu,
  },
  {
    name: 'Datenbank & Protokoll',
    detail: 'Mandantentrennung, verschlüsselte Passwörter und manipulationssichere GoBD-Historie',
    icon: Database,
  },
  {
    name: 'Betrieb im eigenen Haus',
    detail: 'Startet als geschlossenes Server-Paket (Container) mit eigener Domain und ohne Cloud-Zwang',
    icon: Container,
  },
] as const;
