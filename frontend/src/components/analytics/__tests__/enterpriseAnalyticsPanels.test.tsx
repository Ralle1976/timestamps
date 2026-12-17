/**
 * Unit-Tests fuer die Enterprise-Analytics-Panels (Feldzeit, DSGVO, Betriebsstatistik,
 * EFZG->42d-Banner, Mitarbeiter-Leistungsnachweis) sowie AnalyticsPage-Tab-Struktur.
 */
import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { EfzgUeberwachungBanner } from '../EfzgUeberwachungBanner';
import { LeistungsnachweisMitarbeiterListe } from '../LeistungsnachweisMitarbeiterListe';
import type {
  EfzgUeberwachungBlock,
  LeistungsnachweisMitarbeiterResponse,
} from '../../../services/enterpriseAnalyticsService';
import { AnalyticsPage } from '../../../pages/AnalyticsPage';
import * as analyticsExports from '../index';

vi.mock('../../../hooks', async () => {
  const actual = await vi.importActual<typeof import('../../../hooks')>('../../../hooks');
  return {
    ...actual,
    useAuth: () => ({
      user: { id: 'admin-1', name: 'Admin Test', email: 'admin@example.com', rolle: 'admin' },
      isAdmin: true,
      isKolonnenführer: false,
      isLoading: false,
    }),
  };
});

describe('EfzgUeberwachungBanner', () => {
  it('rendert nichts wenn keine relevanten Mitarbeiter vorliegen', () => {
    const html = renderToStaticMarkup(
      <EfzgUeberwachungBanner
        ueberwachung={{
          stichtag: '2026-12-17',
          schwelle_kalendertage: 42,
          rollierendes_fenster_monate: 12,
          warnung_ab_rest_tagen: 7,
          mitarbeiter: [
            {
              user_id: 'u-ok',
              name: 'Gesund',
              personalnummer: '100',
              status: 'ok',
              aktuell_krank: false,
              aktuelle_strecke_tage: 3,
              aktuelle_strecke_von: null,
              aktuelle_strecke_bis: null,
              kumulierte_tage_12m: 3,
              massgebliche_tage: 3,
              rest_lfz_tage: 39,
              tage_ueber_lfz: 0,
              lfz_ueberschritten: false,
              uebergang_k_zu_k0_datum: null,
              uebergang_typ: null,
              offene_umstellung_k_zu_k0: false,
              episoden_12m: 1,
              hinweis: 'Alles normal',
            },
          ],
          summe: { ueberschritten: 0, kritisch: 0, umstellung_noetig: 0, ueberwacht_mitarbeiter: 1, aktuell_krank: 0 },
        }}
      />
    );
    expect(html).toBe('');
  });

  it('rendert EFZG-Ueberschreitung >42 Tage inkl. K->K0 Hinweis', () => {
    const block: EfzgUeberwachungBlock = {
      stichtag: '2026-12-17',
      schwelle_kalendertage: 42,
      rollierendes_fenster_monate: 12,
      warnung_ab_rest_tagen: 7,
      mitarbeiter: [
        {
          user_id: 'u-1',
          name: 'Klaus Becker',
          personalnummer: '1042',
          status: 'ueberschritten',
          aktuell_krank: true,
          aktuelle_strecke_tage: 49,
          aktuelle_strecke_von: '2026-10-30',
          aktuelle_strecke_bis: '2026-12-17',
          kumulierte_tage_12m: 52,
          massgebliche_tage: 49,
          rest_lfz_tage: 0,
          tage_ueber_lfz: 7,
          lfz_ueberschritten: true,
          uebergang_k_zu_k0_datum: '2026-12-11',
          uebergang_typ: 'erreicht',
          offene_umstellung_k_zu_k0: true,
          episoden_12m: 2,
          hinweis: 'EFZG-6-Wochen-Grenze überschritten: ab 2026-12-11 Umstellung K -> K0 prüfen.',
        },
      ],
      summe: { ueberwacht_mitarbeiter: 1, ueberschritten: 1, kritisch: 0, umstellung_noetig: 1, aktuell_krank: 1 },
    };
    const html = renderToStaticMarkup(<EfzgUeberwachungBanner ueberwachung={block} />);
    expect(html).toContain('Klaus Becker');
    expect(html).toContain('49 / 42 Tage');
    expect(html).toContain('K→K0: 2026-12-11');
    expect(html).toContain('Umstellung offen');
  });
});

