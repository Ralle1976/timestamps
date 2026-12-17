/**
 * Rot-vor-Gruen Regressionstests fuer GitHub #66:
 * - BetriebsstatistikPanel mit plan_erfuellung_prozent: null (leere Plandaten)
 * - Alle Analytics-Schwesterpanels gegen leere/partielle/null-Payloads
 * - Request-Sequenz-/Abort-Guard gegen Race-Conditions
 */
import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { ArbeitsnachweisPanel } from '../ArbeitsnachweisPanel';
import { BetriebsstatistikPanel } from '../BetriebsstatistikPanel';
import { DsgvoKonformitaetPanel } from '../DsgvoKonformitaetPanel';
import { FehlzeitenStatistikPanel } from '../FehlzeitenStatistikPanel';
import { FeldzeitStatistikPanel } from '../FeldzeitStatistikPanel';
import { OsmRouteTimelineViewer } from '../OsmRouteTimelineViewer';
import { ZeitkartePanel } from '../ZeitkartePanel';
import {
  createRequestGuard,
  formatFixedOrDash,
  isAbortError,
  safeArray,
  safeNumber,
} from '../analyticsPanelGuards';
import type { BetriebsstatistikResponse } from '../../../services/enterpriseAnalyticsService';
import type { ArbeitsnachweisResponse } from '../../../services/analyticsService';

vi.mock('../../../hooks', async () => {
  const actual = await vi.importActual<typeof import('../../../hooks')>('../../../hooks');
  return {
    ...actual,
    useAuth: () => ({
      user: { id: 'admin-1', name: 'Admin Test', email: 'admin@example.com', rolle: 'admin' },
      isAdmin: true,
      isKolonnenführer: false,
      canStampTime: true,
      isLoading: false,
    }),
  };
});

describe('BetriebsstatistikPanel Null-Safety (#66)', () => {
  it('stuerzt bei plan_erfuellung_prozent: null nicht ab und zeigt Fallback statt .toFixed()', () => {
    const datenOhnePlan: BetriebsstatistikResponse = {
      zeitraum: { von: '2026-01-01', bis: '2026-12-17' },
      finanzen_sichtbar: false,
      auswaehlbare_mitarbeiter: [],
      uebersicht: {
        mitarbeiter_anzahl: 2,
        mitarbeiter_aktiv: 2,
        kalender_soll_stunden: 160,
        plan_soll_stunden: 0,
        einsatz_plan_stunden: 0,
        schicht_plan_stunden: 0,
        stempel_ist_stunden: 140,
        plan_ist_abweichung_stunden: 140,
        plan_erfuellung_prozent: null,
        auftrags_ist_stunden: 120,
        produktiv_stunden: 90,
        unproduktiv_stunden: 30,
        produktivitaets_quote_prozent: 75,
        zeitkonto_saldo_stunden: 4,
        zeitkonto_rueckstellung_eur: null,
        urlaub_rest_tage: 12.5,
        urlaub_rueckstellung_eur: null,
        rueckstellung_gesamt_eur: null,
      },
      kolonnen: [
        {
          kolonne_id: 'k-1',
          name: 'Kolonne A',
          mitarbeiter_anzahl: 2,
          kalender_soll_stunden: 160,
          plan_soll_stunden: 0,
          stempel_ist_stunden: 140,
          plan_ist_abweichung_stunden: 140,
          plan_erfuellung_prozent: null,
          auftrags_ist_stunden: 120,
          produktiv_stunden: 90,
          unproduktiv_stunden: 30,
          produktivitaets_quote_prozent: 75,
        },
      ],
      monatsverlauf: [],
    };

    const html = renderToStaticMarkup(<BetriebsstatistikPanel initialDaten={datenOhnePlan} />);
    expect(html).toContain('Plan-SOLL vs. Stempel-IST');
    expect(html).toContain('keine Plandaten');
    expect(html).toContain('Kolonne A');
    expect(html).not.toContain('NaN');
    expect(html).not.toContain('null%');
  });

  it('ueberlebt komplett leeres/partielles Payload ohne Absturz', () => {
    const partial = {} as unknown as BetriebsstatistikResponse;
    const html = renderToStaticMarkup(<BetriebsstatistikPanel initialDaten={partial} />);
    expect(html).toContain('betriebsstatistik-panel');
    expect(html).not.toContain('NaN');
  });
});

