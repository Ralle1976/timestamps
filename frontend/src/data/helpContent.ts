/**
 * Zentrale Hilfe-, Rollen-, Compliance- und FAQ-Inhalte für /hilfe
 * sowie wiederverwendbare Erklärtexte für InfoTooltip.
 * Die Teile A/B/C von MS 13 liegen in helpContentMs13*.ts und werden hier eingebunden.
 */

import { MODULE_GUIDES_MS12 } from './helpContentMs12';
import { FAQ_ITEMS_MS13_A, MODULE_GUIDES_MS13_A, TOOLTIPS_MS13_A } from './helpContentMs13A';
import { FAQ_ITEMS_MS13_B, MODULE_GUIDES_MS13_B, TOOLTIPS_MS13_B } from './helpContentMs13B';
import { FAQ_ITEMS_MS13_C, MODULE_GUIDES_MS13_C, TOOLTIPS_MS13_C } from './helpContentMs13C';
import { FAQ_ITEMS_WAVE10B, MODULE_GUIDES_WAVE10B, TOOLTIPS_WAVE10B } from './helpContentWave10b';
import { FAQ_ITEMS_WAVE11, MODULE_GUIDES_WAVE11, TOOLTIPS_WAVE11 } from './helpContentWave11';
import { MODULE_GUIDES_PLANER2 } from './helpContentPlaner2';
import { MODULE_GUIDES_VR_PLANER } from './helpContentVrPlaner';
import { ModuleFlag } from '../types';

export const DOMAIN_TOOLTIPS = {
  arbzgNetto: {
    title: 'ArbZG §3/§4 — Netto-Arbeitszeit & Pause',
    text: 'Gesetzliche Höchstarbeitszeit: max. 8 Std. täglich (ausnahmsweise 10 Std. bei Ausgleich). Ab 6 Std. sind 30 Min., ab 9 Std. 45 Min. Pause Pflicht — Pausen zählen nicht zur Netto-Arbeitszeit.',
  },
  arbzgRuhezeit: {
    title: 'ArbZG §5 — 11 Stunden Ruhezeit',
    text: 'Zwischen Arbeitsende (Gehen) und dem nächsten Arbeitsbeginn (Kommen oder Pause beenden) müssen mindestens 11 Stunden ununterbrochene Ruhezeit liegen. Das System warnt bei Unterschreitung.',
  },
  jarbschg: {
    title: 'JArbSchG — Jugendarbeitsschutz',
    text: 'Für Jugendliche unter 18 Jahren gelten strengere Grenzen: max. 8 Std./Tag, 30 Min. Pause ab 4,5 Std. bzw. 60 Min. ab 6 Std. sowie Nachtarbeitsverbot (20:00–06:00 Uhr).',
  },
  gobdStorno: {
    title: 'GoBD — Storno statt Löschen',
    text: 'Revisionssichere Zeiterfassung: Abgeschlossene Buchungen werden niemals spurlos gelöscht, sondern mit Begründung storniert und im unveränderlichen Audit-Log protokolliert.',
  },
  exportFormate: {
    title: 'CSV, PDF & DATEV-Lohnartenexport',
    text: 'CSV (Excel-kompatibel), PDF (Prüfbericht mit Ampel & Summen) und DATEV-Lohnartenexport (Normal-, Über- und Zuschlagsstunden mit Semikolon und Dezimalkomma in UTF-8-BOM).',
  },
  auftragsbuchung: {
    title: 'Anwesenheit & Auftragsbuchung',
    text: 'Die Anwesenheit erfasst Kommen, Pause, Dienstgang und Gehen. Parallel bucht die Auftragszeit dieselben Stunden auf konkrete Kundenaufträge und Leistungen für Nachkalkulation und Faktura. Ohne Auftragswahl läuft die Buchung auf den internen Gemeinkosten-Sammelauftrag.',
  },
  mindestlohn: {
    title: 'MiLoG — Mindestlohn-Prüfung (2026: 13,90 € / 2027: 14,60 €)',
    text: 'Der hinterlegte Stundenlohn dient als mandantenweiter Schwellenwert für die Plausibilitätsprüfung (5. MiLoV: ab 01.01.2026 13,90 EUR/h, ab 01.01.2027 14,60 EUR/h). Abweichende Tarif- oder Branchenmindestlöhne bitte manuell prüfen.',
  },
  pausenAutomatikBag: {
    title: 'Automatischer Pausenabzug & BAG 5 AZR 51/24',
    text: 'Ein automatischer Pausenabzug in der Software beweist vor Gericht nicht, dass die Pause tatsächlich gewährt wurde (BAG Urt. v. 12.02.2025 – 5 AZR 51/24). Deshalb ist die Automatik Opt-in und legt jeden Auto-Abzug zur Prüfung/Korrektur in die Konflikt-Inbox.',
  },
  vmaDreimonatsfrist: {
    title: 'VMA — Steuerliche 3-Monats-Frist (§ 9 Abs. 4a EStG)',
    text: 'Auf derselben Einsatzstelle sind Verpflegungspauschalen grundsätzlich auf 3 Monate begrenzt. Eine Unterbrechung von mindestens 28 Kalendertagen startet die Frist neu.',
  },
  gobdVerfahrensdoku: {
    title: 'GoBD-Verfahrensdokumentation & BetrVG § 87',
    text: 'Unter „Audit & Integrität“ exportiert TimeStamps die aktuellen Mandanten-Parameter (Rundung, Zeitzone, Pausenpolicy, Hash-Chain) als Markdown-Vorlage für Betriebsprüfer und Betriebsrat.',
  },
  apiSandbox: {
    title: 'Interaktive Docker API-Sandbox',
    text: 'Eigenständiger Demo-Container unter /api-sandbox/: erzeugt eine isolierte 60-Min.-Sandbox samt X-API-Key, testet Mock-Aufträge (Push/Pull, Idempotenz) und löscht Testdaten auf Klick DSGVO-konform.',
  },
  exportSperre: {
    title: 'Export-Sperre',
    text: 'Solange zu einem Eintrag eines Tages ein offener Korrekturantrag läuft, ist der Tag für den Export gesperrt. So exportiert niemand einen Stand, der sich durch die Freigabe noch ändert.',
  },
  festgeschrieben: {
    title: 'Export-Festschreibung & Delta',
    text: 'Ein festgeschriebener Lauf gilt als beim Empfänger angekommen. Weicht ein Wert später ab, exportiert das System nur die Differenz (Korrektur) bzw. den Gegenwert (Storno) — bereits ausgezahlte Stunden werden nie erneut in voller Höhe gebucht.',
  },
  ...TOOLTIPS_MS13_A,
  ...TOOLTIPS_MS13_B,
  ...TOOLTIPS_MS13_C,
  ...TOOLTIPS_WAVE10B,
  ...TOOLTIPS_WAVE11,
} as const;

