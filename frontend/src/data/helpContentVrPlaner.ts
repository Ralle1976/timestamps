/**
 * S-VR-Planer (VR-Leitstand): Hilfe-Teil für /hilfe.
 * Eingebunden in helpContent.ts; hier stehen nur die Inhalte dieses Teils.
 */
import type { ModuleGuide } from './helpContent';

export const MODULE_GUIDES_VR_PLANER: ModuleGuide[] = [
  {
    title: 'VR / AR Admin-Schaltzentrale',
    route: '/cockpit/vr',
    description:
      'Räumliche Schaltzentrale für die Verwaltung: Einsatz- & Schichtplanwand, Konflikt-Inbox, Auswertung, GoBD-Audit, API-Integrationen und Rechtskompass — als 3D-Leitstand im Browser, in der VR-Brille (Quest) und per AR-Passthrough.',
    steps: [
      'Ohne Brille: die Bühne mit der Maus drehen (ziehen) und zoomen (Mausrad); ein Klick auf eine Fläche oder eine der fünf Stationen wählt sie aus. Alles ist zusätzlich unter der Bühne als 2D-Bedienung vorhanden — dieselben Aktionen, per Tastatur und Screenreader.',
      'Stationen auf der Konsole (Mitarbeiter, Kolonnen, Fahrzeuge, Maschinen, Baustellen & Aufträge) filtern die Schichtplanwand: ein Klick zeigt den Überblick, der nächste die Einträge einzeln, „Fokus aufheben“ zeigt wieder alles.',
      'Schichtplanwand: Woche zurück/vor, „Nur Konflikte“ und Zeilen blättern liegen über der Wand. Eine Zelle antippen öffnet rechts das Aktionspanel: Auftrag, Kolonne, Maschine und Schicht wählen, dann „Anlegen“ beziehungsweise „Speichern“, „Umlegen“ (Zielzelle antippen) oder „Stornieren“ (zweite Bestätigung). Danach lädt die Wand sofort neu.',
      'Konflikt-Inbox (D1): harte Konflikte zuerst (▲), Hinweise danach (◆). Ein Eintrag öffnet die betroffene Zelle in der Wand.',
      'Der Streifen unter der Wand wechselt zwischen den sechs Panels — innerhalb der laufenden VR-Session. Nur „VR verlassen“ und „In 2D öffnen“ beenden die Session.',
      'In VR: den Controller-Laser auf eine Fläche richten und den Trigger drücken; die Leiste unter der Bühne nennt das Ziel unter dem Zeiger.',
    ],
  },
];
