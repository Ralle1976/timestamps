/**
 * Wave 10B (BMF-Reisepauschalen): Hilfe-Teile fuer /hilfe.
 * Eingebunden in helpContent.ts; hier stehen nur die Inhalte dieses Teils.
 */
import type { FaqItem, ModuleGuide } from './helpContent';

export const TOOLTIPS_WAVE10B = {
  bmfPauschalen: {
    title: 'BMF-Reisepauschalen — Tabellenstand je Jahr',
    text: 'Die Verpflegungs- und Übernachtungspauschalen für In- und Auslandseinsätze stammen aus den Schreiben des Bundesfinanzministeriums. TimeStamps liefert einen Standard mit und prüft im Leistungsnachweis und vor jedem seiner Exporte, ob ein Admin den Tabellenstand des Jahres bestätigt hat. Ohne Bestätigung gilt: Aktualität der BMF-Auslandspauschalen prüfen — Standard ohne Gewähr.',
  },
};

export const MODULE_GUIDES_WAVE10B: ModuleGuide[] = [
  {
    title: 'BMF-Reisepauschalen (Admin)',
    route: '/einstellungen',
    description:
      'Verpflegungs- und Übernachtungspauschalen für In- und Auslandseinsätze nach den Schreiben des Bundesfinanzministeriums: Tabellenstand je Jahr prüfen, bestätigen oder neu laden. Die Ampel steht im Leistungsnachweis und vor jedem seiner Exporte.',
    steps: [
      'Unter „Einstellungen → BMF-Reisepauschalen“ wählen Sie das Jahr. Die Ampel zeigt den Zustand: Bestätigt, Nicht bestätigt oder Kein Tabellenstand.',
      'Der Hinweis darunter nennt den wirksamen Stand mit Datum und Herkunft; „Wirksame Tabellenstände im Jahr …“ listet ihn je Abschnitt.',
      'Stimmt der Stand mit dem aktuellen BMF-Schreiben überein, klicken Sie daneben auf „Bestätigen“. Die Bestätigung gilt für dieses Jahr und genau diesen Stand.',
      'Neue Werte laden Sie als „JSON-Dokument importieren“ oder per „Aus Quelle laden“, sofern am Server eine Quelle eingerichtet ist. Ein Stand unter gleicher Kennung ersetzt den vorhandenen; haben sich die Beträge geändert, entfällt die frühere Bestätigung dafür.',
      'Die Ländersätze darunter lassen sich nach Land oder Stadt durchsuchen, z. B. „Österreich“, „Frankreich“, „Italien“ oder „Bern“.',
      'Die Beträge an der Buchung bleiben die dort fixierten Sätze nach R 9.11; die Ländertabelle dient Auskunft, Leistungsnachweis und der Fußnote des Exports.',
    ],
  },
];

export const FAQ_ITEMS_WAVE10B: FaqItem[] = [
  {
    question: 'Warum erscheint der Hinweis zu den BMF-Auslandspauschalen?',
    answer:
      'Im Leistungsnachweis und vor jedem Export prüft TimeStamps, ob ein Admin den Tabellenstand der BMF-Pauschalen für das Jahr bestätigt hat. Ohne Bestätigung gilt der mitgelieferte Standard, und in Auswertung, Export und Fußnote des Dokuments steht: „Aktualität der BMF-Auslandspauschalen prüfen — Standard ohne Gewähr“. Ein Admin bestätigt den Stand unter „Einstellungen → BMF-Reisepauschalen“ für das Jahr; danach verschwindet der Hinweis. Der Export wird durch den Hinweis nie blockiert.',
  },
  {
    question: 'Wie lade ich einen neuen Tabellenstand der BMF-Pauschalen?',
    answer:
      'Als JSON-Dokument mit den Feldern kennung, gueltig_ab, stand_datum, quelle_hinweis und pauschalen; jeder Satz besteht aus code, land, optional stadt, vma_24h_eur, vma_8h_eur und uebernachtung_eur (Beträge in EUR mit höchstens zwei Nachkommastellen). Fehlt die Inland-Zeile (DE), ergänzt TimeStamps sie. Unter „Einstellungen → BMF-Reisepauschalen“ den Knopf „JSON-Dokument importieren“ wählen – oder „Aus Quelle laden“, wenn am Server die Einstellung BMF_PAUSCHALEN_QUELLE_URL hinterlegt ist. Ungültige Dokumente lehnt das System mit Grund ab; es wird dann nichts verändert. Jeder Import steht im Audit-Protokoll.',
  },
];