export interface RoleGuide {
  role: string;
  badge: string;
  summary: string;
  permissions: string[];
}

export const ROLE_GUIDES: RoleGuide[] = [
  {
    role: 'Mitarbeiter',
    badge: 'Standard',
    summary: 'Erfasst eigene Arbeitszeiten, Pausen und reicht Urlaubs- oder Krankmeldungen ein.',
    permissions: [
      'Kommen, Pause und Gehen per 1-Klick stempeln',
      'Eigene Tageshistorie einsehen und Korrekturen/Stornos nachvollziehen',
      'Urlaubsanträge stellen und Krankmeldungen (§5 EFZG) anzeigen',
      'Eigene Wochen-/Monatsauswertung prüfen und exportieren',
    ],
  },
  {
    role: 'Kolonnenführer',
    badge: 'Teamleitung',
    summary: 'Koordiniert eine Baustellen-Kolonne und behält Zeiten sowie Anträge seines Teams im Blick.',
    permissions: [
      'Alle Funktionen eines Mitarbeiters',
      'Kolonnen-Übersicht, Sammelstempeln und Auftragszuordnung unter „Kolonnen“ verwalten',
      'Eigene Zeitkarten und Team-Stunden unter „Zeitkarten“ einsehen',
      'Abwesenheitsanträge der Kolonne prüfen',
    ],
  },
  {
    role: 'Admin',
    badge: 'Mandant',
    summary: 'Verwaltet den gesamten Betrieb (Mandant), Compliance-Regeln und Exporte für die Lohnbuchhaltung.',
    permissions: [
      'Volle Einsicht in alle Kolonnen, Mitarbeiter und Auswertungen des Mandanten',
      'Genehmigung/Ablehnung von Urlaubsanträgen',
      'Konfiguration von SMTP-Mailversand und Mindestlohn (MiLoG) unter „Einstellungen“',
      'Mandantenweite Betriebsprüfungs- und DATEV-Exporte',
    ],
  },
];

export interface ModuleGuide {
  title: string;
  route: string;
  description: string;
  steps: string[];
  /** Modul, zu dem die Anleitung gehoert: ist es per Branchen-Preset abgeschaltet, blendet /hilfe sie aus. */
  flag?: ModuleFlag;
}

