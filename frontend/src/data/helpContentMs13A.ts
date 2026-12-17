/**
 * MS 13 Teil A (Branchen-Presets, Stundenzettel): Hilfe-Teile fuer /hilfe.
 * Eingebunden in helpContent.ts; hier stehen nur die Inhalte dieses Teils.
 */
import type { FaqItem, ModuleGuide } from './helpContent';

export const MODULE_GUIDES_MS13_A: ModuleGuide[] = [
  {
    title: 'Branche & Module einstellen',
    route: '/einstellungen/branchen',
    description:
      'Das Branchen-Preset ordnet Komfortmodule anhand von Betriebsart (Stempeluhr vs. Stundenzettel) und Fokus vor. Gesetzliche Pflichtbereiche (ArbZG, Urlaub, Monatsabschluss, Arbeitsunfälle, Audit) bleiben immer aktiv.',
    steps: [
      'Öffnen Sie „Einstellungen“ (im separaten Admin-Portal unter /admin/login) und dort „Branche & Module“.',
      'Lesen Sie oben die drei Grundsätze und prüfen Sie auf jeder Branchen-Kachel sofort, welche Module enthalten sind.',
      'Klicken Sie eine Branche an, um vor dem Speichern die genaue Modul-Vorschau zu sehen, und bestätigen Sie mit „Branche übernehmen“.',
      'Mit „Zurück zum vorherigen Stand“ stellen Sie nach einer Änderung die alte Branche samt Ihren manuellen Anpassungen in einem Klick wieder her.',
      'Schalten Sie „Stempeluhr“ ab, verschwindet die Stempelleiste im Header, und der Server nimmt keine Stempelungen mehr an – auch per Direktaufruf nicht. Offline gestempelte Einträge erscheinen dann als Konflikt.',
      'Nutzen Sie „Änderungshistorie“ in jedem Arbeitsbereich für den lückenlosen Verlauf aller Änderungen (Alt → Neu).',
    ],
  },
  {
    title: 'Stundenzettel (Wochenbogen)',
    route: '/stundenzettel',
    flag: 'stundenzettel',
    description:
      'Für Büro- und Vertrauensarbeitszeit ohne Stempeluhr: Stunden je Auftrag und Tag eintragen, abgeben, freigeben lassen.',
    steps: [
      'Wählen Sie unter „Neue Woche“ die Kalenderwoche und klicken Sie „Woche anlegen“.',
      'Tragen Sie je Auftrag die Netto-Stunden pro Tag ein und speichern Sie den Entwurf.',
      'Klicken Sie „Abgeben“, wenn die Woche vollständig ist – der Bogen ist danach eingefroren.',
      'Das Backoffice gibt frei oder schickt den Bogen mit Begründung zurück.',
      'Korrekturen an einer freigegebenen Woche gehen nur per Storno mit Grund; danach legen Sie eine neue Woche an.',
    ],
  },
];

export const FAQ_ITEMS_MS13_A: FaqItem[] = [
  {
    question: 'Warum kann ich an einem gestempelten Tag keine Stunden im Stundenzettel eintragen?',
    answer:
      'Ein Tag zählt nur einmal. Liegen für einen Tag bereits Stempel vor, lehnt die Abgabe den Bogen ab und nennt die betroffenen Tage – sonst würden die Stunden doppelt in den Ist-Abgleich fließen.',
  },
  {
    question: 'Warum steht im Stundenzettel keine Uhrzeit?',
    answer:
      'Der Bogen erfasst nur Netto-Stunden. Erfundene Kommen-/Gehen-Zeiten wären nachweislich falsch und würden einer Betriebsprüfung nicht standhalten. Uhrzeiten entstehen nur über die Stempeluhr.',
  },
  {
    question: 'Kann ich meinen eigenen Stundenzettel freigeben?',
    answer:
      'Im Regelfall nein – Freigabe und Abgabe sind getrennt (Vier-Augen-Prinzip). Nur ein Ein-Personen-Betrieb kann die Selbstfreigabe in den Einstellungen erlauben.',
  },
  {
    question: 'Warum melden sich Administratoren getrennt unter /admin/login an?',
    answer:
      'Administratoren verwalten Lohn- und DATEV-Exporte, Stammdaten sowie DSGVO-Löschanträge. Durch den separaten Einstieg über /admin/login (bzw. eine eigene Admin-Subdomain) und optionale 2FA-Pflicht bleiben Mitarbeiter-Stempelung und kritische Verwaltungsrechte sauber getrennt. Über den Link „Zum Admin-Portal“ unter dem Mitarbeiter-Login gelangen Sie dorthin; meldet sich ein Administratorenkonto unter /login an, weist ein Hinweis ebenfalls dorthin.',
  },
  {
    question: 'Wo sehe ich Änderungen in den einzelnen Arbeitsbereichen?',
    answer:
      'Jeder Arbeitsbereich besitzt oben bzw. unten den Button „Änderungshistorie“ (Alt → Neu, Bearbeiter, Zeitpunkt). Administratoren sehen den gesamten Bereich im Betrieb, Mitarbeiter ihre eigenen protokollierten Änderungen.',
  },
];

export const TOOLTIPS_MS13_A: Record<string, { title: string; text: string }> = {
  'branchen.preset': {
    title: 'Branchen-Preset',
    text: 'Steuert die sichtbaren Module, ohne Rollenrechte zu ändern. Einzige Ausnahme: Ohne „Stempeluhr“ nimmt der Server keine Stempelungen an.',
  },
  'stundenzettel.kw_start': {
    title: 'Kalenderwoche',
    text: 'Der Bogen beginnt immer an einem Montag und umfasst sieben Tage.',
  },
};
