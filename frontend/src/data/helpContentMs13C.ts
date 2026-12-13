/**
 * MS 13 Teil C (Hinweise, Zertifikate): Hilfe-Teile fuer /hilfe.
 * Eingebunden in helpContent.ts; hier stehen nur die Inhalte dieses Teils.
 */
import type { FaqItem, ModuleGuide } from './helpContent';

export const MODULE_GUIDES_MS13_C: ModuleGuide[] = [
  {
    title: 'Hinweise (Mahnwesen)',
    route: '/hinweise',
    description:
      'Das System meldet von sich aus: vergessene Ausstempelungen, alte Anträge, ablaufende Nachweise, Auftragsbudgets und Kontosalden.',
    steps: [
      'Die Glocke im Kopf zeigt die Zahl der offenen Hinweise; kritische zählen rot.',
      'Öffnen Sie „Hinweise“, um Titel, Begründung und betroffene Person zu sehen.',
      'Mit „Erledigt“ blenden Sie einen Hinweis für sieben Tage aus – er kommt zurück, wenn er weiter gilt.',
      'Admins können die Schwellen unter „Regeln“ anpassen und die Übersicht per Mail an die eigene Adresse schicken.',
      'Hinweise werden bei jedem Aufruf neu berechnet; es gibt keinen nächtlichen Job, der veralteten Zustand hinterlässt.',
    ],
  },
  {
    title: 'Zertifikate',
    route: '/zertifikate',
    flag: 'zertifikate',
    description:
      'TÜV, UVV, Erste Hilfe und Schulungen der Mitarbeiter mit Ablaufdatum – die Grundlage der Ablauf-Hinweise.',
    steps: [
      'Legen Sie ein Zertifikat mit Typ, Bezeichnung und Ablaufdatum an (leer = unbefristet).',
      'Die Liste zeigt den Status: gültig, läuft ab (30 Tage) oder abgelaufen.',
      'Abgelaufene Nachweise erscheinen zusätzlich als kritischer Hinweis im Mahnwesen.',
      'Ein Zertifikat wird deaktiviert statt gelöscht – die Historie bleibt lesbar.',
    ],
  },
];

export const FAQ_ITEMS_MS13_C: FaqItem[] = [
  {
    question: 'Wer sieht welche Hinweise?',
    answer:
      'Admins und Kolonnenführer sehen alle Hinweise einschließlich Zertifikaten und Auftragsbudgets. Alle anderen sehen nur ihre eigenen Ausstempelungen, ihre eigenen Anträge und ihr eigenes Arbeitszeitkonto.',
  },
  {
    question: 'Warum verschwindet ein Hinweis nach „Erledigt“ nicht dauerhaft?',
    answer:
      'Die Quittung blendet ihn sieben Tage aus. Besteht der Zustand danach weiter, erscheint er erneut – ein erledigter Hinweis soll nicht dauerhaft verschwinden, nur weil er einmal quittiert wurde.',
  },
  {
    question: 'Warum wird ein Zertifikat nicht gelöscht?',
    answer:
      'Nachweise gehören zur Personalakte. Deaktivieren erhält die Historie und verhindert, dass ein abgelaufener Nachweis unbemerkt wieder auftaucht.',
  },
];

export const TOOLTIPS_MS13_C: Record<string, { title: string; text: string }> = {
  'hinweise.schwere': {
    title: 'Schwere',
    text: 'Warnung heißt beobachten, kritisch heißt handeln. Ein Hinweis, der von Warnung auf kritisch steigt, erscheint nach einer Quittung erneut.',
  },
  'zertifikate.status': {
    title: 'Status',
    text: '„läuft ab“ bedeutet 30 Tage oder weniger. Danach wird der Nachweis abgelaufen und kritisch gemeldet.',
  },
};