describe('LeistungsnachweisMitarbeiterListe', () => {
  it('rendert Mitarbeiter-Perspektive inkl. Auftragsaufschluesselung', () => {
    const daten: LeistungsnachweisMitarbeiterResponse = {
      zeitraum: { von: '2026-12-01', bis: '2026-12-17' },
      perspektive: 'mitarbeiter',
      bereich: 'laufend',
      modus: 'detail',
      finanzen_sichtbar: true,
      bmf_aktualitaet: {
        status: 'bestaetigt',
        bezugsdatum: '2026-12-17',
        bezugsjahr: 2026,
        bestaetigt: true,
        geladen: true,
        veraltet: false,
        warnung: '',
        hinweis: 'BMF 2026 bestätigt',
        stand_jahr: 2026,
        bmf_schreiben_datum: '2025-12-05',
        stand_datum: '2025-12-05',
        gueltig_ab: '2026-01-01',
        quelle_url: 'https://www.bundesfinanzministerium.de/',
        quelle_hinweis: 'BMF 2026',
        quelle_typ: 'fixture',
        kennung: 'std-2026',
        pruefsumme: 'abc',
        bestaetigt_am: '2026-12-01T10:00:00Z',
        bestaetigt_von: 'Admin',
        jahre: [],
        abschnitte: [],
        fallback: false,
      },
      auswaehlbare_mitarbeiter: [],
      mitarbeiter: [
        {
          user_id: 'ma-1',
          name: 'Max Mustermann',
          personalnummer: '201',
          kolonne_name: 'Kolonne Nord',
          auftraege_anzahl: 1,
          buchungen_anzahl: 5,
          ist_stunden: 40,
          produktiv_stunden: 36,
          unproduktiv_stunden: 4,
          produktivitaet_prozent: 90,
          fahrtzeit_stunden: 3.5,
          kilometer: 120,
          vma_eur: 28,
          uebernachtungen: 0,
          uebernachtung_eur: 0,
          soll_stunden: 38,
          arbeitszeit_ist_stunden: 40,
          saldo_stunden: 2,
          ueberstunden_stunden: 2,
          lohnkosten_eur: 1450,
          auftraege: [
            {
              auftrag_id: 'auf-1',
              nummer: 'A-100',
              name: 'Dachsanierung Kita',
              kunde: 'Stadt Musterstadt',
              ist_stunden: 40,
              produktiv_stunden: 36,
              unproduktiv_stunden: 4,
              fahrtzeit_stunden: 3.5,
              kilometer: 120,
              vma_eur: 28,
              uebernachtungen: 0,
              uebernachtung_eur: 0,
              lohnkosten_eur: 1450,
              buchungen_anzahl: 5,
            },
          ],
        },
      ],
      summe: {
        mitarbeiter: 1,
        auftraege_zuordnungen: 1,
        ist_stunden: 40,
        produktiv_stunden: 36,
        unproduktiv_stunden: 4,
        produktivitaet_prozent: 90,
        fahrtzeit_stunden: 3.5,
        kilometer: 120,
        vma_eur: 28,
        uebernachtungen: 0,
        uebernachtung_eur: 0,
        ueberstunden_stunden: 2,
        lohnkosten_eur: 1450,
      },
    };
    const html = renderToStaticMarkup(<LeistungsnachweisMitarbeiterListe daten={daten} modus="detail" />);
    expect(html).toContain('Max Mustermann');
    expect(html).toContain('A-100 · Dachsanierung Kita');
    expect(html).toContain('90.0 %');
  });
});

describe('AnalyticsPage Enterprise Tabs & Buyer-Veto', () => {
  it('zeigt Zeitkarte-, Gesamtuebersicht-, Feldzeit-, Betriebsstatistik- und DSGVO-Tabs mit data-testid ohne Vertriebskarte oder Entwicklertext', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <AnalyticsPage />
      </MemoryRouter>
    );
    expect(html).toContain('analytics-tab-zeitkarte');
    expect(html).toContain('analytics-tab-uebersicht');
    expect(html).toContain('analytics-tab-feldzeit');
    expect(html).toContain('analytics-tab-betriebsstatistik');
    expect(html).toContain('analytics-tab-dsgvo');
    expect(html).toContain('flex-wrap gap-1');
    expect(Object.keys(analyticsExports)).not.toContain('ZielgruppenPortfolioCard');
    for (const intern of ['Gemma 3', 'Ollama', 'Halluzination', 'GoBD-Tabellen', 'zielgruppen-portfolio-card']) {
      expect(html).not.toContain(intern);
    }
  });
});
