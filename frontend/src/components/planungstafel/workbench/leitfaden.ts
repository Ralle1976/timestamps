/**
 * Leitfaden des Planers (Planer 2.0): vier Bedien-Schritte und was die
 * einzelnen Planungen leisten — mit Sprüngen, die dorthin führen.
 */
import type { AnsichtModus } from '../AnsichtTabs';
import type { Horizont } from './kalenderRaster';

export const LEITFADEN_KEY = 'timestamps.planer.leitfaden';
export const LEITFADEN_TITEL = 'So funktioniert Planer 2.0 — Alle Funktionen & Ablauf';

export type Sprung =
  | { typ: 'horizont'; horizont: Horizont; label: string }
  | { typ: 'ansicht'; ansicht: AnsichtModus; label: string }
  | { typ: 'serie' | 'phase' | 'fehlzeiten' | 'wocheKopieren'; label: string };

export const LEITFADEN_KURZ =
  'Aufträge auf Mitarbeiter, Kolonnen, Fahrzeuge und Maschinen verteilen — in derselben Tafel für Woche, Monat und Quartal. Nichts wird gespeichert, bevor bestätigt wird.';

export const SCHRITTE = [
  'Auftrag wählen: im Auftrags-Dock „Zuweisen“ anklicken — oder oben „+ Einsatz / Serientermin“ für viele Tage auf einmal.',
  'Tage und Zeilen markieren: Zellen in der Tafel anmalen oder Zeilen über den Haken vorne dazunehmen; Von/Bis in der Aktionsleiste legt den Zeitraum fest.',
  'Konflikte prüfen: Die Aktionsleiste zeigt vor dem Speichern harte Konflikte (rot) und Hinweise (gelb) — auch Wegezeit und Ruhezeit.',
  'Bestätigen: Erst „Bestätigen“ speichert. Viele offene Entwürfe gesammelt abnehmen: „Entwürfe bestätigen“ oben.',
];

export const FUNKTIONEN: { name: string; text: string; sprung?: Sprung }[] = [
  {
    name: 'Wochenplan',
    text: 'Eine Kalenderwoche Tag für Tag mit Wochenenden und Feiertagen, ein Chip je Einsatz mit Schicht. Hier wird feingeplant: Einsatz anklicken ändert Zeiten, Drag & Drop verschiebt ihn.',
    sprung: { typ: 'horizont', horizont: 'woche', label: 'Woche anzeigen' },
  },
  {
    name: 'Monatsplan',
    text: 'Der ganze Monat als Schichtbänder mit Wochensumme je Zeile — Engpässe und freie Kapazitäten erkennen und ganze Blöcke umplanen. Zahlen je Mitarbeiter: Tab „Auslastungsmonitor“.',
    sprung: { typ: 'horizont', horizont: 'monat', label: 'Monat anzeigen' },
  },
  {
    name: 'Quartalsplanung',
    text: '13 Wochen auf einen Blick für lange Baustellen, Urlaub und freiwerdende Kapazitäten. Die Tagesspalten sind schmal: seitlich scrollen, die Zeilennamen bleiben stehen.',
    sprung: { typ: 'horizont', horizont: 'quartal', label: 'Quartal anzeigen' },
  },
  {
    name: 'Auftragsplanung',
    text: 'Das Auftrags-Dock listet offene Aufträge mit Reststunden. „Zuweisen“ legt den Auftrag in die Aktionsleiste, danach Zeilen und Tage wählen. Der Tab „Auftragsplaner“ zeigt jeden Auftrag über die Zeit.',
    sprung: { typ: 'ansicht', ansicht: 'auftraege', label: 'Tab Auftragsplaner öffnen' },
  },
  {
    name: 'Serientermin',
    text: 'Gleicher Einsatz an vielen Tagen, ohne jede Zelle zu malen: Von und Bis, Wochentage, Ausnahmetage und Feiertagsregel wählen — die Tafel malt die Tage vor.',
    sprung: { typ: 'serie', label: 'Serientermin anlegen' },
  },
  {
    name: 'Phasenplanung',
    text: 'Eine Projektphase als Serie mit Namen: Start, Ende, Kolonne und optional ein Meilenstein. Jeder Einsatz trägt den Phasennamen als Notiz, der Meilensteintag eine Fahne auf der Tafel.',
    sprung: { typ: 'phase', label: 'Projektphase anlegen' },
  },
  {
    name: 'Ersatzplanung',
    text: 'Fällt jemand aus: Das rote Banner über der Tafel listet jeden Mitarbeiter-Einsatz mit Konflikt — „Ersatz suchen“ nennt freie Kandidaten, gleiche Kolonne zuerst, „Übertragen“ hängt den Einsatz mit einem Klick um. Alternativ per Drag & Drop auf eine andere Zeile oder einen anderen Tag ziehen.',
    sprung: { typ: 'fehlzeiten', label: 'Abwesenheiten anzeigen' },
  },
  {
    name: 'Woche kopieren',
    text: 'Eine ganze Woche in eine andere legen: „Woche kopieren“ zeigt erst die Vorschau — welche Einsätze übernommen und welche aus welchem Konfliktgrund übersprungen werden — und legt dann nur die konfliktfreien als Entwurf an.',
    sprung: { typ: 'wocheKopieren', label: 'Woche kopieren öffnen' },
  },
];
