import { type DemoRolle } from '../../services';

interface ScenarioStep {
  title: string;
  detail: string;
  route?: string;
  actionLabel?: string;
  targetSelector?: string;
}

interface ScenarioDef {
  id: string;
  title: string;
  roleHint: string;
  demoRolle: DemoRolle;
  summary: string;
  steps: ScenarioStep[];
}

export const SCENARIOS: ScenarioDef[] = [
  {
    id: 'mitarbeiter',
    title: '1. Mitarbeiter-Tag (Kommen → Pause → Dienstgang → Feierabend)',
    roleHint: 'Empfohlen: Mitarbeiter',
    demoRolle: 'mitarbeiter',
    summary: 'Der klassische Arbeitstag am Smartphone oder Desktop inklusive Schnellwahl-Sternchen (★).',
    steps: [
      {
        title: 'Arbeit starten (Kommen)',
        detail: 'Tippen Sie auf „Arbeit starten (Kommen)“ oder unten rechts auf das ★-Sternchen.',
        route: '/dashboard?modus=zeit',
        actionLabel: 'Zur Stempeluhr',
        targetSelector: '[data-tour="stamp-panel"]',
      },
      {
        title: 'Pause & Dienstgang testen',
        detail: 'Buchen Sie „Pause starten“ / „Pause beenden“ oder nutzen Sie „Dienstgang“ für Behörden-/Materialfahrt.',
        route: '/dashboard?modus=zeit',
        actionLabel: 'Stempeluhr fokussieren',
        targetSelector: '[data-tour="stamp-panel"]',
      },
      {
        title: 'Feierabend (Gehen) & Tagesnachweis prüfen',
        detail: 'Mit „Feierabend (Gehen)“ schließen Sie die Schicht ab (aktive Auftragsbuchungen enden gleich mit).',
        route: '/time-tracking',
        actionLabel: 'Zur Stempelhistorie',
      },
    ],
  },
  {
    id: 'auftrag',
    title: '2. Auftragsbezogen arbeiten & 1-Klick-Umstempeln',
    roleHint: 'Empfohlen: Mitarbeiter oder Kolonnenführer',
    demoRolle: 'mitarbeiter_auftrag',
    summary: 'Direkt auf eine Baustelle stempeln, nahtlos zwischen Aufträgen wechseln und Fahrtkosten/VMA erfassen.',
    steps: [
      {
        title: 'Zum Reiter „Auftragsbezogen“ wechseln',
        detail: 'Schalten Sie auf „Auftragsbezogen (Auftrag starten)“ um und wählen Sie „Neubau Kita Sonnenblume“.',
        route: '/dashboard?modus=auftrag',
        actionLabel: 'Auftrags-Stempeluhr öffnen',
      },
      {
        title: '1-Klick-Umstempeln ausprobieren',
        detail: 'Tippen Sie im laufenden Einsatz auf einen zweiten Auftrag („Sanierung Hauptstraße 12“) — der alte endet exakt nahtlos.',
      },
      {
        title: 'Außendienst (Fahrt, Kilometer & VMA) + Bauakte ansehen',
        detail: 'Tragen Sie Fahrzeit/Kilometer direkt unter der laufenden Buchung ein oder öffnen Sie die Auftrags-Bauakte.',
        route: '/auftraege',
        actionLabel: 'Bauakte & Aufträge',
      },
    ],
  },
  {
    id: 'kolonne',
    title: '3. Kolonne führen (Team einstempeln, umbuchen, Feierabend)',
    roleHint: 'Rolle: Kolonnenführer',
    demoRolle: 'kolonnenfuehrer',
    summary: 'Als Kolonnenführer die Mannschaft gemeinsam einstempeln, auf einen Auftrag buchen und gezielt einzeln oder komplett in Feierabend schicken.',
    steps: [
      {
        title: 'Als Kolonnenführer anmelden',
        detail: 'Nutzen Sie oben im Banner den 1-Klick-Wechsel auf „Kolonnenführer“.',
      },
      {
        title: 'Mannschaft geschlossen einstempeln',
        detail: 'Im Bereich „Kolonne geschlossen stempeln“ unter /teams (oder Dashboard) Mitglieder anhaken → „Auswahl einstempeln“.',
        route: '/teams',
        actionLabel: 'Zur Kolonnen-Steuerung',
      },
      {
        title: 'Kolonne auf Auftrag umbuchen (Kolonne / Multikolonne)',
        detail: 'Unter Auftragsbuchung „Kolonne“ oder „Multikolonne“ wählen und Auftrag anklicken.',
        route: '/dashboard?modus=auftrag',
        actionLabel: 'Auftrags-Stempeluhr öffnen',
      },
      {
        title: 'Einzelnen Mitarbeiter, ganze Kolonne & sich selbst abmelden',
        detail: 'Pro Zeile „Einzeln Feierabend“ testen, danach „Ganze Kolonne Feierabend“ und zuletzt im Header für sich selbst „Feierabend“ klicken.',
        route: '/teams',
        actionLabel: 'Zu den Kolonnen',
      },
    ],
  },
  {
    id: 'vortag',
    title: '4. Vergessenes Ausstempeln vom Vortag nachholen',
    roleHint: 'Rolle: Mitarbeiter oder Kolonnenführer',
    demoRolle: 'mitarbeiter',
    summary: 'Simuliert ein offenes „Kommen“ von gestern ohne „Gehen“ — die App erkennt es automatisch und führt Sie zum Nachholen.',
    steps: [
      {
        title: 'Vortag-Vergessen simulieren & Warnbanner sehen',
        detail: 'Klicken Sie unten auf „Vortag simulieren“ — auf der Stempel-Seite erscheint sofort das Nachhol-Banner.',
        route: '/dashboard?modus=zeit',
        actionLabel: 'Zur Stempeluhr',
        targetSelector: '[data-tour="stamp-panel"]',
      },
      {
        title: 'Nachbearbeitung / Feierabend nachtragen',
        detail: 'Über den Button im Warnbanner gelangen Sie direkt in „Anträge → Zeit / Pause nachbearbeiten“, reichen den fehlenden Feierabend ein und prüfen ihn als Admin in der Inbox.',
        route: '/antraege?tab=zeit',
        actionLabel: 'Zur Nachbearbeitung',
      },
    ],
  },
  {
    id: 'admin',
    title: '5. Admin von A–Z (Zeitmodell → Schichtplan → Mitarbeiter → Kolonne)',
    roleHint: 'Rolle: Admin',
    demoRolle: 'admin',
    summary: 'Das komplette Backoffice-Setup ohne versteckte IDs oder Datenbankeingriffe.',
    steps: [
      {
        title: 'Zeitmodell anlegen & Mitarbeiter zuweisen',
        detail: 'Unter „Zeitmodelle & Regeln“ Wochen-/Gleitzeit-Regeln anlegen und per Namensliste zuweisen.',
        route: '/zeitmodelle',
        actionLabel: 'Zeitmodelle öffnen',
      },
      {
        title: 'Mitarbeiter & Rollen (Kolonnenführer definieren)',
        detail: 'Unter „Mitarbeiter & Rollen“ neue Personen anlegen, die Rolle „Kolonnenführer“ setzen und die Haupt-Kolonne wählen.',
        route: '/mitarbeiter',
        actionLabel: 'Mitarbeiter & Rollen',
      },
      {
        title: 'Kolonnen-Mitglieder verwalten & Schichtplan prüfen',
        detail: 'Unter „Kolonnen“ weitere Mitglieder per Dropdown hinzufügen und anschließend im „Schichtplan“ verplanen.',
        route: '/schichtplan',
        actionLabel: 'Schichtplan öffnen',
      },
    ],
  },
];