describe('Schwester-Panels Null-/Partial-Payload-Haertung (#66)', () => {
  it('ArbeitsnachweisPanel stuerzt bei partiellem Payload nicht ab und zeigt efzg_hinweise', () => {
    const partial = {} as unknown as ArbeitsnachweisResponse;
    const htmlPartial = renderToStaticMarkup(<ArbeitsnachweisPanel initialDaten={partial} />);
    expect(htmlPartial).toContain('arbeitsnachweis-panel');
    expect(htmlPartial).not.toContain('NaN');

    const mitEfzg: ArbeitsnachweisResponse = {
      zeitraum: { von: '2026-01-01', bis: '2026-02-15' },
      rolle_hinweis: null,
      auswaehlbare_mitarbeiter: [],
      mitarbeiter: [],
      summe: {
        mitarbeiter: 1,
        soll_stunden: 160,
        ist_stunden: 0,
        saldo_stunden: -160,
        urlaub_stunden: 0,
        krank_stunden: 160,
        nacht_stunden: 0,
        sonntag_stunden: 0,
        feiertag_stunden: 0,
        arbzg_verstoesse: 0,
        compliance_status: 'gruen',
      },
      efzg_hinweise: [
        {
          user_id: 'u-1',
          name: 'Anna Bau',
          krank_kalendertage: 46,
          ueber_42_tage: true,
          hinweis: 'EFZG >42d',
        },
      ],
    };
    const htmlEfzg = renderToStaticMarkup(<ArbeitsnachweisPanel initialDaten={mitEfzg} />);
    expect(htmlEfzg).toContain('Anna Bau: 46 T');
    expect(htmlEfzg).toContain('Prüfung nötig');
  });

  it('DsgvoKonformitaetPanel stuerzt bei partiellem Payload nicht ab', () => {
    const partial = {} as never;
    const html = renderToStaticMarkup(<DsgvoKonformitaetPanel initialDaten={partial} />);
    expect(html).toContain('dsgvo-konformitaet-panel');
    expect(html).not.toContain('NaN');
  });

  it('FehlzeitenStatistikPanel stuerzt bei partiellem Payload nicht ab', () => {
    const partial = {} as never;
    const html = renderToStaticMarkup(<FehlzeitenStatistikPanel initialDaten={partial} />);
    expect(html).toContain('fehlzeiten-panel');
    expect(html).not.toContain('NaN');
  });

  it('FeldzeitStatistikPanel stuerzt bei partiellem Payload nicht ab', () => {
    const partial = {} as never;
    const html = renderToStaticMarkup(<FeldzeitStatistikPanel initialDaten={partial} />);
    expect(html).toContain('feldzeit-panel');
    expect(html).not.toContain('NaN');
  });

  it('ZeitkartePanel stuerzt bei partiellem Payload nicht ab', () => {
    const partial = { zusammenfassung: {} } as never;
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <ZeitkartePanel
          zeitraum="monat"
          onZeitraumChange={() => {}}
          stichtag="2026-12-17"
          onStichtagChange={() => {}}
          canExport={true}
          exporting={null}
          onExport={() => {}}
          initialDaten={partial}
        />
      </MemoryRouter>
    );
    expect(html).toContain('Wochenzeitkarte');
    expect(html).not.toContain('NaN');
  });

  it('OsmRouteTimelineViewer stuerzt bei partiellem Payload nicht ab', () => {
    const partial = {} as never;
    const html = renderToStaticMarkup(<OsmRouteTimelineViewer initialDaten={partial} />);
    expect(html).toContain('osm-route-timeline-viewer');
    expect(html).not.toContain('NaN');
  });
});

describe('analyticsPanelGuards (Race-Condition & Abort-Guard)', () => {
  it('bricht veraltete Requests per AbortSignal ab und entwertet spaete Antworten', () => {
    const guard = createRequestGuard();
    const t1 = guard.next();
    expect(t1.signal.aborted).toBe(false);
    expect(t1.isCurrent()).toBe(true);

    const t2 = guard.next();
    expect(t1.signal.aborted).toBe(true);
    expect(t1.isCurrent()).toBe(false);
    expect(t2.signal.aborted).toBe(false);
    expect(t2.isCurrent()).toBe(true);

    guard.abort();
    expect(t2.signal.aborted).toBe(true);
    expect(t2.isCurrent()).toBe(false);
  });

  it('erkennt AbortError / Axios CanceledError und formatiert Zahlen sicher', () => {
    expect(isAbortError(new DOMException('aborted', 'AbortError'))).toBe(true);
    expect(isAbortError({ name: 'CanceledError', code: 'ERR_CANCELED' })).toBe(true);
    expect(isAbortError({ __CANCEL__: true })).toBe(true);
    expect(isAbortError(new Error('Network Error'))).toBe(false);

    expect(safeNumber(null)).toBe(0);
    expect(safeNumber(Number.NaN, 5)).toBe(5);
    expect(safeNumber(42.5)).toBe(42.5);
    expect(formatFixedOrDash(null, 0, '%', 'keine Plandaten')).toBe('keine Plandaten');
    expect(formatFixedOrDash(97.4, 0, '%')).toBe('97%');
    expect(safeArray(null as unknown as string[])).toEqual([]);
    expect(safeArray(['a'])).toEqual(['a']);
  });
});
