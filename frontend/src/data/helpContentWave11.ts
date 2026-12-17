/**
 * Wave 11 Hilfe-Inhalte: Audit-Forensik & Wunschbericht-Builder.
 * Geschrieben fuer Admins und Pruefer: was die Seite zeigt, wie man sie bedient,
 * wo die Grenzen liegen. Fachbegriffe nur, wo der Pruefer sie braucht.
 */

import { ModuleGuide, FaqItem } from './helpContent';

export const TOOLTIPS_WAVE11 = {
  forensikTimeline: {
    title: 'Forensik-Zeitachse',
    text: 'Zeigt auf einer Zeitachse, was an Zeiten, Stempeln, Stamm- und Lohndaten geändert wurde und wann das erfasst wurde. Auffälligkeiten tragen Form, Farbe und Text: Achteck für Schweregrad hoch, Dreieck für mittel, Kreis für niedrig. Der Filter gilt erst nach „Suchen“. Zeiträume bis 366 Tage, höchstens 200 Ereignisse pro Suche. Nur für Admins und Prüfer.',
  },
  wunschberichtBuilder: {
    title: 'Wunschbericht',
    text: 'Stellen Sie sich eine Auswertung selbst zusammen: Datenquelle (Buchungen oder Stempelungen), Zeitraum bis 366 Tage, Spalten, Filter und Gruppierung. „Berechnen“ zeigt das Ergebnis, die Exporte CSV, Excel und PDF tragen einen Hinweiskopf und den GoBD-Hinweis, dass eine Auswertung kein Beleg ist. Nur für Admins und Prüfer.',
  },
} as const;

