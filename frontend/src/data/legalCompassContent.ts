/**
 * Rechtliche Transparenz- & Quellenbasis (EU / DACH) fuer /hilfe und /rechtskompass.
 * Alle Aussagen unterscheiden strikt zwischen:
 * - 'validiert': konkret im Code umgesetzt & durch automatisierte Tests belegt
 * - 'im_ausbau': technisch vorbereitet / Wave-8-Ausbau (noch nicht extern zertifiziert)
 * - 'offen': rechtlich unklar, schwebende Gesetzgebung oder betriebsspezifisch zu klaeren
 */

export type LegalStatus = 'validiert' | 'im_ausbau' | 'offen';

export interface LegalCompassEntry {
  id: string;
  titel: string;
  norm: string;
  status: LegalStatus;
  statusLabel: string;
  zusammenfassung: string;
  systemBeleg: string;
  offeneGrenze: string;
  quelleLabel: string;
  quelleUrl: string;
}

export interface OfficialSourceLink {
  label: string;
  url: string;
  hinweis: string;
}

export const LEGAL_STATUS_META: Record<
  LegalStatus,
  { label: string; badgeClass: string; symbol: string }
> = {
  validiert: {
    label: 'Belegbar & validiert',
    badgeClass: 'border-success-600/30 bg-success-50 text-success-600',
    symbol: '✓',
  },
  im_ausbau: {
    label: 'Im Ausbau / Teil-Umsetzung',
    badgeClass: 'border-warning-600/30 bg-warning-50 text-warning-600',
    symbol: '◐',
  },
  offen: {
    label: 'Rechtlich offen / Klärungsbedarf',
    badgeClass: 'border-danger-600/30 bg-danger-50 text-danger-600',
    symbol: '!',
  },
};

export const OPEN_SOURCE_CONTRIBUTION_URL = 'https://github.com/Ralle1976/timestamps';

