/**
 * Narration script of training video 14 (resource type selection in the
 * planner). Single source of truth for demo-video-14.mjs: every step is ONE
 * spoken sentence, the real UI clicks that belong to it and the result that
 * must be on screen when the sentence ends. The extracted keyframes are
 * checked against `sichtbar`.
 *
 * Actions (executed by demo-video-14.mjs with real mouse and keyboard input):
 *   ['zeiger', testid]              move the visible cursor onto the element
 *   ['klick', testid]               move + real click on a data-testid
 *   ['klickLink', text]             move + real click on a link by its name
 *   ['tipp', testid, text]          click into the field, type character by character
 *   ['waehle', label, n]            native select by label: click, then n x ArrowDown
 *   ['zelle', testid, n]            nth day cell inside the row planer-zeile-<id>
 *   ['warte', ms]                   hold the current state
 */
export const VIDEO = {
  ausgabe: 'public/videos/14-ressourcenplaner-auslastung-vr-cockpit.webm',
  breite: 1280,
  hoehe: 720,
};

export const SCHRITTE = [
  {
    satz: 'Im Einsatzplaner verplanen Sie jetzt frei: Mitarbeiter, Fahrzeug oder Maschine.',
    tun: [['warte', 1500], ['zeiger', 'planer-ressourcentyp']],
    sichtbar: 'Planer in der Mitarbeiter-Sicht, Typ-Schalter über der Tafel, "Mitarbeiter" aktiv.',
  },
  {
    satz: 'Der Schalter über der Tafel wechselt die Sicht. Hier: Fahrzeuge.',
    tun: [['klick', 'planer-ressourcentyp-fahrzeug'], ['warte', 500]],
    sichtbar: 'Fahrzeug-Sicht: keine Mitarbeiter-Zeilen mehr, keine Fehlzeiten-Legende.',
  },
  {
    satz: 'Noch kein Fahrzeug angelegt? Das erledigen Sie direkt im Einsatz-Dialog.',
    tun: [['klick', 'planer-neuer-einsatz']],
    sichtbar: 'Dialog "Neuer Einsatz", Haupt-Ressource "Fahrzeug" vorgewählt, Anlege-Formular offen.',
  },
  {
    satz: 'Name, Kennzeichen und Kategorie eintragen, dann auf Anlegen klicken.',
    tun: [
      ['tipp', 'einsatz-ressource-name', 'Sprinter Nord'],
      ['tipp', 'einsatz-ressource-kennzeichen', 'B-XY 123'],
      ['tipp', 'einsatz-ressource-kategorie', 'Transporter'],
      ['klick', 'einsatz-ressource-anlegen'],
    ],
    sichtbar: 'Das Formular ist zu, "Sprinter Nord" mit Kennzeichen ist als Haupt-Ressource gewählt.',
  },
  {
    satz: 'Auftrag wählen und speichern: Der Einsatz steht in der Fahrzeug-Zeile.',
    tun: [['waehle', 'Auftrag', 1], ['klick', 'einsatz-speichern']],
    sichtbar: 'Dialog geschlossen, Zeile "Sprinter Nord" zeigt den neuen Einsatz am heutigen Tag.',
  },
  {
    satz: 'Genauso legen Sie eine Maschine an: Typ Maschine wählen und die Daten eintragen.',
    tun: [
      ['klick', 'planer-ressourcentyp-maschine'],
      ['klick', 'planer-neuer-einsatz'],
      ['tipp', 'einsatz-ressource-name', 'Bagger B-1'],
      ['tipp', 'einsatz-ressource-kennzeichen', 'INV-4471'],
      ['klick', 'einsatz-ressource-anlegen'],
    ],
    sichtbar: 'Maschine "Bagger B-1" ist angelegt und als Haupt-Ressource gewählt.',
  },
  {
    satz: 'Auftrag wählen, speichern, fertig.',
    tun: [['waehle', 'Auftrag', 1], ['klick', 'einsatz-speichern']],
    sichtbar: 'Dialog geschlossen, Zeile "Bagger B-1" zeigt den neuen Einsatz.',
  },
  {
    satz: 'Mitarbeiter verplanen Sie weiter wie gewohnt, inklusive Urlaub und Fehlzeiten.',
    tun: [
      ['klick', 'planer-ressourcentyp-mitarbeiter'],
      ['zelle', 'MITARBEITER_ZEILE', 2],
      ['klick', 'einsatz-speichern'],
    ],
    sichtbar: 'Mitarbeiter-Sicht mit Urlaubs- und Krank-Markierungen, neuer Einsatz in der geklickten Zelle.',
  },
  {
    satz: 'Kennzeichen und Kategorie pflegen Sie später unter Ressourcen.',
    tun: [
      ['klickLink', 'Ressourcen'],
      ['klick', 'ressourcen-typ-fahrzeug'],
      ['klick', 'ressource-zeile-SPRINTER'],
    ],
    sichtbar: 'Seite Ressourcen, Typ "Fahrzeug" gewählt, Stammdaten von "Sprinter Nord" mit Kennzeichen und Kategorie.',
  },
  {
    satz: 'Ein Planer für alle Ressourcen: Mitarbeiter, Fahrzeug und Maschine.',
    tun: [['klickLink', 'zurück zum Planer'], ['warte', 400], ['zeiger', 'planer-ressourcentyp']],
    sichtbar: 'Planer in der Fahrzeug-Sicht mit der Zeile "Sprinter Nord" und ihrem Einsatz.',
  },
];

/** Replaced at runtime: row ids exist only after the demo tenant is seeded. */
export const PLATZHALTER = {
  MITARBEITER_ZEILE: 'mitarbeiter-zeile',
  SPRINTER: 'sprinter-id',
};