export const MODULE_GUIDES: ModuleGuide[] = [
  {
    title: 'Verwaltungs-Cockpit',
    route: '/cockpit',
    description:
      'Live-Kennzahlen des Mandanten: Mitarbeiter, Anwesenheit, offene Anträge und Korrekturen, Monatsabschluss, Audit-Integrität, Überstunden, Resturlaub und Export-Sperre.',
    steps: [
      'Die Kennzahlen werden beim Öffnen geladen und danach minütlich aktualisiert; der Zeitstempel zeigt den Stand.',
      'Mit „Aktualisieren“ holen Sie den Stand sofort nach — steht ein Wert auf „—“, war er nicht berechenbar.',
      'Verwaltungskonten haben keinen Stempel-Zugang: „Meine Zeit“ gehört zu Mitarbeiterkonten.',
    ],
  },
  ...MODULE_GUIDES_VR_PLANER,
  {
    title: 'Dashboard & Schnellstart',
    route: '/dashboard',
    flag: 'stempeluhr',
    description: 'Zentrale Übersicht mit aktuellem Stempelstatus, Tages-/Wochen-/Monatssummen und direktem Einstieg.',
    steps: [
      'Prüfen Sie oben Ihren aktuellen Status (nicht eingestempelt, aktiv oder in Pause).',
      'Starten Sie die Schicht mit „Arbeit starten (Kommen)“ oder wechseln Sie für Projektzeiten direkt in „Auftragsbezogen“.',
      'Über den Stern-Knopf (★) unten rechts öffnen Sie ein frei belegbares Schnellwahl-Menü im Kreis für Kommen, Pause, Dienstgang, Aufträge oder Feierabend. Es zeigt nur die Stempel, die in Ihrem aktuellen Zustand möglich sind — vor dem Einstempeln z. B. kein Feierabend, in der gesetzlichen Ruhezeit kein Kommen.',
      'Fehlt das Ausstempeln eines früheren Tages, bleibt ein Warnhinweis mit 1-Klick-Sprung in die Zeitkorrektur stehen, bis die Schicht abgeschlossen ist — egal, wie alt der Stempel ist.',
      'Ein offener Stempel von vor gestern gilt als Korrekturfall: „Arbeit starten“ ist für heute frei. Ein Stempel von gestern (z. B. eine Nachtschicht) zählt noch als laufende Schicht — stempeln Sie zuerst „Feierabend“ oder korrigieren Sie ihn.',
    ],
  },
  {
    title: 'Zeiterfassung (Stempeln & Historie)',
    route: '/time-tracking',
    flag: 'stempeluhr',
    description: 'Rechtssichere Erfassung von Kommen, Pause und Gehen mit serverseitigem Zeitstempel.',
    steps: [
      'Wählen Sie optional einen Auftrag und klicken Sie auf „Kommen“.',
      'Nutzen Sie „Pause“ für Unterbrechungen und „Gehen“ zum Schichtende.',
      'In der Historie können Sie Zeiträume filtern; Korrekturen erfolgen GoBD-konform per Storno.',
    ],
  },
  {
    title: 'Auswertung & DATEV-Export',
    route: '/auswertung',
    description: 'Wochen- und Monatsübersicht mit Soll/Ist-Abgleich, Überstunden-Saldo, Zuschlägen und ArbZG-Ampel.',
    steps: [
      'Wählen Sie „Woche“ oder „Monat“ und setzen Sie den gewünschten Stichtag.',
      'Prüfen Sie die ArbZG-Ampel (Konform / Prüfen / Verstoß) je Mitarbeiter.',
      'Laden Sie den Bericht per 1-Klick als CSV, PDF oder DATEV-Lohnartenexport herunter.',
    ],
  },
  {
    title: 'Anträge (Urlaub & Krankmeldung)',
    route: '/antraege',
    description: 'Urlaubsanträge mit Genehmigungs-Workflow sowie Krankmeldungen als direkte Anzeige (§5 EFZG).',
    steps: [
      'Wählen Sie Antragsart (Urlaub oder Krankmeldung) und Zeitraum.',
      'Urlaubsanträge werden vom Admin/Kolonnenführer geprüft; Krankmeldungen gelten sofort als angezeigt.',
      'Ein Tag kann nur einmal abwesend sein: Liegt auf den gewählten Tagen schon eine eigene Abwesenheit (genehmigt, offen oder im Gegenvorschlag), wird die Anlage mit Nennung der Überschneidung abgelehnt.',
      'Anträge brauchen eine Beschäftigung: ohne Beschäftigung (inaktiv oder ausgeschieden) und für Tage vor dem Eintritt oder nach dem Austritt werden Anlage, Genehmigung und Gegenvorschlag mit Nennung des Grundes abgelehnt. Krankmeldungen bleiben davon ausgenommen.',
      'Der Prüf-Kontext zeigt Resturlaub, Beschäftigungsstatus (ausgeschieden), Team-Kollisionen und eigene Überschneidungen an.',
      'Sind die Tage bereits gebucht oder fehlt die Beschäftigung („Genehmigung nicht möglich“), bleibt nur Ablehnen oder ein Gegenvorschlag auf Tage innerhalb der Beschäftigung.',
      'Bei Warnhinweisen kann der Genehmiger eine Rückfrage an den Antragsteller stellen.',
      'Genehmigen öffnet erst eine Rückfrage als eigenes Fenster über der Seite: Der Titel bleibt auch auf dem Handy im Bild, die Seite dahinter lässt sich nicht bedienen. „Trotzdem genehmigen“ bzw. „Ja, genehmigen“ schickt den Antrag; „Abbrechen“ oder Escape schließt die Rückfrage, ohne etwas zu senden.',
      'Genehmigung aufheben (Stornieren): Bereits genehmigte Anträge lassen sich nicht einfach über „Zurückziehen“ (nur für offene Anträge) entfernen, sondern werden über „Stornieren“ (unter „Meine Anträge“) bzw. durch Admins im Bereich „Antrag prüfen“ → „Genehmigte Anträge (Storno)“ mit Pflichtbegründung (mind. 5 Zeichen, GoBD-Historie) storniert. Die Urlaubstage stehen danach wieder zur Verfügung und die Abwesenheit entfällt in Matrix, Kalender und Kollisionsprüfung.',
    ],
  },
  {
    title: 'Mitarbeiter & Rollen (Admin)',
    route: '/mitarbeiter',
    description: 'Mitarbeiter anlegen, Rollen (Mitarbeiter, Kolonnenführer, Admin, Disponent) vergeben und Kolonnen direkt zuordnen.',
    steps: [
      'Neue Mitarbeiter mit Vor-/Nachname, E-Mail, Rolle und Start-Kolonne anlegen; das Startpasswort braucht Buchstaben und Zahlen.',
      'Bestehende Mitarbeiter per Klick zum Kolonnenführer befördern oder zwischen Kolonnen verschieben.',
      'Reine Bürokonten können über „Stempelt eigene Zeit“ vom mobilen Stempeln getrennt werden.',
    ],
  },
  {
    title: 'Kolonnen & Sammelstempeln',
    route: '/teams',
    flag: 'kolonnen',
    description: 'Verwaltung von Baustellen-Kolonnen, Teammitgliedern und gemeinsamem Kolonnen-Stempeln (ab Kolonnenführer).',
    steps: [
      'Admins legen neue Kolonnen an und bestimmen einen Kolonnenführer per Namensauswahl.',
      'Kolonnenführer stempeln oben im Block „Kolonnen-Sammelstempeln“ ausgewählte Kollegen oder die gesamte Kolonne auf einmal ein (Kommen) bzw. einzeln/gesamt in den Feierabend.',
      'Bei „Kolonne / Multikolonne“ in der Auftragsbuchung werden alle aktiven Kolonnenmitglieder automatisch mitgebucht.',
    ],
  },
  ...MODULE_GUIDES_PLANER2,
  {
    title: 'Zweitmonitor (DSGVO-maskiert)',
    route: '/planer/monitor',
    description: 'Abkoppelbarer Monitor ohne Login: nur Namen, Kolonne und Einsatz-Status — keine Krankheitsgründe, keine Lohn-/Stundensätze.',
    steps: [
      'Token in der Monitor-Verwaltung (SOLL-Ressourcenplaner) ausstellen und am Gerät unter /planer/monitor einfügen.',
      'Optional Monitor-PIN setzen; das Gerät sperrt sich nach 5 Minuten Inaktivität.',
      'Das Gerät zeigt ausschließlich serverseitig maskierte Daten (Abwesenheit nur als „Abwesend“).',
      'Token jederzeit in der Monitor-Verwaltung sperren — der Abruf endet sofort.',
    ],
  },
  {
    title: 'Kalender & Team-Matrix',
    route: '/kalender',
    description:
      'Beliebige Zeiträume in fünf Ansichten: Tag, Liste, Wochenkalender (Mo–So), Monatsraster und Team-Matrix (ab Kolonnenführer).',
    steps: [
      'Wählen Sie oben den Zeitraum (z. B. 01.11.–28.12.) oder eine Schnellauswahl.',
      'Wechseln Sie zwischen Tag, Liste, Woche, Monat und Team-Matrix; die Verwaltung startet in der Team-Ansicht.',
      'Im Umfang wählen Sie „Alle Mitarbeiter“ oder eine Kolonne — ein Filter auf einen einzelnen Mitarbeiter ist nicht möglich.',
      'In der Matrix bedeuten Farbe, Icon und Text den Tagesstatus; ein Schloss markiert die Export-Sperre wegen eines offenen Korrekturantrags.',
      'Antippen oder Klicken einer Zelle klappt unter der Zeile ihre Begründung auf: Status, Arbeitszeit, Fehlbuchungen, Hinweise und Sperrgrund — auch am Smartphone ohne Tooltip. Erneutes Antippen, „Details schließen“ oder Escape (Fokus in der Matrix) schließt die Zeile.',
    ],
  },
  {
    title: 'Nachkorrekturen',
    route: '/korrekturen',
    description: 'Korrekturantrag stellen (Mitarbeiter) und entscheiden (Sachbearbeiter-Inbox mit Diff und ArbZG-Auswirkung).',
    steps: [
      'Mitarbeiter: In der Historie beim Eintrag „Korrektur beantragen“ wählen, neuen Wert und Pflichtgrund eintragen.',
      'Sachbearbeiter: In der Inbox Diff „Alt vs. Neu“, ArbZG-Auswirkung und Begründung prüfen.',
      'Freigeben erzeugt den korrigierten Eintrag und storniert das Original; alternativ Rückfrage stellen oder mit Begründung ablehnen.',
    ],
  },
  {
    title: 'Audit & Integrität',
    route: '/audit',
    description: 'GoBD-Audit-Viewer für Mandanten-Admins: Hash-Chain prüfen, Kette lesen, Objekt-Historie einsehen.',
    steps: [
      '„Integrität prüfen“ verifiziert die SHA-256-Kette und nennt die erste ungültige Sequenz.',
      'Die Objekt-Historie beantwortet „Wer hat das geändert?“ mit Alt-/Neuwert je Änderung.',
      'Aus Einträgen und Mitarbeitern führt das Uhr-Symbol direkt in die Historie des Objekts.',
    ],
  },
  {
    title: 'Aufträge & Leistungen (Backoffice)',
    route: '/auftraege',
    flag: 'auftragsbuchung',
    description: 'Pflege der Abrechnungsaufträge und ihrer Leistungen/Tätigkeiten für die Auftragsbuchung (ab Kolonnenführer).',
    steps: [
      'Legen Sie Aufträge mit Nummer, Kunde und Zeitraum an; der interne Gemeinkosten-Sammelauftrag ist fest eingebaut und kann nicht gelöscht oder deaktiviert werden.',
      'Pflegen Sie je Auftrag die Tätigkeiten (Leistungen) mit Einheit (h, stk, m, m², pauschal) und optionalem Stundensatz.',
      'Mitarbeiter buchen im Stempel-Modul per 1-Klick auf Auftrag/Tätigkeit — ohne Wahl gilt der interne Auftrag.',
    ],
  },
  {
    title: 'Schichtplan (Früh/Spät/Nacht & Tausch)',
    route: '/schichtplan',
    flag: 'schichtplan',
    description: 'Turnuspläne aus Schichtzyklen (z. B. 2F-2S-2N-4FREI), manuelle Zuordnungen/Tausche mit gesetzlichen Prüfungen (ArbZG §5/§6, TzBfG §12) und §3b-Zuschlägen.',
    steps: [
      'Der 14-Tage-Plan zeigt je Kolonne/Gruppe den Zyklus-Code: F (Früh), S (Spät), N (Nacht), WE (Wochenende), FREI.',
      'Admins/Kolonnenführer tragen über „Zuordnen“ manuelle Schichten oder Ausnahmen ein; Abweichungen vom Zyklus erscheinen in der Override-Spalte. Dieselbe Schicht für denselben Mitarbeiter und Tag erneut zuzuordnen ersetzt die bisherige Zuordnung: Sie wird storniert und bleibt im Audit-Log nachvollziehbar.',
      'Bei Tausch oder kurzfristiger Planung prüft das System Ruhezeit (ArbZG §5), Nachtarbeit (§6) und 4-Tage-Frist (TzBfG §12); harte Verstöße blockieren, Warnungen werden auditiert.',
      'Admins sehen unter „§3b-Zuschläge“ die minutengenaue Nacht-/Feiertagssplitzung (Silvester bis Mitternacht, DATEV-Lohnarten 1040–1070).',
      'Admins pflegen im unteren Bereich Schichtdefinitionen (Zeiten, Pausen, Mindestbesetzung), Zyklen und Gruppen.',
    ],
  },
  {
    title: 'Ressourcen-Stammdaten',
    route: '/planer/ressourcen',
    description: 'Stammdaten des Planers: Mitarbeiter, Fahrzeuge, Maschinen und Externe mit Qualifikationen, Sätzen, Sperrzeiten und Bedienpflicht.',
    steps: [
      'Der Typfilter über der Tabelle blendet Alle, Mitarbeiter, Fahrzeuge, Maschinen oder Externe ein.',
      '„Ressource anlegen“ öffnet das Formular mit Typwahl: Fahrzeuge mit Kennzeichen und Kategorie, Maschinen mit Kennzeichen/Inventar und Pflicht-Qualifikation.',
      'Mitarbeiter-Ressourcen werden aus dem Mitarbeiterstamm übernommen — die Synchronisation im Formular legt fehlende an.',
      'Je Ressource pflegen Sie Nachweise (Qualifikationen mit Ablaufdatum), zeitlich gültige Sätze und Sperrzeiten (Wartung, TÜV/UVV).',
    ],
  },
  {
    title: 'Meine Termine & Zeiterfassung starten',
    route: '/meine-termine',
    description: 'Eigene freigegebene Einsätze in Tag/Woche/Monat — nur innerhalb des konfigurierten Sichtbarkeits-Horizonts.',
    steps: [
      'Ansicht Tag/Woche/Monat wählen und mit den Pfeilen blättern.',
      'Freigegebene Termine mit „Bestätigen“ annehmen.',
      '„Zeiterfassung starten“ stempelt direkt auf Auftrag und Kolonne des Termins; ohne Auftrag bitte über das Dashboard stempeln.',
    ],
  },
  {
    title: 'Einstellungen & Passwort',
    route: '/einstellungen',
    description: 'Passwortwechsel für alle Nutzer; SMTP-Mailversand und Mindestlohn-Schwelle für Admins.',
    steps: [
      'Ändern Sie unter „Passwort“ regelmäßig Ihr persönliches Kennwort (mind. 8 Zeichen, mit Buchstaben und Zahlen).',
      'Admins pflegen unter „Einstellungen“ den Mailserver für Passwort-Resets und den MiLoG-Satz.',
    ],
  },
  {
    title: 'Sätze & Controlling (Admin)',
    route: '/saetze',
    description: 'Versionierte Sätze (Qualifikationen, Stundensätze, Zuschläge, Verrechnung), Vier-Augen-Freigaben und Soll-Ist-Nachkalkulation.',
    steps: [
      'Pflegen Sie unter „Tarife & Stundensätze“ neue Versionen mit Gültigkeitszeitraum und Grund (GoBD-Nachweis); überlappende Zeiträume weist das System ab.',
      'Rückwirkende Satz-Änderungen erfordern eine Vier-Augen-Freigabe durch eine zweite Person: Antrag stellen, freigeben lassen, dann ausführen.',
      'Unter „Freigaben“ entscheiden Sie über offene Anträge (Sammel-Storno, Export-Wiedereröffnung, Satz-Änderungen, DSGVO-Anonymisierung) – die Freigabe durch den Antragsteller selbst ist technisch ausgeschlossen.',
      'Die Nachkalkulation rechnet erfasste Stunden mit den historisch zum Buchungstag gültigen Sätzen und liefert Soll-Ist samt Deckungsbeitrag als PDF/CSV-Export.',
    ],
  },
  {
    title: 'Integrationen (Lohn-Export & Auftrags-Import)',
    route: '/integrationen',
    description: 'Exporte für DATEV LODAS/Lohn und Gehalt, Lexware, ADDISON, Sage, Agenda und BRZ-Baulohn mit Festschreibung — plus CSV/Excel-Import für Aufträge.',
    steps: [
      'Lohn-Export: Profil, Zeitraum und Stichtag wählen, dann „Vorschau (Dry-Run)“ prüfen.',
      'Die Vorschau zeigt neu, Korrekturen (Differenz) und Stornos; erst danach „Festschreiben“.',
      'Auftrags-Import: CSV/Excel wählen, Vorschau prüfen (anlegen/aktualisieren/Fehler), dann importieren.',
    ],
  },
  {
    title: '2FA (Zwei-Faktor-Authentifizierung)',
    route: '/einstellungen',
    description: 'Zusaetzliche Anmeldungssicherung mit Authenticator-App (TOTP). Fuer Pflicht-Rollen wird das Setup an der Anmeldung erzwungen; Recovery-Codes dienen als Ersatzweg.',
    steps: [
      'Einrichtung: Einstellungen oeffnen, unter „2FA“ auf „Jetzt einrichten“ klicken und das Secret mit der Authenticator-App einscannen.',
      'Bestaetigen Sie die Einrichtung mit einem 6-stelligen Code aus der App.',
      'Bewahren Sie die einmaligen Recovery-Codes sicher auf - sie werden nur einmal angezeigt.',
      'Bei der Anmeldung: Passwort, dann aktueller Code aus der App (oder Recovery-Code, falls die App verloren ging).',
    ],
  },
  {
    title: 'Zeitmodelle (Sollzeiten, Admin)',
    route: '/zeitmodelle',
    description: 'Mandanten-eigene Sollzeitmodelle: Woche, Monat, Jahr, Saison (Sommer/Winter) und Gleitzeit mit Rahmen-/Kernzeit. Zuweisungen an Mitarbeiter mit Gueltigkeitszeitraum - Ueberschneidungen werden abgelehnt.',
    steps: [
      'Zeitmodell anlegen: „Neues Zeitmodell“, Typ waehlen - die noetigen Felder passen sich an (z. B. Soll-Wochenstunden, Sommer/Winter oder Rahmen-/Kernzeit).',
      'Zuweisungen: Beim Modell „Zuweisungen“ öffnen, Mitarbeiter per Name aus dem Dropdown wählen und Gültigkeitszeitraum eintragen. Überlappende Zeiträume weist das System zurück.',
      'Prognose: Unten Mitarbeiter aus dem Dropdown wählen und Zeitraum eingeben, um die Sollstunden für den Zeitraum zu berechnen.',
    ],
  },
  {
    title: 'Aussendienst Pro (Fahrt, VMA & Regieberichte)',
    route: '/regieberichte',
    description: 'Fahrtzeit (bezahlt/unbezahlt), Kilometer, VMA (R 9.11), Auslöse und digitale Kunden-Regieberichte mit Touch-/Maus-Signatur und gebrandetem PDF.',
    steps: [
      'Admin schaltet das Modul unter „Einstellungen → Aussendienst Pro“ ein — oder wählt ein Branchen-Preset (Handwerk, Reinigung, Wartung = an; Büro = aus).',
      'Bei aktiver Auftragsbuchung erscheint das Panel „Aussendienst (Fahrt & VMA)“: Fahrtzeit, Kilometer, Auslöse und Material-/Foto-Notiz erfassen und speichern.',
      'Der VMA-Vorschlag leitet sich aus der Buchungsdauer ab (ab 8h = 14 €, ab 24h = 28 € nach R 9.11 LStR); der Betrag wird serverseitig fixiert.',
      'Unter „Regieberichte“ Bericht anlegen, Positionen pflegen (nur solange „offen“) und direkt beim Kunden per Finger/Maus unterschreiben lassen.',
      'Nach der Signatur erzeugt das System ein gebrandetes Kunden-PDF mit Zeitstempel und Nachweis-Hash; Änderungen danach nur per Storno (mit Grund) + Neuanlage.',
    ],
  },
  ...MODULE_GUIDES_MS13_A,
  ...MODULE_GUIDES_MS13_B,
  ...MODULE_GUIDES_MS13_C,
  ...MODULE_GUIDES_MS12,
  {
    title: 'Monatsabschluss (Admin)',
    route: '/monatsabschluss',
    description: '3-Stufen-Monatsabschluss: Mitarbeiter-Freigabe → Vorgesetzten-Prüfung mit Blocker-Checkliste → Lohn-Festschreibung. Festgeschriebene Monate sind eingefroren.',
    steps: [
      'Stufe 1 – Freigabe: Jeder Mitarbeiter prüft seine 12 Monate und gibt den Monat mit optionalem Kommentar frei.',
      'Stufe 2 – Prüfung: Admins laden je Mitarbeiter die Blocker-Checkliste (offene Schichten, fehlende Stempel, offene Anträge/Korrekturen). Mit ArbZG-Verstößen nur nach Kenntnisnahme.',
      'Stufe 3 – Festschreibung: Nach erfolgreicher Prüfung den Lohn festschreiben; danach ist der Monat für Änderungen gesperrt.',
      'Bleibt eine Prüfung bei Blockern hängen, löst die Checkliste die offenen Punkte auf und startet erneut.',
    ],
  },
  {
    title: 'Arbeitsunfälle (SGB VII)',
    route: '/arbeitsunfaelle',
    description: 'Unfall-Dokumentation nach SGB VII §193: Erfassung mit Zeugen und Erste-Hilfe, automatische Meldepflicht-Prüfung (Tod oder Arbeitsunfähigkeit > 3 Kalendertage), Meldefrist-Warnung (Kenntnisnahme + 3 Kalendertage), BG-Meldung mit Aktenzeichen, Melde-PDF als GoBD-Beleg.',
    steps: [
      'Neu: Person, exakter Zeitpunkt, Ort, Hergang (mind. 10 Zeichen), Verletzungsart und bekannte Ausfalltage eintragen — Meldepflicht und Frist berechnet der Server.',
      'Meldefrist: Bei meldepflichtigen Fällen zeigt das Badge die Frist bis (Kenntnisnahme + 3 Kalendertage); rot heißt versäumt.',
      'BG-Meldung: Bei erfassten Einträgen „BG-Meldung“ öffnen, Meldedatum und BG-Aktenzeichen eintragen. Danach ist der Eintrag unveränderlich.',
      'Abschluss: Nach Meldung oder Auszahlung den Fall abschließen; der Status wechselt zu „Abgeschlossen“.',
      'Storno (nur Admin): Korrekturen laufen über „Storno + Neuanlage“ — der Eintrag wird nie gelöscht (GoBD).',
      'Melde-PDF: Als Beleg herunterladen; der Download hinterlegt das PDF revisionssicher beim Eintrag.',
    ],
  },
  ...MODULE_GUIDES_WAVE10B,
  ...MODULE_GUIDES_WAVE11,
];