export const LEGAL_COMPASS_ENTRIES: LegalCompassEntry[] = [
  {
    id: 'eugh-bag-erfassung',
    titel: 'Grundpflicht objektiver Arbeitszeiterfassung',
    norm: 'EU-RL 2003/88/EG · EuGH C-55/18 · BAG 1 ABR 22/21 · § 3 Abs. 2 Nr. 1 ArbSchG',
    status: 'validiert',
    statusLabel: 'Belegbar & validiert',
    zusammenfassung:
      'Beginn, Ende und Dauer der täglichen Arbeitszeit müssen objektiv, verlässlich und zugänglich dokumentiert werden — unabhängig von der Betriebsgröße.',
    systemBeleg:
      'Serverseitige UTC-Zeitstempel, zwangsläufige Kommen/Pause/Gehen-Erfassung (Web, Offline-PWA mit FIFO-Outbox, Kiosk, Kolonne) sowie Clock-Drift-Policy.',
    offeneGrenze:
      'Die geplante Novellierung des § 16 ArbZG (elektronische Formpflicht, Übergangsfristen nach Betriebsgröße, Ausnahmen für leitende Angestellte) befindet sich weiter in politischer Diskussion.',
    quelleLabel: 'BMAS-FAQ Arbeitszeiterfassung',
    quelleUrl:
      'https://www.bmas.de/DE/Arbeit/Arbeitsrecht/Arbeitnehmerrechte/Arbeitszeitschutz/Fragen-und-Antworten/faq-arbeitszeiterfassung.html',
  },
  {
    id: 'bag-pausenautomatik',
    titel: 'Automatischer Pausenabzug vs. tatsächliche Pause',
    norm: '§ 4 ArbZG · BAG Urt. v. 12.02.2025 – 5 AZR 51/24',
    status: 'validiert',
    statusLabel: 'Belegbar mit Hinweis-Pflicht',
    zusammenfassung:
      'Ab > 6 Std. sind mind. 30 Min., ab > 9 Std. 45 Min. Pause in Blöcken von ≥ 15 Min. vorgeschrieben. Das BAG stellte 2025 klar: Ein automatischer Software-Pausenabzug ist nicht verboten, beweist vor Gericht aber NICHT, dass die Pause tatsächlich gewährt und genommen wurde.',
    systemBeleg:
      'Pausenautomatik ist strikt Opt-in (Default AUS), zählt nur Blöcke ≥ 15 Min. (pausen_automatik.py), markiert automatische Abzüge mit 30-Tage-Zähler in der D1-Inbox (/inbox) und bietet 1-Klick-Korrektur sowie „Durchgearbeitet-Override“.',
    offeneGrenze:
      'Der Betrieb muss Arbeitsabläufe organisatorisch so gestalten, dass Pausen tatsächlich genommen werden können, und Korrekturen bei durchgearbeiteter Zeit zulassen.',
    quelleLabel: 'BAG Entscheidungsdatenbank (5 AZR 51/24)',
    quelleUrl: 'https://www.bundesarbeitsgericht.de/entscheidungen/',
  },
  {
    id: 'arbzg-grenzen',
    titel: 'Höchstarbeitszeit, 11h-Ruhezeit & Nacht-/Sonntagsarbeit',
    norm: '§§ 3, 5, 6, 9, 11 ArbZG',
    status: 'validiert',
    statusLabel: 'Belegbar & validiert',
    zusammenfassung:
      'Max. 8 Std./Tag (10 Std. bei Ausgleich in 6 Mon./24 Wo.), 11 Std. ununterbrochene Ruhezeit zwischen Arbeitsende und nächstem Beginn, Ersatzruhetage für Sonn-/Feiertagsarbeit.',
    systemBeleg:
      '10-Stufen-Rechenengine (Golden Vectors G01–G10), 11h-Ruhezeit-Hardblock (HTTP 422), Nachtarbeits-/Ersatzruhetag-Prüfung (14/56 Tage) und konfigurierbare Auswertungszeitzone.',
    offeneGrenze:
      'Die politische Debatte um eine wöchentliche statt täglicher Höchstarbeitszeit über Tarifverträge ist gesetzlich noch offen.',
    quelleLabel: 'EUR-Lex Richtlinie 2003/88/EG',
    quelleUrl: 'https://eur-lex.europa.eu/legal-content/DE/TXT/?uri=CELEX:32003L0088',
  },
  {
    id: 'jarbschg-muschg',
    titel: 'Jugendarbeitsschutz & Mutterschutz (inkl. Feiertagsprüfung)',
    norm: '§§ 8, 11, 14, 17 JArbSchG · §§ 3–7 MuSchG',
    status: 'validiert',
    statusLabel: 'Belegbar & validiert',
    zusammenfassung:
      'Strengere Grenzen für Jugendliche (< 18 J.: max. 8h/40h, Pausen 30/60 Min., Nachtverbot 20–06h, Sonn-/Feiertagsverbot) sowie Schutzfristen und Stillzeiten im MuSchG.',
    systemBeleg:
      'Separate Engines getrennt von Erwachsenenwerten; Wave 8A prüft neben Sonntagen nun auch aktiv gepflegte Mandanten-Feiertage (Fallback bundeseinheitliche DE-Feiertage).',
    offeneGrenze:
      'Regionale Feiertage (Bundesland) sowie behördliche/branchenbezogene Ausnahmen (§ 17 Abs. 2 JArbSchG) müssen durch den Mandanten im Arbeitszeitkalender gepflegt werden.',
    quelleLabel: 'Gesetze im Internet (BMJ)',
    quelleUrl: 'https://www.gesetze-im-internet.de/',
  },
  {
    id: 'milog-vma',
    titel: 'Mindestlohn-Staffel 2026/2027 & VMA 3-Monats-Frist',
    norm: '§§ 2, 17 MiLoG · 5. MiLoV · § 9 Abs. 4a Satz 6 EStG · BMF 05.12.2025',
    status: 'validiert',
    statusLabel: 'Belegbar & validiert',
    zusammenfassung:
      'Gesetzlicher Mindestlohn DE: 13,90 €/h (2026) bzw. 14,60 €/h (2027), 7-Tage-Aufzeichnungspflicht; Verpflegungsmehraufwand 14 €/28 € inkl. steuerlicher 3-Monats-Frist je Einsatzstelle (Neustart ab ≥ 28 Tagen Unterbrechung).',
    systemBeleg:
      'Automatische 7-Tage-Prüfung, FKS/Zoll-Export, Staffel-Aktualitätscheck (/milog/aktualitaet) sowie Einsatzstellen-Fristrechner (/aussendienst/dreimonatsfrist) mit 28-Tage-Reset.',
    offeneGrenze:
      'Höhere Branchen- oder Tarifmindestlöhne (z. B. Bauhauptgewerbe, Pflege, Elektro) müssen betriebsindividuell je Qualifikation/Mitarbeiter hinterlegt werden.',
    quelleLabel: 'BMAS Mindestlohn-Übersicht',
    quelleUrl: 'https://www.bmas.de/DE/Arbeit/Arbeitsrecht/Mindestlohn/mindestlohn.html',
  },
  {
    id: 'gobd-verfahrensdoku',
    titel: 'GoBD-Unveränderbarkeit & Verfahrensdokumentation',
    norm: 'HGB § 257 · AO §§ 146, 147 · GoBD (Z1/Z2/Z3)',
    status: 'validiert',
    statusLabel: 'Belegbar & validiert',
    zusammenfassung:
      'Nachvollziehbare, unveränderbare Aufzeichnungen ohne spurlose Löschungen (Storno statt Löschen), maschinelle Prüfbarkeit (Z1/Z2/Z3) und aktuelle Verfahrensdokumentation.',
    systemBeleg:
      'SHA-256 Hash-Chain, append-only Änderungs-Historie, Retro-Delta-Ledger, Prüfer-Rolle, GoBD-Z1/Z2/Z3-ZIP sowie 1-Klick-Export der System-Verfahrensdokumentation unter /audit.',
    offeneGrenze:
      'Bei Self-Hosting liegt die 10-jährige revisionssichere Archivierung, Offsite-Sicherung und regelmäßige Restore-Probe in der Verantwortung des Betreibers.',
    quelleLabel: 'BMF GoBD-Informationen',
    quelleUrl:
      'https://www.bundesfinanzministerium.de/Web/DE/Themen/Steuern/Weitere_Steuerthemen/Betriebspruefung/GoBD/gobd.html',
  },
  {
    id: 'datev-eau-sokabau',
    titel: 'DATEV-Zertifizierung, eAU-Abruf & SOKA-BAU-Direktmeldung',
    norm: 'DATEV hr:files · § 5 EFZG / eAU · BRTV / SOKA-BAU',
    status: 'im_ausbau',
    statusLabel: 'Technische Basis da — Zertifizierung offen',
    zusammenfassung:
      'Lokale Generatoren für DATEV LODAS/LuG, DACH-CSV sowie erste Baulohn-/Winterbau-Rechenkerne existieren, sind aber noch nicht durch DATEV/Krankenkassen/SOKA-BAU produktiv zertifiziert.',
    systemBeleg:
      'CSV-/ASCII-Exporte und Mock-geprüfter `hr:files`-Client im Backend vorhanden; keine vorgetäuschte Live-Anbindung.',
    offeneGrenze:
      'Formales DATEV-Marktplatz-Testat, elektronischer Krankenkassen-Rückkanal (eAU) und produktive SOKA-BAU-Übermittlung stehen auf der Wave-8-Roadmap.',
    quelleLabel: 'GitHub Roadmap & Beitragen',
    quelleUrl: OPEN_SOURCE_CONTRIBUTION_URL,
  },
  {
    id: 'betrvg-tarif-at-ch',
    titel: 'Mitbestimmung (BetrVG § 87) & AT/CH-Tarifbesonderheiten',
    norm: '§ 87 Abs. 1 Nr. 6 BetrVG · ARG/GAV (CH) · AZG/BUAK (AT)',
    status: 'offen',
    statusLabel: 'Betrieblich / rechtlich zu klären',
    zusammenfassung:
      'Die Einführung technischer Überwachungs-/Erfassungssysteme unterliegt bei bestehendem Betriebsrat der Mitbestimmung; in der Schweiz variieren Feiertage und GAV kantonal.',
    systemBeleg:
      'Kein Art.-9-Biometrie-Zwang (nur PIN/QR am Kiosk), GPS ausschließlich punktuell beim Stempeln, DSGVO-maskierter Zweitmonitor, exportierbare Systembeschreibung unter /audit.',
    offeneGrenze:
      'TimeStamps ersetzt keine individuelle Betriebsvereinbarung und keine Arbeitsrechts- oder Steuerberatung; für CH-Kantone/BUAK ist manuelle Pflege bzw. Community-Ausbau nötig.',
    quelleLabel: 'Open-Source-Beitrag einreichen',
    quelleUrl: OPEN_SOURCE_CONTRIBUTION_URL,
  },
];

