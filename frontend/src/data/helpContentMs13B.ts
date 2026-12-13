/**
 * MS 13 Teil B (Kiosk-Terminal, Pausenautomatik): Hilfe-Teile fuer /hilfe.
 * Eingebunden in helpContent.ts; hier stehen nur die Inhalte dieses Teils.
 */
import type { FaqItem, ModuleGuide } from './helpContent';

export const MODULE_GUIDES_MS13_B: ModuleGuide[] = [
  {
    title: 'Kiosk-Terminal',
    route: '/kiosk',
    flag: 'kiosk',
    description:
      'Das stationäre Wandgerät zum Stempeln: PIN oder Badge, dann Kommen, Pause und Gehen mit großen Tasten.',
    steps: [
      'Richten Sie das Gerät einmalig mit der Mandanten-ID ein (aus den Einstellungen).',
      'Mitarbeiter geben ihre vierstellige PIN ein oder halten den Badge vor die Kamera.',
      'Das Terminal zeigt die erlaubten nächsten Schritte – Kommen, Pause beginnen/beenden oder Gehen.',
      'Optional lässt sich ein Auftrag für den nächsten Stempel wählen.',
      'Nach jedem Stempel setzt das Terminal nach fünf Sekunden zurück; niemand bleibt angemeldet stehen.',
    ],
  },
  {
    title: 'Kiosk-Zugänge verwalten',
    route: '/kiosk/verwaltung',
    flag: 'kiosk',
    description:
      'PINs und Badges ausstellen, entfernen und Zugänge sperren – nur für Mandanten-Admins.',
    steps: [
      'Öffnen Sie „Kiosk-Zugänge“ in der Navigation.',
      'Setzen Sie eine vierstellige PIN (nicht 1234 oder 1111); gleiche PINs sind im Mandanten nicht erlaubt.',
      'Stellen Sie bei Bedarf einen Badge aus – der Code erscheint genau einmal zum Drucken.',
      'Sperren Sie den Zugang, wenn eine Person das Terminal nicht mehr nutzen soll.',
      'Sicherheitshinweis: Eine vierstellige PIN am Gemeinschaftsgerät ist ein Restrisiko. Nach fünf Fehlversuchen pausiert die Anmeldung des Mandanten für 60 Sekunden; der Badge ist das stärkere Verfahren.',
    ],
  },
  {
    title: 'Pausenautomatik',
    route: '/pausen-automatik',
    description:
      'Ergänzt fehlende Pausen geschlossener Schichten nachträglich – als gekennzeichnete manuelle Einträge mit Audit-Spur.',
    steps: [
      'Aktivieren Sie die Automatik und legen Sie Dauer (5–120 Minuten) und Platzierung fest.',
      '„Vorschau“ zeigt, welche Pausen ein Lauf ergänzen würde, ohne etwas zu schreiben.',
      '„Ausführen“ legt die Pausen als manuelle Einträge vom Typ Pause an.',
      'Jeder Lauf ist idempotent: bereits dokumentierte Pausen werden nicht doppelt ergänzt.',
      'Die Automatik dokumentiert die Soll-Pause. Sie ersetzt nicht, dass der Arbeitgeber die Pause tatsächlich gewährt – ArbZG §4 bleibt Ihre Pflicht.',
    ],
  },
];

export const FAQ_ITEMS_MS13_B: FaqItem[] = [
  {
    question: 'Was passiert nach fünf falschen PIN-Eingaben?',
    answer:
      'Die Anmeldung des gesamten Mandanten pausiert für 60 Sekunden. Ein falscher PIN nennt keinen Mitarbeiter, deshalb zählt die Sperre je Mandant – und sie steht in der Datenbank, damit sie auf allen Geräten gilt.',
  },
  {
    question: 'Warum sind manche PINs nicht erlaubt?',
    answer:
      'Vier gleiche Ziffern (1111) und auf- oder absteigende Folgen (1234, 9876) sind zu leicht zu erraten. Zusätzlich darf dieselbe PIN im Mandanten nur einmal vergeben sein.',
  },
  {
    question: 'Darf die Pausenautomatik eine vergessene Pause einfach nachtragen?',
    answer:
      'Sie dokumentiert die Soll-Pause als klar gekennzeichneten manuellen Eintrag mit Audit-Spur – nur wenn Sie die Automatik aktivieren. Eine echte §4-Verletzung verschweigt sie nicht: Fehlendes wird sichtbar ergänzt, nicht erfunden.',
  },
];

export const TOOLTIPS_MS13_B: Record<string, { title: string; text: string }> = {
  'kiosk.pin': {
    title: 'Vierstellige PIN',
    text: 'Restrisiko am Gemeinschaftsgerät: nach fünf Fehlversuchen pausiert die Anmeldung 60 Sekunden. Der Badge ist stärker.',
  },
  'pausen.platzierung': {
    title: 'Platzierung',
    text: '„Mitte“ legt die Pause in die längste Arbeitsphase, „fest“ auf eine Uhrzeit – beides nur, wenn dort Platz ist.',
  },
};
