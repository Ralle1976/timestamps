/**
 * Planer 2.0 (Planungstafel, Kapazität & Serien): Hilfe-Teile für /hilfe.
 * Eingebunden in helpContent.ts; hier stehen nur die Inhalte dieses Teils.
 */
import type { ModuleGuide } from './helpContent';

export const MODULE_GUIDES_PLANER2: ModuleGuide[] = [
  {
    title: 'SOLL-Ressourcenplaner (Planungstafel)',
    route: '/planer',
    description: 'Vorausplanung von Einsätzen (SOLL) — getrennt vom IST-Kalender. Eine Tafel für Woche, 2 Wochen, Monat und Quartal: Aufträge per Klick oder Drag & Drop auf Mitarbeiter, Kolonnen, Fahrzeuge und Maschinen. Oben liegen die Schnellaktionen und der Leitfaden „So funktioniert Planer 2.0“.',
    steps: [
      'Orientierung: Der Leitfaden „So funktioniert Planer 2.0 — Alle Funktionen & Ablauf“ zeigt vier Bedien-Schritte und was Wochen-, Monats-, Quartals-, Auftrags-, Serien-, Phasen- und Ersatzplanung leisten — mit Sprung-Knopf direkt dorthin. Er bleibt zugeklappt, bis Sie ihn wieder öffnen.',
      'Zeithorizont: „Woche“, „2 Wochen“, „Monat“ oder „Quartal“ in der Leiste oben — mit Kalenderwochen, Wochenenden und Feiertagen. Die Pfeile blättern weiter, „Heute anzeigen“ springt zurück.',
      'Auftrag zuweisen: Im Auftrags-Dock „Zuweisen“ anklicken, dann Zellen in der Tafel anmalen oder Zeilen über den Haken vorne dazunehmen. Von/Bis, Wochentage und Schicht stehen in der Aktionsleiste. Alternativ Auftrag oder Einsatz per Drag & Drop auf eine Zelle, Kolonne, Fahrzeug oder Maschine ziehen.',
      'Serientermin: „+ Einsatz / Serientermin“ plant viele Tage auf einmal — Von/Bis, Wochentage, Ausnahmetage und Feiertagsregel (auslassen, nächster Werktag, trotzdem planen).',
      'Projektphase: „+ Projektphase planen“ legt Start, Ende und Ressourcen fest (Kolonnen sind vorbelegt), optional mit Meilenstein. Der Phasenname steht als Notiz an jedem Einsatz, der Meilensteintag trägt eine Fahne.',
      'Konflikte: Die Aktionsleiste prüft vor dem Speichern live — Urlaub/Krank, Doppelbelegung, Überlappung, fehlende Qualifikation, Wegezeit und Ruhezeit. Harte Konflikte blockieren das Bestätigen; gelbe Hinweise lassen sich bestätigen.',
      'Wegezeit: Zwischen zwei Aufträgen bleiben mindestens 30 Minuten. Haben beide Aufträge einen Standort, rechnet der Server die Fahrzeit dazu (Luftlinie, standardmäßig 45 km/h) und markiert zu knappe Lücken in der Tafel mit einem gelben Dreieck. Die Vorschau kennt nur den Mindestabstand — die Fahrzeit erscheint nach dem Speichern als Hinweis.',
      'Krank und Urlaub: Eine nur angezeigte Krankmeldung blockiert den Tag wie eine genehmigte Abwesenheit — anlegen und verschieben endet mit einer Meldung, absagen bleibt möglich. Der Statusfilter kennt geplant, bestätigt und abgesagt; Abwesenheiten zeigt die Team-Zeitachse.',
      'Woche kopieren: „Woche kopieren“ in den Schnellaktionen übernimmt die aktiven Einsätze einer Woche in eine andere — gleiche Wochentage, gleiche Schicht, eigene Zeiten bleiben. Erst „Vorschau“: Sie listet, was übernommen und was übersprungen wird, je mit Grund (Urlaub oder Krankheit, Feiertag, Doppelbelegung, belegte Maschine, Ruhezeit, fehlende Qualifikation, deaktivierte Zeile oder Auftrag). „Übernehmen“ legt nur die konfliktfreien Einsätze als Entwurf an; alles andere bleibt unangetastet.',
      'Ersatz suchen: Hat ein Mitarbeiter-Einsatz einen harten Konflikt (krank, Urlaub, doppelt eingeplant, zu wenig Ruhezeit), listet das rote Banner über der Tafel jeden Fall mit „Ersatz suchen“ — dasselbe öffnet das rote Dreieck in der Zelle. Der Assistent nennt die freien Mitarbeiter mit passender Qualifikation, gleiche Kolonne zuerst, dazu die Luftlinie zum nächsten Einsatz und einen Wegezeit-Hinweis. „Übertragen“ hängt den Einsatz mit einem Klick um: Tag, Schicht, Auftrag, Maschine und Notiz bleiben.',
      'Badges in der Tafel: Jeder Hinweis trägt Icon, Symbol und Text — nie nur Farbe; die Legende erklärt ihn. „Q Bedienpflicht fehlt“ (rot): Am Einsatz der Maschine fehlt an diesem Tag ein Bediener mit der Pflicht-Qualifikation. „W Wegezeit knapp“ (gelbgrün): Die Lücke zum nächsten Auftrag ist zu kurz. „H Außerhalb des Horizonts“ (gelbgrün): Der Einsatz liegt weiter vorn, als die Kolonne oder der Mandant Termine freigibt — ein Hinweis, die Planung blockiert er nicht. In Monat und Quartal stehen Icon und Symbol, der Grund steht in der Quickinfo.',
      'Fehlzeiten ansehen: „Fehlzeiten“ in der Legende öffnet die Team-Zeitachse über der Tafel — gestellt auf den eingestellten Zeitraum, die Planung bleibt stehen. „Vollständige Seite“ öffnet das Urlaubskonto in einem neuen Tab; Esc schließt den Drawer.',
      'Speichern: Erst „Bestätigen“ legt die Einsätze als Entwurf an. „Entwürfe bestätigen (N)“ nimmt alle offenen Entwürfe der Tafel mit einem Klick ab — für Tafel-Einsätze gilt kein Freigabe-Horizont.',
      'Einzeln nacharbeiten: Einsatz-Chip anklicken öffnet den Dialog mit Live-Konfliktvorschau und 1-Klick-Ersatzvorschlag. „Einsatz einzeln anlegen“ öffnet denselben Dialog ohne Zeilen-Bezug: Haupt-Ressource (Typ + Zeile) im Dialog wählen — Fahrzeuge/Maschinen lassen sich dort direkt anlegen, wenn noch keine existieren.',
      'Der Ressourcentyp-Umschalter über der Tafel blendet zwischen Alle, Mitarbeiter, Kolonnen, Fahrzeuge und Maschinen um. Der Tab „Auslastungsmonitor“ zeigt Zahlen je Mitarbeiter, der Tab „Auftragsplaner“ jeden Auftrag über die Zeit.',
      'Smartphone-Ansicht (< 768 px): Auf dem Handy erscheint zunächst ein optionaler Hinweis mit der Option „Zukünftig nicht mehr anzeigen“. Standardmäßig öffnet der Planer in der touch-optimierten Tageskarten-Ansicht (< Heute >), und oben lässt sich jederzeit auf „Volle Tafel (Quer)“ umschalten.',
      'Ansichten (Filter + Darstellung) speichern Sie per Name und laden sie über „Ansicht laden“; Farbe trägt nie allein Information (Symbol + Text). „Druckansicht“ öffnet den A4/A3-Querformat-Export (Wochen-Einsatzplan, Wochen-Einsatzplan Fahrzeuge & Maschinen, Baustellen-Besetzung, Maschinen-Belegung, 4-Schicht-Plan) mit dem gesetzten Zeitraum — ohne Lohn-/Kostensätze.',
    ],
  },
  {
    title: 'Kapazität & Serien (SOLL Grob & Fein)',
    route: '/planer/kapazitaet',
    description: 'Kapazitäts- und Ressourcenplaner: Mitarbeiter, Fahrzeuge, Maschinen und Externe in einer Tafel — mit Auslastungs-Ampel, Konflikt-Wächter, Bedienpflicht und Serienterminen.',
    steps: [
      'Grobplanung: Netto-Kapazität je Tag (brutto minus Urlaub/Krank/Feiertag) und Ampel prüfen; What-if-Zahlen zeigen X statt Y Mitarbeiter.',
      'Feinplanung: Termin mit Doppelklick anlegen, per Ziehen verschieben (15-Minuten-Raster), an der Unterkante verlängern.',
      'Blockierende Konflikte (Doppelbuchung, Sperrzeit, Abwesenheit, fehlender Bediener) verhindern das Speichern; „Trotzdem speichern“ wird auditiert.',
      'Serien: RRULE, Feiertags-Regel (auslassen/verschieben/ignorieren), Vorschau prüfen und Termine erzeugen — nur Entwürfe werden ersetzt.',
      'Ressourcen-Stammdaten unter „Planer → Ressourcen“: Qualifikationen mit Ablaufdatum, zeitlich gültige Sätze, Sperrzeiten und Pflicht-Qualifikation je Maschine.',
    ],
  },
];