export interface FaqItem {
  question: string;
  answer: string;
}

export const FAQ_ITEMS: FaqItem[] = [
  {
    question: 'Warum kann ich einen falschen Zeiteintrag nicht einfach löschen?',
    answer:
      'Nach den Grundsätzen ordnungsmäßiger Buchführung (GoBD) müssen Arbeitszeitdaten revisionssicher bleiben. Fehlbuchungen werden daher storniert und mit Grund im Audit-Log protokolliert, statt sie spurlos zu entfernen.',
  },
  {
    question: 'Wie korrigiere ich einen falschen Zeitstempel?',
    answer:
      'In der Historie beim Eintrag „Korrektur beantragen“ wählen, den richtigen Zeitpunkt und eine Begründung eintragen. Der Original-Stempel bleibt stehen; die Sachbearbeitung prüft den Antrag inklusive ArbZG-Auswirkung und gibt ihn frei oder lehnt ihn ab.',
  },
  {
    question: 'Warum erscheint beim Stempeln ein Hinweis zur 11-Stunden-Ruhezeit?',
    answer:
      'Nach §5 ArbZG müssen zwischen Arbeitsende („Gehen“) und dem nächsten Arbeitsbeginn („Kommen“) mindestens 11 Stunden Ruhezeit liegen. Das System prüft diesen Abstand automatisch. Wird nach dem Feierabend eine Pause gestartet, gilt dasselbe für „Pause beenden“ – auch das ist ein Arbeitsbeginn.',
  },
  {
    question: 'Warum erscheint beim Stempeln ein Hinweis zur Uhrzeit-Abweichung?',
    answer:
      'Ihre Geräteuhr weicht stärker von der Serverzeit ab, als die Verwaltung als Toleranz festgelegt hat. Der Stempel wird trotzdem mit der verlässlichen Serverzeit gespeichert – bitte synchronisieren Sie die Geräteuhr. Oberhalb der Block-Grenze wird das Stempeln abgelehnt.',
  },
  {
    question: 'Warum sehe ich den Menüpunkt „Kolonnen“ oder „Einstellungen“ nicht?',
    answer:
      'Die Navigation passt sich Ihrer Rolle an: „Kolonnen“ ist ab Kolonnenführer sichtbar, „Einstellungen“ ausschließlich für Mandanten-Admins.',
  },
  {
    question: 'Warum erscheint „Anmeldung konnte nicht geprüft werden“ statt der Seite?',
    answer:
      'Die App konnte beim Öffnen nicht prüfen, ob Ihre Anmeldung noch gilt: Der Server ist nicht erreichbar oder antwortet mit einem Fehler. Ihre Anmeldung bleibt erhalten, ein neuer Login ist nicht nötig. Sobald die Verbindung wieder steht, tippen Sie auf „Erneut versuchen“ oder laden die Seite neu.',
  },
  {
    question: 'Warum sehe ich als Verwaltung keine „Meine Zeit“?',
    answer:
      'Verwaltungskonten (Admin, Projektleitung, Lohn-Sachbearbeitung, Prüfung) verwalten und stempeln nicht. Die Stempel-Seiten sind für diese Rollen gesperrt. Wer selbst Zeit erfassen soll, nutzt ein eigenes Konto mit der Berechtigung „Eigene Zeit erfassen“.',
  },
  {
    question: 'Woher bekomme ich meine Zugangsdaten?',
    answer:
      'Ihr Mandanten-Administrator legt Ihr Konto an und teilt Ihnen die initialen Zugangsdaten mit. Im DEMO_MODE stehen auf der Login-Seite zusätzlich 1-Klick-Demo-Konten bereit.',
  },
  {
    question: 'Welches Format nutzt der DATEV-Export?',
    answer:
      'Der DATEV-Lohnartenexport liefert eine Semikolon-getrennte CSV-Datei (UTF-8 mit BOM) mit deutschem Dezimalkomma für Normal-, Über- und Zuschlagsstunden.',
  },
  {
    question: 'Was ist 2FA und wann ist sie Pflicht?',
    answer:
      '2FA (Zwei-Faktor-Authentifizierung) ergänzt das Passwort um einen 6-stelligen Code aus einer Authenticator-App. Der Mandanten-Admin legt fest, für welche Rollen 2FA Pflicht ist; Pflicht-Rollen werden bei der Anmeldung direkt durch die Einrichtung geführt. Wer die Authenticator-App verliert, meldet sich mit einem Recovery-Code an und lässt sich vom Admin über das Vier-Augen-Verfahren einen Reset ausstellen.',
  },
  {
    question: 'Was bedeuten die verschiedenen Zeitmodell-Typen?',
    answer:
      'Woche: feste Soll-Wochenstunden auf gewählten Arbeitstagen. Monat/Jahr: fester Sollwert pro Monat bzw. Jahr. Saison: unterschiedliche Soll-Wochenstunden für Sommer- und Winterhalbjahr. Gleitzeit: Rahmen- und Kernzeitfenster mit Soll-Wochenstunden. Ein Mitarbeiter hat zu jedem Zeitpunkt genau ein gültiges Modell — überlappende Zuweisungen lehnt das System ab.',
  },
  {
    question: 'Wie funktioniert die REST-API (Einweg vs. bidirektional)?',
    answer:
      'Unter „Integrationen → REST-API & API-Schlüssel“ erzeugen Admins mandantenbezogene X-API-Key-Schlüssel. Mit Scope „read“ rufen externe Systeme Zeiten, Leistungsnachweise und DATEV-Daten ab (Outbound/Pull). Mit Scope „read_write“ legen ERP-Systeme automatisiert Aufträge und Merkmale an (Inbound/Push) und holen anschließend die gestempelten Ist-Zeiten wieder ab (bidirektionaler Roundtrip).',
  },
  {
    question: 'In welcher Reihenfolge richte ich einen neuen Mandanten ein?',
    answer:
      'Erst Zeitmodelle (/zeitmodelle), Qualifikationen & Stundensätze (/saetze) und ggf. individuelle Merkmale (/merkmale) anlegen — danach Mitarbeiter (/mitarbeiter) inklusive Start-Zeitmodell und Erfassungsmodus anlegen, Kolonnen (/teams) zuordnen und Aufträge samt 4-Quadranten-Leistungen (/auftraege) erfassen.',
  },
  {
    question: 'Sind Mitarbeiter-Profilfotos Pflicht und DSGVO-konform?',
    answer:
      'Nein — Profilfotos bei Mitarbeiteranlage oder im Mitarbeiter-Drawer (/mitarbeiter) sind rein freiwillig (Einwilligung nach Art. 6 Abs. 1 lit. a DSGVO, § 26 Abs. 2 BDSG) und ohne biometrische Gesichtserkennung (kein Art. 9 DSGVO). Beim Upload entfernt der Server EXIF-/GPS-Metadaten automatisch. Bei Widerruf oder Art.-17-Löschung wird das Bild spurlos gelöscht; im System erscheinen dann wieder die Initialen.',
  },
  {
    question: 'Wie passe ich die optischen Design-Varianten für meinen Betrieb an?',
    answer:
      'Unter Einstellungen → Design & Kunden-Branding (/einstellungen) kombinieren Admins 5 strukturelle Oberflächen-Varianten (Werkbank Klar, Modernes SaaS-Studio, Leitstand Kompakt, Kontrast Plus für Baustelle/Barrierefreiheit, Brushed Graphite als dunkler Studio-Look auf Probe) mit 5 Branchen-Farbwelten, Wunsch-Akzentfarbe (mit Live-WCAG-AA-Kontrastprüfung >= 4,5:1), Firmennamen und Hell/Dunkel-Modus — inklusive Live-Vorschau. Der Schalter „Hell / Dunkel" oben in jeder Kopfzeile (auch auf Landingpage, Login und API-Sandbox) wechselt das Farbschema für dieses Gerät, ohne die Einstellungen zu öffnen; solange dort niemand gewählt hat, folgt die Oberfläche dem Farbschema des Betriebssystems.',
  },
  {
    question: 'Welche Urteile und Gesetze erfüllt TimeStamps (EuGH / BAG / ArbZG / MiLoG / GoBD)?',
    answer:
      'TimeStamps deckt das EuGH-Urteil C-55/18 (objektives, verlässliches, zugängliches System) und den BAG-Beschluss 1 ABR 22/21 (§ 3 Abs. 2 Nr. 1 ArbSchG) lückenlos ab: unveränderliche Server-Zeitstempel, konfigurierbare ArbZG-Auswertungszeitzone & Clock-Drift-Policy, automatische/echtzeitgenaue Ruhepausen, § 17 MiLoG-Mindestlohnprüfung, SHA-256-Auditkette, GoBD Z1/Z2/Z3-Prüferexport und DATEV LODAS/LuG.',
  },
  ...FAQ_ITEMS_MS13_A,
  ...FAQ_ITEMS_MS13_B,
  ...FAQ_ITEMS_MS13_C,
  ...FAQ_ITEMS_WAVE10B,
  ...FAQ_ITEMS_WAVE11,
];

