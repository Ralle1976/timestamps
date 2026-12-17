import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import type { Slot } from '../../../services/planungstafelService';
import type { WocheKopierenResponse } from '../../../services/planungstafelAssistentService';
import { KopierListen } from '../workbench/WochenKlonenDialog';
import {
  antwortPasst, istGueltigeKopierAntwort, kannUebernehmen, kopierErgebnisText, kopierFeld, kopierStart,
} from '../workbench/wochenKopieren';

function eintrag(id: string, slot: Slot, grund?: string): WocheKopierenResponse['uebernommen'][number] & {
  grund?: string;
} {
  return {
    quell_einsatz_id: id, name: 'Anna', datum: '2026-12-21', slot,
    auftrag_name: 'Baustelle Nord', einsatz_id: null, ...(grund ? { grund } : {}),
  };
}

const ANTWORT: WocheKopierenResponse = {
  dry_run: true,
  quell_von: '2026-12-14',
  ziel_von: '2026-12-21',
  uebernommen: [eintrag('q1', 'frueh'), eintrag('q2', 'spaet')],
  uebersprungen: [{ ...eintrag('q3', 'tag'), typ: 'abwesenheit', grund: 'Anna ist abwesend' }],
};

describe('Woche kopieren (Slice 2) — Formularstand', () => {
  it('setzt die Quellwoche auf die sichtbare Woche und die Zielwoche eine Woche später', () => {
    expect(kopierStart('2026-12-14')).toEqual({
      quelle: '2026-12-14', ziel: '2026-12-21', ergebnis: null, kopiert: false,
    });
  });

  it('verwirft Vorschau und Ergebnis, wenn ein Datum wechselt', () => {
    const stand = kopierStart('2026-12-14');
    const mitVorschau = { ...stand, ergebnis: ANTWORT, kopiert: true };
    expect(kopierFeld(mitVorschau, 'ziel', '2026-12-28')).toEqual({
      quelle: '2026-12-14', ziel: '2026-12-28', ergebnis: null, kopiert: false,
    });
    // Gleicher Wert: derselbe Stand — nichts neu rechnen.
    expect(kopierFeld(mitVorschau, 'quelle', '2026-12-14')).toBe(mitVorschau);
  });

  it('übernimmt erst nach einer Vorschau mit mindestens einem konfliktfreien Einsatz', () => {
    expect(kannUebernehmen(kopierStart('2026-12-14'))).toBe(false);
    const leer = { ...kopierStart('2026-12-14'), ergebnis: { ...ANTWORT, uebernommen: [], uebersprungen: [] } };
    expect(kannUebernehmen(leer)).toBe(false);
    const voll = { ...kopierStart('2026-12-14'), ergebnis: ANTWORT };
    expect(kannUebernehmen(voll)).toBe(true);
    expect(kannUebernehmen({ ...voll, kopiert: true })).toBe(false);
  });

  it('nennt Zahl und Montag der Zielwoche in der Ergebnis-Meldung', () => {
    expect(kopierErgebnisText(ANTWORT)).toBe('2 Einsätze in die Woche vom 21.12.2026 kopiert, 1 übersprungen.');
    const einzeln: WocheKopierenResponse = { ...ANTWORT, uebernommen: ANTWORT.uebernommen.slice(0, 1) };
    expect(kopierErgebnisText(einzeln)).toContain('1 Einsatz in die Woche vom 21.12.2026 kopiert');
  });

  it('verwirft eine Antwort, die zu anderen Wochen gehört', () => {
    const stand = kopierStart('2026-12-14');
    expect(antwortPasst(stand, '2026-12-14', '2026-12-21')).toBe(true);
    // Das Zielwoche-Feld wurde zwischen Anfrage und Antwort geaendert.
    const geaendert = kopierFeld(stand, 'ziel', '2026-12-28');
    expect(antwortPasst(geaendert, '2026-12-14', '2026-12-21')).toBe(false);
    expect(antwortPasst(geaendert, '2026-12-14', '2026-12-28')).toBe(true);
  });
});

describe('Woche kopieren (Slice 2) — Ergebnislisten', () => {
  it('listet übernommene und übersprungene Einsätze mit Tag, Schicht und Grund', () => {
    const html = renderToStaticMarkup(<KopierListen ergebnis={ANTWORT} />);
    expect(html).toContain('data-testid="planer-woche-kopieren-uebernommen"');
    expect(html).toContain('data-testid="planer-woche-kopieren-uebersprungen"');
    expect(html).toContain('Übernommen (2)');
    expect(html).toContain('Übersprungen (1)');
    expect(html).toContain('Anna');
    expect(html).toContain('21.12.2026');
    expect(html).toContain('Früh');
    expect(html).toContain('Baustelle Nord');
    expect(html).toContain('Anna ist abwesend');
  });

  it('sagt einer leeren Quellwoche, dass es nichts zu kopieren gibt', () => {
    const leer: WocheKopierenResponse = { ...ANTWORT, uebernommen: [], uebersprungen: [] };
    const html = renderToStaticMarkup(<KopierListen ergebnis={leer} />);
    expect(html).toContain('Die Quellwoche enthält keine Einsätze.');
    expect(html).not.toContain('data-testid="planer-woche-kopieren-uebernommen"');
  });

  it('wehrt formwidrige Antworten ohne Listen ab statt abzustuerzen (#79)', () => {
    const kaputt = {} as unknown as WocheKopierenResponse;
    expect(istGueltigeKopierAntwort(kaputt)).toBe(false);
    expect(istGueltigeKopierAntwort(null)).toBe(false);
    expect(istGueltigeKopierAntwort(ANTWORT)).toBe(true);
    expect(kannUebernehmen({ ...kopierStart('2026-12-14'), ergebnis: kaputt })).toBe(false);
    expect(kopierErgebnisText(kaputt)).toContain('0 Einsätze in die Woche vom Zielwoche kopiert, 0 übersprungen.');
    const html = renderToStaticMarkup(<KopierListen ergebnis={kaputt} />);
    expect(html).toContain('Die Quellwoche enthält keine Einsätze.');
  });
});