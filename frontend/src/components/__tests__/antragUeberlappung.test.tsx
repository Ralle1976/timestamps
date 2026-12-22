import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { AntragPruefKontextCard } from '../antrag/AntragPruefKontextCard';
import { hatKritischeWarnung } from '../antrag/antragPruefKontext';
import { InlineAlert } from '../common/InlineAlert';
import { MODULE_GUIDES } from '../../data/helpContent';
import type { AntragPruefKontext, AntragResponse } from '../../types';

const URLAUB: AntragResponse = {
  id: 'cccc3333-3333-3333-3333-333333333333',
  mitarbeiter_name: 'Nina Doppel',
  mitarbeiter_aktiv: true,
  typ: 'urlaub',
  von_datum: '2026-07-06',
  bis_datum: '2026-07-10',
  status: 'offen',
  created_at: '2026-07-01T09:00:00Z',
};

const KONTEXT: AntragPruefKontext = {
  antrag_id: URLAUB.id,
  mitarbeiter_id: '22345678-1234-1234-1234-123456789015',
  mitarbeiter_name: 'Nina Doppel',
  mitarbeiter_aktiv: true,
  ausgeschieden: false,
  beschaeftigungsstatus: 'aktiv',
  antrag_nach_austritt: false,
  urlaubskonto_vorhanden: true,
  jahr: 2026,
  jahresanspruch_tage: 30.0,
  verbraucht_tage: 5.0,
  resturlaub_tage: 25.0,
  beantragte_arbeitstage: 5.0,
  geschaetzte_stunden: 40.0,
  resturlaub_nach_genehmigung: 20.0,
  resturlaub_ueberschritten: false,
  kollisionen: [],
  warnungen: [],
};

// Sentences of the backend (app/services/antrag_ueberlappung.py); the date range is set no-wrap.
const GEBUCHT_VOR = 'Antrag überschneidet sich mit bereits genehmigter Abwesenheit: Urlaub,';
const GEBUCHT_NACH = 'Eine Genehmigung ist nicht möglich.';
const OFFEN_TEXT = 'Antrag überschneidet sich mit eigenem offenen Antrag:';

function karte(kontext: AntragPruefKontext): string {
  return renderToStaticMarkup(
    <AntragPruefKontextCard
      kontext={kontext}
      selectedRequest={URLAUB}
      statusInfo={{ label: 'Aktiv', tone: 'success' }}
      loadingKontext={false}
      kontextError={null}
    />
  );
}

describe('Issue #217: eigene Überschneidung im Prüf-Kontext', () => {
  it('ist genau dann eine kritische Warnung, wenn das Backend die Genehmigung sperrt', () => {
    expect(hatKritischeWarnung({ ...KONTEXT, genehmigung_geblockt: true })).toBe(true);
    // An open duplicate of these days only warns: the approver decides which one is booked.
    expect(hatKritischeWarnung({ ...KONTEXT, warnungen: [OFFEN_TEXT] })).toBe(false);
    expect(hatKritischeWarnung(KONTEXT)).toBe(false);
  });

  it('zeigt gebuchte Tage als Alarm mit dem Satz des Backends', () => {
    const html = karte({
      ...KONTEXT,
      genehmigung_geblockt: true,
      warnungen: [`${GEBUCHT_VOR} 06.07.2026 – 10.07.2026. ${GEBUCHT_NACH}`],
    });

    expect(html).toContain('<div role="alert" data-testid="approval-context-warnings"');
    expect(html).toContain('Warnhinweise (1)');
    expect(html).toContain(GEBUCHT_VOR);
    expect(html).toContain('<span class="whitespace-nowrap">06.07.2026 – 10.07.2026</span>');
    expect(html).toContain(GEBUCHT_NACH);
  });

  it('lässt eine offene Doppelung einen Hinweis, keinen Alarm', () => {
    const html = karte({ ...KONTEXT, warnungen: [`${OFFEN_TEXT} Urlaub, 06.07.2026 – 10.07.2026.`] });

    expect(html).toContain('<div role="status" data-testid="approval-context-warnings"');
    expect(html).toContain(OFFEN_TEXT);
    expect(html).not.toContain(GEBUCHT_NACH);
  });

  it('gibt dem Sperr-Hinweis die id, die aria-describedby des Genehmigen-Knopfs nennt', () => {
    const html = renderToStaticMarkup(
      <InlineAlert id="approval-gesperrt-hinweis" variant="danger" data-testid="approval-gesperrt-hinweis">
        Genehmigung nicht möglich
      </InlineAlert>
    );

    // Whitespace before id= keeps data-testid from satisfying the lookup.
    expect(html).toMatch(/^<div(?=[^>]*\srole="alert")(?=[^>]*\sid="approval-gesperrt-hinweis")/);
  });

  it('dokumentiert Anlage-Sperre und gesperrte Genehmigung in helpContent.ts', () => {
    const entry = MODULE_GUIDES.find((g) => g.route === '/antraege');
    const joined = `${entry?.description} ${(entry?.steps ?? []).join(' ')}`;

    expect(joined).toContain('einmal abwesend');
    expect(joined).toContain('Überschneidung');
    expect(joined).toContain('Genehmigung nicht möglich');
  });
});