export const MODULE_GUIDES_WAVE11: ModuleGuide[] = [
  {
    title: 'Forensik-Zeitachse',
    route: '/audit',
    description:
      'Die Forensik-Zeitachse gehört zu „Audit & Integrität“. Sie zeigt in einem Zeitraum, was an Zeiten, Stempeln, Lohnsätzen, Zeitmodellen, Stammdaten, Konten und Monatsabschlüssen passiert ist, wer es veranlasst hat und wann es erfasst wurde. Auffälligkeiten sind mit Form, Farbe und Text markiert und erklären sich in der Legende. Nur Admins und Prüfer sehen sie.',
    steps: [
      'Öffnen Sie „Audit & Integrität“ und scrollen Sie zur „Forensik-Zeitachse“. Beim Öffnen stehen die letzten 30 Tage in der Liste.',
      'Setzen Sie Zeitraum (höchstens 366 Tage), Mitarbeiter und Ereignistypen. Bei den Ereignistypen heißt nichts gewählt: alle. „Nur Auffälligkeiten“ blendet alles ohne Marker aus.',
      'Klicken Sie auf „Suchen“. Änderungen am Filter greifen erst dann; solange steht darüber „Filter geändert – zum Anwenden erneut suchen.“',
      'Mit „30 Tage zurück“ und „30 Tage vor“ verschieben Sie das Fenster und suchen sofort im neuen Zeitraum.',
      'Die Liste ist nach Erfassungstag gegliedert, neuester Tag zuerst. Jede Karte nennt Ereignis, Beteiligte, Erfassungszeit und Wirksamkeitsdatum.',
      'Auffälligkeiten tragen eine Form: Achteck für Schweregrad hoch, Dreieck für mittel, Kreis für niedrig. Der Text daneben sagt konkret, was auffällt, zum Beispiel „Wirksam ab 28.10.2026, der Monat wurde am 05.11.2026 09:12 festgeschrieben - danach erfasst.“',
      '„Anomalie-Marker und Schwellenwerte“ (unter der Liste) erklärt jede Art und nennt die Schwellen Ihres Mandanten.',
      '„Details und Kennung“ klappt bei einer Karte die Rohwerte auf: zum Beispiel Alt- und Neu-Wert, Grund, Herkunft oder Drift.',
      'Eine Suche zeigt höchstens 200 Ereignisse. Steht der Hinweis „Das Limit von 200 Ereignissen ist erreicht“, ist die Liste unvollständig: verkürzen Sie den Zeitraum oder grenzen Sie Typen und Mitarbeiter ein.',
    ],
  },
  {
    title: 'Wunschbericht',
    route: '/auswertung',
    description:
      'Der Wunschbericht steht unter „Auswertung & Zeitkarten“ im gleichnamigen Tab. Sie wählen Datenquelle, Zeitraum, Spalten, Filter und Gruppierung und bekommen eine Tabelle, die Sie als CSV, Excel oder PDF sichern. Jeder Export trägt einen Hinweiskopf (Mandant, Zeitraum, Ersteller, Auswahl) und den GoBD-Hinweis, dass eine Auswertung kein Beleg ist. Nur Admins und Prüfer sehen ihn.',
    steps: [
      'Öffnen Sie „Auswertung & Zeitkarten“ und wählen Sie den Tab „Wunschbericht“. Es öffnet sich eine sinnvolle Auswertung der letzten 30 Tage über die Buchungen.',
      'Wählen Sie die Datenquelle: „Buchungen“ (Auftragszeiten, Leistung, Kunde) oder „Stempelungen“ (Rohstempel mit Stempelzeit und Herkunft). Was es in der neuen Quelle nicht gibt, wird entfernt; was bleibt, bleibt gewählt.',
      'Setzen Sie den Zeitraum (höchstens 366 Kalendertage, daneben steht die Anzahl der Tage) oder verschieben Sie ihn mit „30 Tage zurück“ und „30 Tage vor“.',
      'Wählen Sie Spalten, indem Sie die Chips an- oder abwählen. Chips mit Σ sind Zusammenfassungen (Anzahl, Summe, Durchschnitt, Mindest- und Höchstwert, erster und letzter Zeitpunkt).',
      'Mit „Gruppieren nach“ fassen Sie gleiche Werte zu einer Zeile zusammen, zum Beispiel die Stunden je Mitarbeiter. Die Gruppierungsspalten stehen dann automatisch im Bericht, einfache Spalten sind gesperrt und Sie wählen zusätzlich Zusammenfassungen (Σ). Bis zu 6 Gruppierungsstufen sind möglich, die Reihenfolge Ihrer Wahl zählt.',
      'Filter grenzen die Zeilen ein: „Filter hinzufügen“, dann Spalte, Operator und Wert wählen. Der Operator passt zur Spalte, bei Ja/Nein-Spalten wählen Sie den Wert aus. „ist eines von“ nimmt mehrere Werte mit Komma getrennt, „zwischen“ braucht zwei Grenzen.',
      'Klicken Sie auf „Berechnen“. Solange die Auswahl nicht trägt (keine Spalte, fehlender Zeitraum, Filter ohne Wert), steht der Grund darunter und die Taste bleibt gesperrt.',
      'Die Tabelle zeigt die ersten 200 Zeilen; weitere stehen vollständig im Export. Mehr als 5.000 Zeilen lehnt der Bericht ab: dann Zeitraum verkürzen oder gruppieren.',
      'Exportieren Sie mit „CSV“, „Excel“ oder „PDF“. Es wird immer das Ergebnis exportiert, das gerade zu sehen ist. Nach einer Änderung der Auswahl erst neu berechnen, der Hinweis darüber erinnert daran.',
    ],
  },
];

