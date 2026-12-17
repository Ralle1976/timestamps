/**
 * Clientseitige Vorlagen-Fallbacks & Sperrvermerk-Vorschau-Logik für
 * Handwerker-Checklisten (synchron zu backend/app/services/pruefprotokoll_vorlagen.py).
 */
import type {
  FeldDefinition,
  FreigabeStatus,
  PruefprotokollVorlage,
  PunktAntwortInput,
} from '../../services/pruefprotokollService';

export const STANDARD_PRUEFPROTOKOLL_VORLAGEN: PruefprotokollVorlage[] = [
  {
    schluessel: 'geruest_trbs_2121',
    titel: 'Gerüstbau-Prüfung & Freigabe (TRBS 2121 Teil 1)',
    untertitel: 'Ersteller-Freigabe nach Fertigstellung & arbeitstägliche Nutzer-Sichtprüfung',
    rechtsgrundlage: 'BetrSichV § 14, TRBS 2121 Teil 1, DIN EN 12811',
    kategorie: 'arbeitssicherheit',
    version: '1.0.0',
    pruefintervall_hinweis:
      'Ersteller-Freigabe vor erstmaliger Verwendung sowie nach Änderungen/Sturm; tägliche Sichtprüfung vor jedem Arbeitsbeginn.',
    sperrvermerk_hinweis:
      'GERÜST GESPERRT — Betreten verboten! Verbotsschild am Zugang anbringen und erst nach Mängelbeseitigung durch befähigte Person freigeben.',
    pflichtfelder: [
      {
        feld_id: 'pruef_modus',
        label: 'Prüfungsart',
        feld_typ: 'select',
        pflicht: true,
        optionen: ['ersteller_freigabe', 'taegliche_sichtpruefung'],
        hilfetext: 'Ersteller-Freigabe (befähigte Person) vs. tägliche Nutzer-Sichtprüfung',
        bedingt_pflicht_wenn: {},
      },
      {
        feld_id: 'standort_abschnitt',
        label: 'Bauabschnitt / Gerüstlage',
        feld_typ: 'text',
        pflicht: true,
        optionen: [],
        platzhalter: 'z. B. Nordfassade Achse A-D, Feld 1-8',
        bedingt_pflicht_wenn: {},
      },
      {
        feld_id: 'geruest_art_klasse',
        label: 'Gerüstart & Lastklasse',
        feld_typ: 'select',
        pflicht: true,
        optionen: [
          'Lastklasse 1 (0,75 kN/m²)',
          'Lastklasse 2 (1,50 kN/m²)',
          'Lastklasse 3 (2,00 kN/m²)',
          'Lastklasse 4 (3,00 kN/m²)',
          'Lastklasse 5 (4,50 kN/m²)',
          'Lastklasse 6 (6,00 kN/m²)',
          'Schutzgerüst / Fanggerüst',
        ],
        bedingt_pflicht_wenn: {},
      },
      {
        feld_id: 'pruefer_name',
        label: 'Name des Prüfers',
        feld_typ: 'text',
        pflicht: true,
        optionen: [],
        bedingt_pflicht_wenn: {},
      },
      {
        feld_id: 'pruef_datum',
        label: 'Prüfdatum',
        feld_typ: 'date',
        pflicht: true,
        optionen: [],
        bedingt_pflicht_wenn: {},
      },
      {
        feld_id: 'befaehigte_person_nachweis',
        label: 'Nachweis befähigte Person (Ersteller)',
        feld_typ: 'text',
        pflicht: false,
        optionen: [],
        hilfetext: 'Pflicht bei Ersteller-Freigabe nach BetrSichV § 14 Abs. 1',
        bedingt_pflicht_wenn: { pruef_modus: 'ersteller_freigabe' },
      },
      {
        feld_id: 'geruest_ersteller_firma',
        label: 'Gerüstersteller (Fachbetrieb)',
        feld_typ: 'text',
        pflicht: false,
        optionen: [],
        bedingt_pflicht_wenn: { pruef_modus: 'ersteller_freigabe' },
      },
    ],
    pruefpunkte: [
      {
        punkt_id: 'trbs_01_untergrund',
        nummer: 1,
        abschnitt: 'Standsicherheit',
        titel: 'Untergrund, Fußplatten & Gewindespindeln',
        beschreibung: 'Tragfähiger Untergrund, lastverteilende Unterlagen, max. Spindelauszug eingehalten.',
        norm_referenz: 'TRBS 2121-1 Nr. 4.2 / DIN EN 12811',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'trbs_02_konstruktion',
        nummer: 2,
        abschnitt: 'Standsicherheit',
        titel: 'Gerüstkonstruktion, Ständer & Kupplungen',
        beschreibung: 'Bauteile unbeschädigt, kraftschlüssige Verbindungen und Fallstecker gesichert.',
        norm_referenz: 'DIN EN 12811-1',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'trbs_03_verankerung',
        nummer: 3,
        abschnitt: 'Standsicherheit',
        titel: 'Verankerung am Bauwerk & Ankerraster',
        beschreibung: 'Verankerungen nach Regelausführung/Aufbauanleitung vollständig und fest.',
        norm_referenz: 'TRBS 2121-1 Nr. 4.2',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'trbs_04_aussteifung',
        nummer: 4,
        abschnitt: 'Standsicherheit',
        titel: 'Aussteifung, Diagonalen & Horizontalverbände',
        beschreibung: 'Planmäßige Vertikal- und Horizontaldiagonalen vorhanden und unversehrt.',
        norm_referenz: 'DIN EN 12811-1',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'trbs_05_belaege',
        nummer: 5,
        abschnitt: 'Arbeitsfläche',
        titel: 'Gerüstbeläge lückenlos & gegen Abheben gesichert',
        beschreibung: 'Vollständiger Belag ohne Stolperstellen, Abhebesicherungen eingerastet.',
        norm_referenz: 'TRBS 2121-1 Nr. 4.2',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'trbs_06_seitenschutz',
        nummer: 6,
        abschnitt: 'Absturzsicherung',
        titel: 'Dreiteiliger Seitenschutz (Geländer, Zwischenholm, Bordbrett)',
        beschreibung: 'Umlaufender Seitenschutz inkl. Stirnseiten bei Absturzhöhe > 2,0 m vollständig.',
        norm_referenz: 'ASR A2.1 / TRBS 2121-1',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'trbs_07_zugaenge',
        nummer: 7,
        abschnitt: 'Zugänge',
        titel: 'Zugänge, Treppentürme / Leitergänge & Durchstiegsluken',
        beschreibung: 'Sichere Innenaufstiege oder Treppen, Durchstiegsklappen geschlossen.',
        norm_referenz: 'TRBS 2121-1 / TRBS 2121-2',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'trbs_08_wandabstand',
        nummer: 8,
        abschnitt: 'Absturzsicherung',
        titel: 'Wandabstand (<= 0,30 m) bzw. Innenseitenschutz',
        beschreibung: 'Abstand zur Fassade <= 0,30 m oder vollständiger Innenseitenschutz montiert.',
        norm_referenz: 'TRBS 2121-1 / DGUV V 38',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'trbs_09_tragfaehigkeit',
        nummer: 9,
        abschnitt: 'Betrieb',
        titel: 'Tragfähigkeit, Lastklasse-Beschilderung & keine Überlastung',
        beschreibung: 'Lastklasse angegeben, keine unzulässige Materiallagerung auf Gerüstfeldern.',
        norm_referenz: 'BetrSichV § 14',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'trbs_10_elektro_erdung',
        nummer: 10,
        abschnitt: 'Umgebung',
        titel: 'Schutzabstand zu Freileitungen & Gerüsterdung',
        beschreibung: 'Sicherheitsabstand zu elektrischen Anlagen eingehalten, Blitzschutz/Erdung geprüft.',
        norm_referenz: 'DIN VDE 0105-100 / DGUV V 3',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'trbs_11_witterung_verkehr',
        nummer: 11,
        abschnitt: 'Umgebung',
        titel: 'Witterungseinflüsse & Verkehrssicherung (Fußgängerschutz)',
        beschreibung: 'Keine Eis-/Schneeglätte, Schutznetze/Warnmarkierungen im Verkehrsraum intakt.',
        norm_referenz: 'TRBS 2121-1 / RSA 21',
        kritisch_sperrvermerk: false,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'trbs_12_freigabe_kennzeichnung',
        nummer: 12,
        abschnitt: 'Freigabe',
        titel: 'Gerüstfreigabeschein am Zugang & keine unbefugte Änderung',
        beschreibung: 'Sichtbare Freigabeplakette (grün) angebracht, keine eigenmächtigen Umbauten.',
        norm_referenz: 'TRBS 2121-1 Nr. 4.1',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
    ],
    signatur_anforderungen: [
      { rolle_id: 'pruefer', label: 'Prüfer / Befähigte Person', pflicht: true },
      { rolle_id: 'bauleitung_nutzer', label: 'Aufsichtführender / Nutzer-Koordinator', pflicht: false },
    ],
  },
  {
    schluessel: 'brandschutz_baustelle',
    titel: 'Baustellen-Brandschutz & Heißarbeiten',
    untertitel: 'Vorbeugender Brandschutz, Fluchtwege & Schweiß-/Heißarbeitserlaubnis',
    rechtsgrundlage: 'ArbStättV, ASR A2.2, DGUV Information 205-001, VdS 2008',
    kategorie: 'brandschutz',
    version: '1.0.0',
    pruefintervall_hinweis: 'Vor Aufnahme feuergefährlicher Arbeiten sowie wöchentliche Baustellenbegehung.',
    sperrvermerk_hinweis:
      'BRANDSCHUTZ-SPERRE — Heißarbeiten und feuergefährliche Tätigkeiten sofort einstellen und Bereich räumen!',
    pflichtfelder: [
      {
        feld_id: 'arbeitsbereich',
        label: 'Arbeitsbereich / Geschoss',
        feld_typ: 'text',
        pflicht: true,
        optionen: [],
        bedingt_pflicht_wenn: {},
      },
      {
        feld_id: 'pruefer_name',
        label: 'Verantwortlicher Prüfer',
        feld_typ: 'text',
        pflicht: true,
        optionen: [],
        bedingt_pflicht_wenn: {},
      },
      {
        feld_id: 'pruef_datum',
        label: 'Prüfdatum',
        feld_typ: 'date',
        pflicht: true,
        optionen: [],
        bedingt_pflicht_wenn: {},
      },
      {
        feld_id: 'heissarbeiten_durchgefuehrt',
        label: 'Feuergefährliche Arbeiten (Schweißen/Trennen/Flämmen)?',
        feld_typ: 'boolean',
        pflicht: true,
        optionen: [],
        bedingt_pflicht_wenn: {},
      },
      {
        feld_id: 'heissarbeit_erlaubnisschein_nr',
        label: 'Heißarbeitserlaubnisschein-Nr.',
        feld_typ: 'text',
        pflicht: false,
        optionen: [],
        bedingt_pflicht_wenn: { heissarbeiten_durchgefuehrt: true },
      },
      {
        feld_id: 'brandwache_name',
        label: 'Name der eingeteilten Brandwache',
        feld_typ: 'text',
        pflicht: false,
        optionen: [],
        bedingt_pflicht_wenn: { heissarbeiten_durchgefuehrt: true },
      },
      {
        feld_id: 'brandwache_nachkontrolle_min',
        label: 'Nachkontrolle / Brandwache nach Abschluss (Minuten)',
        feld_typ: 'number',
        pflicht: false,
        optionen: [],
        bedingt_pflicht_wenn: { heissarbeiten_durchgefuehrt: true },
      },
    ],
    pruefpunkte: [
      {
        punkt_id: 'bs_01_fluchtwege',
        nummer: 1,
        abschnitt: 'Rettungswege',
        titel: 'Flucht- und Rettungswege frei & gekennzeichnet',
        beschreibung: 'Treppenhäuser, Ausgänge und Zufahrten für Feuerwehr unverstellt.',
        norm_referenz: 'ArbStättV / ASR A2.3',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'bs_02_loeschmittel',
        nummer: 2,
        abschnitt: 'Löscheinrichtungen',
        titel: 'Feuerlöscher geprüft, sichtbar & griffbereit',
        beschreibung: 'Mindestens PG6/Schaumlöscher mit gültiger Prüfplakette (<= 2 Jahre) direkt vor Ort.',
        norm_referenz: 'ASR A2.2',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'bs_03_gefahrstoffe',
        nummer: 3,
        abschnitt: 'Lagerung',
        titel: 'Brennbare Baustoffe & Druckgasflaschen gesichert',
        beschreibung: 'Stehende Lagerung mit Ventilschutzkappe, Mindestabstand zu Zündquellen.',
        norm_referenz: 'TRGS 510',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'bs_04_erlaubnisschein',
        nummer: 4,
        abschnitt: 'Heißarbeiten',
        titel: 'Schriftliche Schweiß-/Heißarbeitserlaubnis liegt vor',
        beschreibung: 'Freigabe durch Bauleitung/Brandschutzbeauftragten vor Arbeitsbeginn erteilt.',
        norm_referenz: 'VdS 2008 / DGUV Inf. 205-001',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'bs_05_umgebung_10m',
        nummer: 5,
        abschnitt: 'Heißarbeiten',
        titel: 'Umfeld (>= 10 m) geräumt & Durchbrüche abgedichtet',
        beschreibung: 'Brennbare Materialien entfernt oder nicht brennbar abgedeckt, Fugen verschlossen.',
        norm_referenz: 'VdS 2008',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'bs_06_brandwache_aktiv',
        nummer: 6,
        abschnitt: 'Brandwache',
        titel: 'Brandwache während der Heißarbeiten ständig vor Ort',
        beschreibung: 'Eingewiesene Person beobachtet Funkenflug mit einsatzbereitem Löschmittel.',
        norm_referenz: 'DGUV Inf. 205-001',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'bs_07_nachkontrolle',
        nummer: 7,
        abschnitt: 'Brandwache',
        titel: 'Nachkontrolle auf Glimmnester nach Abschluss gesichert',
        beschreibung: 'Kontrollgänge über 1–2 Stunden nach Arbeitsende festgelegt und dokumentiert.',
        norm_referenz: 'VdS 2008',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'bs_08_alarmierung',
        nummer: 8,
        abschnitt: 'Organisation',
        titel: 'Notruf 112, Brandmeldeweg & Sammelplatz ausgehängt',
        beschreibung: 'Alle eingesetzten Mitarbeiter sind über Alarmierung und Sammelplatz unterwiesen.',
        norm_referenz: 'DGUV Vorschrift 1',
        kritisch_sperrvermerk: false,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
    ],
    signatur_anforderungen: [
      { rolle_id: 'pruefer', label: 'Bauleitung / Prüfer', pflicht: true },
      { rolle_id: 'brandwache', label: 'Ausführender / Brandwache', pflicht: false },
    ],
  },
  {
    schluessel: 'abnahme_bgb_vob',
    titel: 'Bau- & Werkabnahmeprotokoll (BGB / VOB)',
    untertitel: 'Förmliche Abnahme, Teilabnahme, Mängel-/Vorbehaltsfeststellung & E-Signatur',
    rechtsgrundlage: 'BGB §§ 640, 650g, VOB/B § 12',
    kategorie: 'abnahme',
    version: '1.0.0',
    pruefintervall_hinweis: 'Bei Fertigstellung der vertraglichen Bauleistung oder von Teilabschnitten.',
    sperrvermerk_hinweis:
      'ABNAHME VERWEIGERT / GESPERRT — Wesentliche Mängel stehen der Abnahmewirkung entgegen; Nachabnahme erforderlich.',
    pflichtfelder: [
      { feld_id: 'auftraggeber_name', label: 'Auftraggeber (AG)', feld_typ: 'text', pflicht: true, optionen: [], bedingt_pflicht_wenn: {} },
      { feld_id: 'auftragnehmer_name', label: 'Auftragnehmer (AN)', feld_typ: 'text', pflicht: true, optionen: [], bedingt_pflicht_wenn: {} },
      { feld_id: 'bauvorhaben_objekt', label: 'Bauvorhaben / Gewerk', feld_typ: 'text', pflicht: true, optionen: [], bedingt_pflicht_wenn: {} },
      {
        feld_id: 'abnahme_art',
        label: 'Abnahmeart',
        feld_typ: 'select',
        pflicht: true,
        optionen: ['foermlich', 'teilabnahme', 'nach_maengelbeseitigung'],
        bedingt_pflicht_wenn: {},
      },
      {
        feld_id: 'abnahme_ergebnis',
        label: 'Abnahmeergebnis',
        feld_typ: 'select',
        pflicht: true,
        optionen: ['ohne_maengel', 'mit_vorbehalt', 'verweigert'],
        bedingt_pflicht_wenn: {},
      },
      { feld_id: 'abnahme_datum', label: 'Abnahmedatum', feld_typ: 'date', pflicht: true, optionen: [], bedingt_pflicht_wenn: {} },
      {
        feld_id: 'maengelbeseitigung_frist',
        label: 'Frist zur Mängelbeseitigung',
        feld_typ: 'date',
        pflicht: false,
        optionen: [],
        bedingt_pflicht_wenn: { abnahme_ergebnis: 'mit_vorbehalt' },
      },
    ],
    pruefpunkte: [
      {
        punkt_id: 'abn_01_leistungsumfang',
        nummer: 1,
        abschnitt: 'Leistung',
        titel: 'Vertraglicher Leistungsumfang gemäß LV/Angebot vollständig',
        beschreibung: 'Alle vereinbarten Haupt- und Nebenleistungen sind fertiggestellt.',
        norm_referenz: 'BGB § 640 / VOB/B § 12',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'abn_02_ausfuehrungsqualitaet',
        nummer: 2,
        abschnitt: 'Qualität',
        titel: 'Anerkannte Regeln der Technik & Sichtprüfung',
        beschreibung: 'Fachgerechte Ausführung ohne wesentliche optische oder konstruktive Mängel.',
        norm_referenz: 'VOB/B § 13',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'abn_03_funktion',
        nummer: 3,
        abschnitt: 'Funktion',
        titel: 'Funktions-, Dichtheits- und Inbetriebnahmeprüfung',
        beschreibung: 'Technische Anlagen/Bauteile unter Betriebsbedingungen erfolgreich getestet.',
        norm_referenz: 'VOB/B § 12 Abs. 4',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'abn_04_unterlagen',
        nummer: 4,
        abschnitt: 'Dokumentation',
        titel: 'Revisionsunterlagen, Messprotokolle & Einweisung übergeben',
        beschreibung: 'Bedienungsanleitungen, Fachunternehmererklärungen und Wartungshinweise liegen vor.',
        norm_referenz: 'VOB/B § 13',
        kritisch_sperrvermerk: false,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'abn_05_aufmass',
        nummer: 5,
        abschnitt: 'Abrechnung',
        titel: 'Aufmaß, Stunden- & Nachtragsabgleich dokumentiert',
        beschreibung: 'Gemeinsames Aufmaß bzw. freigegebene Regieberichte liegen vor.',
        norm_referenz: 'VOB/B § 14',
        kritisch_sperrvermerk: false,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'abn_06_maengelerfassung',
        nummer: 6,
        abschnitt: 'Mängel & Vorbehalt',
        titel: 'Festgestellte Restmängel inkl. Beseitigungsfrist aufgenommen',
        beschreibung: 'Bekannte Mängel mit Nachbesserungsfrist vorbehalten (§ 640 Abs. 3 BGB).',
        norm_referenz: 'BGB § 640 Abs. 3',
        kritisch_sperrvermerk: false,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'abn_07_vorbehalte',
        nummer: 7,
        abschnitt: 'Rechtsfolgen',
        titel: 'Vorbehalte (Vertragsstrafe / Gewährleistungsbeginn) geklärt',
        beschreibung: 'Beginn der Verjährungsfrist für Mängelansprüche schriftlich festgehalten.',
        norm_referenz: 'VOB/B § 11 / § 13',
        kritisch_sperrvermerk: false,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'abn_08_uebergabe',
        nummer: 8,
        abschnitt: 'Übergabe',
        titel: 'Objekt-/Schlüsselübergabe & Gefahrübergang bestätigt',
        beschreibung: 'Übergabe an Auftraggeber erfolgt; Schutz- und Obhutspflicht geht über.',
        norm_referenz: 'BGB § 644 / VOB/B § 12 Abs. 6',
        kritisch_sperrvermerk: false,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
    ],
    signatur_anforderungen: [
      { rolle_id: 'auftragnehmer', label: 'Auftragnehmer (AN)', pflicht: true },
      { rolle_id: 'auftraggeber', label: 'Auftraggeber (AG)', pflicht: true },
    ],
  },
  {
    schluessel: 'dguv_v3_pruefung',
    titel: 'DGUV V3 Prüfung elektrischer Betriebsmittel',
    untertitel: 'Erst- & Wiederholungsprüfung ortsveränderlicher Betriebsmittel / Baustrom',
    rechtsgrundlage: 'DGUV Vorschrift 3, DIN VDE 0701-0702, BetrSichV § 14',
    kategorie: 'elektro',
    version: '1.0.0',
    pruefintervall_hinweis: 'Auf Baustellen Richtwert alle 3–6 Monate.',
    sperrvermerk_hinweis:
      'BETRIEBSMITTEL GESPERRT — Sofort außer Betrieb nehmen, Netzstecker sichern/kennzeichnen!',
    pflichtfelder: [
      { feld_id: 'betriebsmittel_bezeichnung', label: 'Betriebsmittel / Typ', feld_typ: 'text', pflicht: true, optionen: [], bedingt_pflicht_wenn: {} },
      { feld_id: 'inventar_nummer', label: 'Inventar-/Seriennummer', feld_typ: 'text', pflicht: true, optionen: [], bedingt_pflicht_wenn: {} },
      { feld_id: 'schutzklasse', label: 'Schutzklasse', feld_typ: 'select', pflicht: true, optionen: ['SK_I', 'SK_II', 'SK_III'], bedingt_pflicht_wenn: {} },
      { feld_id: 'messgeraet_typ', label: 'Messgerät & Kalibrier-Nr.', feld_typ: 'text', pflicht: true, optionen: [], bedingt_pflicht_wenn: {} },
      { feld_id: 'pruefer_elektrofachkraft', label: 'Verantwortliche Elektrofachkraft', feld_typ: 'text', pflicht: true, optionen: [], bedingt_pflicht_wenn: {} },
      { feld_id: 'pruef_datum', label: 'Prüfdatum', feld_typ: 'date', pflicht: true, optionen: [], bedingt_pflicht_wenn: {} },
      { feld_id: 'naechste_pruefung_datum', label: 'Nächste Prüfung fällig am', feld_typ: 'date', pflicht: true, optionen: [], bedingt_pflicht_wenn: {} },
    ],
    pruefpunkte: [
      {
        punkt_id: 'v3_01_sichtpruefung',
        nummer: 1,
        abschnitt: 'Sichtprüfung',
        titel: 'Gehäuse, Zuleitung, Knickschutz & Stecker unbeschädigt',
        beschreibung: 'Keine Risse, gequetschten Leitungen, losen Zugentlastungen oder Verschmorungen.',
        norm_referenz: 'DIN VDE 0701-0702 Abs. 5.1',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'v3_02_schutzleiter',
        nummer: 2,
        abschnitt: 'Messung',
        titel: 'Schutzleiterwiderstand R_PE <= 0,3 Ohm (SK I)',
        beschreibung: 'Durchgängigkeit inkl. Leitungsbewegung geprüft.',
        norm_referenz: 'DIN VDE 0701-0702 Abs. 5.2',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'v3_03_isolation',
        nummer: 3,
        abschnitt: 'Messung',
        titel: 'Isolationswiderstand R_ISO im Normbereich',
        beschreibung: '>= 1,0 MOhm (SK I) bzw. >= 2,0 MOhm (SK II).',
        norm_referenz: 'DIN VDE 0701-0702 Abs. 5.3',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'v3_04_ableitstrom',
        nummer: 4,
        abschnitt: 'Messung',
        titel: 'Schutzleiter-/Berührungsstrom innerhalb Grenzwert',
        beschreibung: 'Differenzstrom-/Ersatzableitstrommessung unauffällig.',
        norm_referenz: 'DIN VDE 0701-0702 Abs. 5.4',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'v3_05_funktion_rcd',
        nummer: 5,
        abschnitt: 'Funktion',
        titel: 'Funktionsprüfung & RCD/FI-Auslösung (falls vorhanden)',
        beschreibung: 'Schalter, Not-Aus und FI-Schutzschalter lösen normgerecht aus.',
        norm_referenz: 'DIN VDE 0100-600 / DGUV V 3',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'v3_06_plakette',
        nummer: 6,
        abschnitt: 'Kennzeichnung',
        titel: 'Prüfplakette angebracht & nächste Prüffrist vermerkt',
        beschreibung: 'Lesbare Plakette mit nächstem Prüftermin dauerhaft befestigt.',
        norm_referenz: 'DGUV V 3 § 5',
        kritisch_sperrvermerk: false,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
      {
        punkt_id: 'v3_07_einsatz_baustelle',
        nummer: 7,
        abschnitt: 'Baustelleneignung',
        titel: 'Baustelleneignung (IP44/IP54, H07RN-F Gummischlauchleitung)',
        beschreibung: 'Geeignete Schutzart und schwere Gummischlauchleitung für Baustelleneinsatz.',
        norm_referenz: 'DGUV Information 203-006',
        kritisch_sperrvermerk: true,
        pflicht_notiz_bei_mangel: true,
        erlaubte_status: ['ok', 'mangel', 'nicht_zutreffend'],
      },
    ],
    signatur_anforderungen: [
      { rolle_id: 'elektrofachkraft', label: 'Prüfende Elektrofachkraft', pflicht: true },
    ],
  },
];

export function isFeldPflicht(
  feld: FeldDefinition,
  metadaten: Record<string, unknown>
): boolean {
  if (feld.pflicht) return true;
  const entries = Object.entries(feld.bedingt_pflicht_wenn || {});
  if (entries.length === 0) return false;
  return entries.every(([k, v]) => metadaten[k] === v);
}

export interface LokaleVorschauBewertung {
  freigabe_status: FreigabeStatus;
  sperrvermerk_aktiv: boolean;
  sperrvermerk_gruende: string[];
  erfuellte_punkte: number;
  gesamt_punkte: number;
  offene_maengel_anzahl: number;
}

export function bewerteChecklisteLokal(
  vorlage: PruefprotokollVorlage,
  metadaten: Record<string, unknown>,
  antworten: Record<string, PunktAntwortInput>
): LokaleVorschauBewertung {
  const sperrvermerk_gruende: string[] = [];
  let erfuellte_punkte = 0;
  let offene_maengel_anzahl = 0;

  for (const punkt of vorlage.pruefpunkte) {
    const ant = antworten[punkt.punkt_id];
    if (!ant) continue;
    erfuellte_punkte += 1;
    if (ant.status === 'mangel') {
      offene_maengel_anzahl += 1;
      if (punkt.kritisch_sperrvermerk) {
        sperrvermerk_gruende.push(`#${punkt.nummer} ${punkt.titel} (${punkt.norm_referenz})`);
      }
    }
  }

  if (
    vorlage.schluessel === 'abnahme_bgb_vob' &&
    metadaten.abnahme_ergebnis === 'verweigert'
  ) {
    sperrvermerk_gruende.push(
      'Abnahmeergebnis auf "verweigert" gesetzt (§ 640 BGB / § 12 VOB/B)'
    );
  }

  const fehlendesPflichtfeld = vorlage.pflichtfelder.some((f) => {
    if (!isFeldPflicht(f, metadaten)) return false;
    const val = metadaten[f.feld_id];
    if (f.feld_typ === 'boolean') return typeof val !== 'boolean';
    if (f.feld_typ === 'number') return typeof val !== 'number' || Number.isNaN(val);
    return val === undefined || val === null || String(val).trim() === '';
  });

  const sperrvermerk_aktiv = sperrvermerk_gruende.length > 0;
  let freigabe_status: FreigabeStatus = 'freigegeben';
  if (sperrvermerk_aktiv) {
    freigabe_status = 'gesperrt';
  } else if (erfuellte_punkte < vorlage.pruefpunkte.length || fehlendesPflichtfeld) {
    freigabe_status = 'unvollstaendig';
  } else if (
    offene_maengel_anzahl > 0 ||
    (vorlage.schluessel === 'abnahme_bgb_vob' &&
      metadaten.abnahme_ergebnis === 'mit_vorbehalt')
  ) {
    freigabe_status = 'freigabe_unter_vorbehalt';
  }

  return {
    freigabe_status,
    sperrvermerk_aktiv,
    sperrvermerk_gruende,
    erfuellte_punkte,
    gesamt_punkte: vorlage.pruefpunkte.length,
    offene_maengel_anzahl,
  };
}
