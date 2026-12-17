/**
 * Gemeinsame Werte der BMF-Tests: ein Zustand je Status, wie der Server ihn
 * liefert (ISO-Daten im Wortlaut), sowie vier Laendersaetze.
 */
import type {
  BmfAktualitaetInfo,
  BmfAktualitaetZeitraum,
  BmfPauschaleLand,
} from '../../../services/bmfService';

export const KENNUNG = 'bmf-standard-2026';

export const WARNUNG =
  'Hinweis: Aktualität der BMF-Auslandspauschalen prüfen — Standard ohne Gewähr - Jahr 2026: ' +
  'es gilt der mitgelieferte Standard (Stand 2026-01-01, gültig ab 2026-01-01), noch nicht bestätigt.';

export function info(ueberschreibung: Partial<BmfAktualitaetInfo> = {}): BmfAktualitaetInfo {
  return {
    status: 'standard',
    bezugsdatum: '2026-12-31',
    bezugsjahr: 2026,
    bestaetigt: false,
    geladen: false,
    veraltet: true,
    warnung: WARNUNG,
    hinweis: 'BMF-Pauschalen 2026: mitgelieferter Standard vom 2026-01-01, nicht bestätigt.',
    stand_jahr: 2026,
    bmf_schreiben_datum: '2026-01-01',
    stand_datum: '2026-01-01',
    gueltig_ab: '2026-01-01',
    quelle_url: null,
    // Wortlaut des mitgelieferten Standards: das Datum kommt als ISO und muss angezeigt deutsch sein
    quelle_hinweis: 'Mitgelieferter Standard (BMF-Schreiben vom 2025-12-05)',
    quelle_typ: 'fixture',
    kennung: KENNUNG,
    pruefsumme: 'abc',
    bestaetigt_am: null,
    bestaetigt_von: null,
    ...ueberschreibung,
  };
}

export function zeitraum(
  ueberschreibung: Partial<BmfAktualitaetZeitraum> = {}
): BmfAktualitaetZeitraum {
  return { ...info(), jahre: [info()], abschnitte: [info()], fallback: false, ...ueberschreibung };
}

export const BESTAETIGT: BmfAktualitaetInfo = {
  ...info(),
  status: 'bestaetigt',
  bestaetigt: true,
  veraltet: false,
  warnung: '',
  hinweis: 'BMF-Pauschalen 2026: mitgelieferter Standard vom 2026-01-01, bestätigt am 2026-12-15.',
  bestaetigt_am: '2026-12-15',
};

export const FEHLT: BmfAktualitaetInfo = {
  ...info(),
  status: 'fehlt',
  warnung:
    'Achtung: Für das Jahr 2027 sind keine BMF-Auslandspauschalen geladen. ' +
    'Hinweis: Aktualität der BMF-Auslandspauschalen prüfen — Standard ohne Gewähr.',
  hinweis: '',
  bezugsdatum: '2027-01-01',
  bezugsjahr: 2027,
  stand_jahr: null,
  bmf_schreiben_datum: null,
  stand_datum: null,
  gueltig_ab: null,
  quelle_url: null,
  quelle_hinweis: null,
  quelle_typ: null,
  kennung: null,
  pruefsumme: null,
};

function satz(
  code: string,
  land: string,
  stadt: string | null,
  vma_24h_eur: string,
  vma_8h_eur: string,
  uebernachtung_eur: string
): BmfPauschaleLand {
  return { code, land, stadt, vma_24h_eur, vma_8h_eur, uebernachtung_eur, waehrung: 'EUR' };
}

export const PAUSCHALEN: BmfPauschaleLand[] = [
  satz('DE', 'Deutschland', null, '28.00', '14.00', '20.00'),
  satz('AT', 'Österreich', null, '52.00', '26.00', '120.00'),
  satz('CH-ZH', 'Schweiz', 'Zürich', '82.00', '41.00', '190.00'),
  satz('FR', 'Frankreich', 'Paris', '68.00', '34.00', '160.00'),
];

/** Wie oft eine Zeichenfolge im Markup steht. */
export function zaehle(html: string, naedel: string): number {
  return html.split(naedel).length - 1;
}