export const OFFICIAL_PRIMARY_SOURCES: OfficialSourceLink[] = [
  {
    label: 'BMAS — FAQ Arbeitszeiterfassung',
    url: 'https://www.bmas.de/DE/Arbeit/Arbeitsrecht/Arbeitnehmerrechte/Arbeitszeitschutz/Fragen-und-Antworten/faq-arbeitszeiterfassung.html',
    hinweis: 'Offizielle Einordnung zu EuGH C-55/18, BAG 1 ABR 22/21 & Papier-/Digitalform',
  },
  {
    label: 'Bundesarbeitsgericht (Entscheidungen)',
    url: 'https://www.bundesarbeitsgericht.de/entscheidungen/',
    hinweis: 'Volltexte zu 1 ABR 22/21 (Erfassungspflicht) & 5 AZR 51/24 (Pausenabzug)',
  },
  {
    label: 'EUR-Lex — Richtlinie 2003/88/EG',
    url: 'https://eur-lex.europa.eu/legal-content/DE/TXT/?uri=CELEX:32003L0088',
    hinweis: 'EU-Arbeitszeitrichtlinie (Ruhezeiten, Pausen, Wochenhöchstarbeitszeit)',
  },
  {
    label: 'BMAS — Gesetzlicher Mindestlohn',
    url: 'https://www.bmas.de/DE/Arbeit/Arbeitsrecht/Mindestlohn/mindestlohn.html',
    hinweis: 'Aktuelle MiLoG-Sätze (2026: 13,90 € / 2027: 14,60 €) & Aufzeichnungspflichten',
  },
  {
    label: 'BMF — Reisekosten / VMA & GoBD',
    url: 'https://www.bundesfinanzministerium.de/Web/DE/Themen/Steuern/Steuerarten/Lohnsteuer/BMF_Schreiben_Allgemeines/bmf_schreiben_allgemeines.html',
    hinweis: 'Amtliche BMF-Schreiben zu Verpflegungspauschalen (Inland/Ausland) & GoBD',
  },
  {
    label: 'Gesetze im Internet (BMJ)',
    url: 'https://www.gesetze-im-internet.de/',
    hinweis: 'Aktuelle Gesetzestexte: ArbZG, ArbSchG, JArbSchG, MuSchG, MiLoG, BetrVG, AO',
  },
];
