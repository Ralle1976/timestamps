import type { DemoRolle } from '../services/authService';

export type VideoKategorie =
  | 'alle'
  | 'einstieg'
  | 'stammdaten'
  | 'planung_lohn'
  | 'api_audit';

export interface StepVideoGuide {
  id: string;
  title: string;
  role: string;
  demoRolle: DemoRolle;
  category: Exclude<VideoKategorie, 'alle'>;
  categoryLabel: string;
  duration: string;
  file: string;
  targetRoute: string;
  summary: string;
}

export const VIDEO_KATEGORIEN: { id: VideoKategorie; label: string }[] = [
  { id: 'alle', label: 'Alle Videos (17)' },
  { id: 'einstieg', label: '1. Ersteinweisung & Feld' },
  { id: 'stammdaten', label: '2. Personal, Rechte & Modelle' },
  { id: 'planung_lohn', label: '3. Planung, Aufträge & Lohn' },
  { id: 'api_audit', label: '4. Audit, Kiosk & API' },
];

export const DEMO_STEP_VIDEOS: StepVideoGuide[] = [
  {
    id: '01',
    title: '01 · Mitarbeiter: Stempeln, Pause & Stern-Schnellwahl',
    role: 'Mitarbeiter (Kommen/Gehen)',
    demoRolle: 'mitarbeiter',
    category: 'einstieg',
    categoryLabel: 'Ersteinweisung & Feld',
    duration: 'ca. 45 Sek.',
    file: '/videos/01-mitarbeiter-stempeln.webm',
    targetRoute: '/dashboard',
    summary:
      'Anwesenheit starten, Pflichtpause stempeln, schnell per Sternchen (★) wechseln und Feierabend sauber abschließen.',
  },
  {
    id: '02',
    title: '02 · Auftragsbezogen stempeln & Vortag-Warnung schließen',
    role: 'Mitarbeiter (Auftragsbezogen)',
    demoRolle: 'mitarbeiter_auftrag',
    category: 'einstieg',
    categoryLabel: 'Ersteinweisung & Feld',
    duration: 'ca. 50 Sek.',
    file: '/videos/02-auftrag-und-vortag.webm',
    targetRoute: '/time-tracking',
    summary:
      'Zeiten direkt einem Kundenauftrag mit Tätigkeit (Leistung) zuordnen und vergessene Endstempelungen vom Vortag nachbuchen.',
  },
  {
    id: '03',
    title: '03 · Kolonnenführer: Team-Sammelstempeln & Pause',
    role: 'Kolonnenführer',
    demoRolle: 'kolonnenfuehrer',
    category: 'einstieg',
    categoryLabel: 'Ersteinweisung & Feld',
    duration: 'ca. 55 Sek.',
    file: '/videos/03-kolonne-team-stempeln.webm',
    targetRoute: '/teams',
    summary:
      'Mitglieder einer Kolonne gemeinsam einstempeln, kollektive Pausen verbuchen und individuelle Anwesenheiten verwalten.',
  },
  {
    id: '04',
    title: '04 · Admin-Schnellstart: Vom Stammdaten-Setup bis zur Auswertung',
    role: 'Admin (Gesamtüberblick)',
    demoRolle: 'admin',
    category: 'einstieg',
    categoryLabel: 'Ersteinweisung & Feld',
    duration: 'ca. 60 Sek.',
    file: '/videos/04-admin-komplettablauf.webm',
    targetRoute: '/cockpit',
    summary:
      'Verwaltungs-Cockpit, korrekte Einrichtungs-Reihenfolge (Zeitmodelle → Mitarbeiter → Aufträge) und erster Monatsüberblick.',
  },
  {
    id: '05',
    title: '05 · Multikolonne, Bauakte, Leistungsnachweis & Fehlzeiten',
    role: 'Admin / Projektleitung',
    demoRolle: 'admin',
    category: 'einstieg',
    categoryLabel: 'Ersteinweisung & Feld',
    duration: 'ca. 60 Sek.',
    file: '/videos/05-multikolonne-auswertung.webm',
    targetRoute: '/auswertung',
    summary:
      'Kolonnenübergreifend buchen, Baustellenfotos & Pläne in der Bauakte dokumentieren sowie Leistungs- und Fehlzeitenberichte auswerten.',
  },
  {
    id: '06',
    title: '06 · Mitarbeiter, eigene Merkmale & Lebenszyklus-Historie',
    role: 'Admin / Personal',
    demoRolle: 'admin',
    category: 'stammdaten',
    categoryLabel: 'Personal, Rechte & Modelle',
    duration: 'ca. 55 Sek.',
    file: '/videos/06-mitarbeiter-merkmale-historie.webm',
    targetRoute: '/mitarbeiter',
    summary:
      'Voraussetzungs-Checkliste vor Mitarbeiteranlage, Stammdaten (PNr., Kürzel, Qualifikation), flexible Merkmale (Schuhgröße, Kranzugang) als Spaltenfilter und Historie inkl. Ausscheiden.',
  },
  {
    id: '07',
    title: '07 · Granulare Berechtigungen, Datenschutz & Kontobewegungen (+/-)',
    role: 'Admin / Sachbearbeitung Lohn',
    demoRolle: 'admin',
    category: 'stammdaten',
    categoryLabel: 'Personal, Rechte & Modelle',
    duration: 'ca. 60 Sek.',
    file: '/videos/07-berechtigungen-und-konten.webm',
    targetRoute: '/urlaubskonto',
    summary:
      'Abteilungs-Abschottung (Datenschutz Pro/Contra), 12 Einzelrechte je Mitarbeiter sowie Auszahlungen und Korrekturen (+/- Stunden & Tage) mit GoBD-Storno.',
  },
  {
    id: '08',
    title: '08 · Zeitmodelle (Woche/Jahr/Saison/Gleitzeit) & Regel-Simulator',
    role: 'Admin / Arbeitszeitrecht',
    demoRolle: 'admin',
    category: 'stammdaten',
    categoryLabel: 'Personal, Rechte & Modelle',
    duration: 'ca. 55 Sek.',
    file: '/videos/08-zeitmodelle-und-simulator.webm',
    targetRoute: '/zeitmodelle',
    summary:
      'Alle 5 Zeitmodell-Typen mit Arbeitstagen anlegen, Zuweisungen nachträglich befristen und Pausen-/Rundungsregeln im 10-Phasen-Simulator prüfen.',
  },
  {
    id: '09',
    title: '09 · SOLL-Planer, Zweitmonitor, Schichtplan & digitale Regieberichte',
    role: 'Disponent / Bauleitung',
    demoRolle: 'admin',
    category: 'planung_lohn',
    categoryLabel: 'Planung, Aufträge & Lohn',
    duration: 'ca. 60 Sek.',
    file: '/videos/09-planer-schichtplan-regiebericht.webm',
    targetRoute: '/planer',
    summary:
      'Serienplanung mit Live-Konfliktvorschau, DSGVO-maskierter Zweitmonitor, 4-Gruppen-Schichtplan (ArbZG §5/§6) und Signatur im Regiebericht.',
  },
  {
    id: '10',
    title: '10 · 4-Quadranten-Leistungen, Auswertung, Monatsabschluss & DATEV',
    role: 'Sachbearbeitung Lohn / Admin',
    demoRolle: 'admin',
    category: 'planung_lohn',
    categoryLabel: 'Planung, Aufträge & Lohn',
    duration: 'ca. 60 Sek.',
    file: '/videos/10-auswertung-monatsabschluss-datev.webm',
    targetRoute: '/monatsabschluss',
    summary:
      'Produktiv/Unproduktiv × Bezahlt/Unbezahlt sauber unterscheiden, Diagramme & Filter nutzen, Blocker klären und DATEV LODAS / LuG festschreiben.',
  },
  {
    id: '11',
    title: '11 · Kiosk-Wandterminal, Arbeitsschutz & GoBD-Auditkette',
    role: 'Admin / Prüfer (read-only)',
    demoRolle: 'admin',
    category: 'api_audit',
    categoryLabel: 'Audit, Kiosk & API',
    duration: 'ca. 50 Sek.',
    file: '/videos/11-kiosk-und-gobd-audit.webm',
    targetRoute: '/audit',
    summary:
      'Stationäres Terminal per PIN/Badge einrichten, Unfallmeldungen (SGB VII) dokumentieren und SHA-256 Auditkette plus Objekt-Historie verifizieren.',
  },
  {
    id: '12',
    title: '12 · REST-API: X-API-Key, Einweg-Abruf & Bidirektionaler ERP-Sync',
    role: 'Admin / IT-Schnittstelle',
    demoRolle: 'admin',
    category: 'api_audit',
    categoryLabel: 'Audit, Kiosk & API',
    duration: 'ca. 55 Sek.',
    file: '/videos/12-rest-api-und-erp-schnittstelle.webm',
    targetRoute: '/integrationen',
    summary:
      'API-Schlüssel (read / read_write / admin) erzeugen, Aufträge per POST einliefern und gestempelte Auswertungen/DATEV bidirektional zurücklesen.',
  },
  {
    id: '13',
    title: '13 · 4 Optische Varianten, Mitarbeiterfoto & Rechtssicherheit (EuGH/BAG/DSGVO)',
    role: 'Admin / Datenschutz & Branding',
    demoRolle: 'admin',
    category: 'stammdaten',
    categoryLabel: 'Personal, Rechte & Modelle',
    duration: 'ca. 45 Sek.',
    file: '/videos/13-design-varianten-mitarbeiterfoto-rechtssicherheit.webm',
    targetRoute: '/einstellungen',
    summary:
      'Zwischen 4 Oberflächen-Varianten (Werkbank Klar, SaaS-Studio, Leitstand Kompakt, Kontrast Plus) und 5 Farbwelten wählen, optionale Mitarbeiterfotos DSGVO-konform ohne Biometrie pflegen und Rechtsstandards abdecken.',
  },
  {
    id: '14',
    title: '14 · Einsatzplaner, Auslastungsmonitor & 3D-Leitstand',
    role: 'Disposition / Bauleitung / Admin',
    demoRolle: 'admin',
    category: 'planung_lohn',
    categoryLabel: 'Planung, Aufträge & Lohn',
    duration: 'ca. 55 Sek.',
    file: '/videos/14-ressourcenplaner-auslastung-vr-cockpit.webm',
    targetRoute: '/planer',
    summary:
      'Übersichtliche Symbole für Mitarbeiter, Fahrzeuge & Maschinen, Auftragsplaner nach Baustelle, Quartal-Grobplanung, Auslastungsregler und 3D-Leitstand.',
  },
  {
    id: '15',
    title: '15 · Startseite, EU/DACH-Rechtskompass, GoBD-Doku & Schnittstellen-Test',
    role: 'Entscheider / Prüfer / IT',
    demoRolle: 'admin',
    category: 'api_audit',
    categoryLabel: 'Audit, Kiosk & API',
    duration: 'ca. 55 Sek.',
    file: '/videos/15-api-sandbox-rechtskompass-gobd.webm',
    targetRoute: '/audit',
    summary:
      'Getrennter Firmen-Login & Demo-Schnellstart, ehrlicher EU/DACH-Rechtskompass, GoBD-Verfahrensdokumentation und getrennte Testumgebung für Buchhaltungs-Schnittstellen.',
  },
  {
    id: '16',
    title: '16 · Planer 2.0: Wochenplaner & Auftragszuweisung (Fokus-Zoom)',
    role: 'Disponent / Bauleitung',
    demoRolle: 'admin',
    category: 'planung_lohn',
    categoryLabel: 'Planung, Aufträge & Lohn',
    duration: 'ca. 50 Sek.',
    file: '/videos/planer-wochenplan.webm',
    targetRoute: '/planer',
    summary:
      'Automatisch gezoomter 720p-Fokus-Walkthrough: Zeithorizont wählen, Auftrag aus dem Dock zuweisen, Zellen markieren, Live-Konflikte prüfen und Einsätze bestätigen.',
  },
  {
    id: '17',
    title: '17 · Planer 2.0: Projektphasen, Meilensteine & Serientermine (Fokus-Zoom)',
    role: 'Disponent / Bauleitung',
    demoRolle: 'admin',
    category: 'planung_lohn',
    categoryLabel: 'Planung, Aufträge & Lohn',
    duration: 'ca. 50 Sek.',
    file: '/videos/planer-serien-phasen.webm',
    targetRoute: '/planer',
    summary:
      'Fokus-Walkthrough für Bauabschnitte & Serien: Projektphase mit Meilenstein definieren, Vorschau prüfen, bestätigen und Serientermine mit Feiertagsautomatik planen.',
  },
];