export const FAQ_ITEMS_WAVE11: FaqItem[] = [
  {
    question: 'Was ist der Unterschied zwischen der Audit-Suche und der Forensik-Zeitachse?',
    answer:
      'Die Audit-Suche durchsucht das unveränderliche Audit-Log nach Änderungen an Objekten: Wer hat was wann geändert? Die Forensik-Zeitachse stellt dem gegenüber die Abläufe im Betrieb: Stempel, Stornos, Korrekturanträge und ihre Entscheidungen, Lohnsatz- und Zeitmodell-Änderungen, Vier-Augen-Freigaben, Kontobewegungen und Monatsabschlüsse, jeweils mit Erfassungszeit und Wirksamkeitsdatum. Sie markiert Muster, die ein Prüfer nachsehen sollte. Beide sind nur zum Lesen und nur für Admins und Prüfer.',
  },
  {
    question: 'Was bedeutet „Nach Festschreibung“ mit Schweregrad hoch?',
    answer:
      'Das Ereignis wirkt für einen Monat, der schon festgeschrieben war, als es erfasst wurde, zum Beispiel eine Korrektur vom 28. Oktober, eingetragen am 12. Dezember. Der Marker sagt das mit Daten: „Wirksam ab 28.10.2026, der Monat wurde am 05.11.2026 09:12 festgeschrieben - danach erfasst.“ Das ist ein Hinweis, kein Beweis: Es gibt gute Gründe für eine späte Korrektur, sie gehört aber begründet und nachvollziehbar in die Akte.',
  },
  {
    question: 'Warum sind manche Auffälligkeiten nur „niedrig“, zum Beispiel ein Nachtstempel?',
    answer:
      'Ein Stempel zwischen 23 und 4 Uhr kann einer Nachtschicht gehören und ist völlig in Ordnung. Er wird nur zur Information markiert. Die Stufen bedeuten: hoch = zeitlich eigentlich nicht mehr möglich, nachsehen; mittel = auffälliges Muster, prüfen; niedrig = zur Information. Die Form zeigt die Stufe auch ohne Farbunterschied.',
  },
  {
    question: 'Die Forensik zeigt nicht alles, was ich erwarte. Woran liegt das?',
    answer:
      'Eine Suche zeigt höchstens 200 Ereignisse. Steht darüber „Das Limit von 200 Ereignissen ist erreicht“, waren es mehr: Änderungen, Anträge und Entscheidungen werden bevorzugt gezeigt, Stempel füllen die restlichen Plätze. Verkürzen Sie den Zeitraum oder wählen Sie Ereignistypen und Mitarbeiter. Prüfen Sie auch den Filter: Änderungen greifen erst nach „Suchen“.',
  },
  {
    question: 'Kann ich im Wunschbericht eigene SQL-Befehle eingeben?',
    answer:
      'Nein. Sie wählen aus einem festen Katalog an Spalten und Operatoren; alles andere lehnt die Schnittstelle ab. Die Werte Ihrer Filter werden als Parameter übergeben, nie als Teil der Abfrage. Jede Auswertung gilt automatisch nur für Ihren eigenen Mandanten.',
  },
  {
    question: 'Warum sind im Wunschbericht höchstens 366 Tage erlaubt?',
    answer:
      'Die Grenze hält Abfragen und Exporte in brauchbarer Größe. Für längere Zeiträume rechnen Sie mehrere Berichte. Ein einzelner Bericht hat höchstens 5.000 Zeilen; darüber erhalten Sie eine Meldung und verkürzen den Zeitraum oder gruppieren.',
  },
  {
    question: 'Was steht im Hinweiskopf eines Wunschbericht-Exports?',
    answer:
      'Erste Zeile: „TimeStamps Wunschbericht - Auswertung, kein Beleg“. Danach Mandant, Zeitraum, Erstellungszeitpunkt mit Ersteller, Quelle mit Spalten, Gruppierung, Filter und Zeilenanzahl. Die Fußnote lautet: „GoBD-Hinweis: Auswertung ohne Belegcharakter. Maßgeblich sind die gespeicherten Buchungen samt Änderungshistorie und Audit-Log; Prüfung und Freigabe bleiben unabhängig von diesem Bericht.“',
  },
  {
    question: 'Ich habe nach dem Berechnen eine Spalte geändert. Was wird exportiert?',
    answer:
      'Es wird immer die Tabelle exportiert, die Sie gerade sehen, also der Stand der letzten Berechnung. Nach einer Änderung steht darüber „Die Auswahl hat sich seit der letzten Berechnung geändert“. Klicken Sie erneut auf „Berechnen“, bevor Sie den Export für die neue Auswahl nutzen.',
  },
];
