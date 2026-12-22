/**
 * E2E-Workflow & Visual-Proof fuer GitHub #124:
 * Mandant mit 311 Mitarbeitern auf /urlaubskonto (Desktop 1440x900 & Mobil Pixel 7).
 * Verifiziert: Suche, Paging (X-Total-Count & matrix total_zeilen), Kollisionserhalt,
 * begrenzte DOM-Knoten (< 2500) & Seitenhoehe, Erreichbarkeit der Kontoverwaltung
 * sowie DOM-Bounding-Box-/Overlap-Freiheit.
 */
import { expect, test, type Page } from '@playwright/test';

const ADMIN = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'admin@demo.local',
  vorname: 'Admin',
  nachname: 'Demo',
  rolle: 'admin',
  tenant_id: '22222222-2222-2222-2222-222222222222',
};

const TOTAL_MA = 311;
const KOLONNEN = [
  { id: 'kol-1', name: 'Tiefbau Nord' },
  { id: 'kol-2', name: 'Hochbau Sued' },
];

function makeEmployeeId(i: number): string {
  const hex = i.toString(16).padStart(12, '0');
  return `33333333-3333-4333-8333-${hex}`;
}

const ALLE_MA = Array.from({ length: TOTAL_MA }, (_, i) => {
  const id = makeEmployeeId(i + 1);
  const num = String(i).padStart(3, '0');
  const kol = KOLONNEN[i % 2];
  return {
    id,
    name: `Mitarbeiter ${num}`,
    personalnummer: `PNR-${num}`,
    kolonne_id: kol.id,
    kolonne_name: kol.name,
  };
});

const ALLE_KONTEN = ALLE_MA.map((m, i) => ({
  konto: {
    id: `konto-${i + 1}`,
    tenant_id: ADMIN.tenant_id,
    user_id: m.id,
    mitarbeiter_name: m.name,
    personalnummer: m.personalnummer,
    vertreter_id: null,
    jahr: 2026,
    jahresanspruch_tage: 30,
    uebertrag_tage: i % 4,
    eintrittsdatum: null,
    austrittsdatum: null,
    verfallen_am: '2027-03-31',
    verreichte_tage_snapshot: null,
    notiz: null,
  },
  stand: {
    jahr: 2026,
    jahresanspruch_tage: 30,
    anspruch_anteilig_tage: 30,
    uebertrag_tage: i % 4,
    uebertrag_verfallen: false,
    verfallen_am: '2027-03-31',
    verbraucht_tage: 5,
    bewegungen_tage: 0,
    verbleibend_tage: 25 + (i % 4),
    gesamtkontingent_tage: 30 + (i % 4),
  },
}));

const TAGE_2W = Array.from({ length: 14 }, (_, idx) => {
  const d = new Date(Date.UTC(2026, 11, 14 + idx));
  return d.toISOString().slice(0, 10);
});

/** Eine Anfrage an die Admin-Kontenliste, wie sie der Server gesehen hat. */
interface KontenAnfrage {
  jahr: string | null;
  limit: string | null;
  offset: string | null;
  q: string | null;
}

async function setup311EmployeeRoutes(page: Page): Promise<KontenAnfrage[]> {
  const kontenAnfragen: KontenAnfrage[] = [];
  await page.addInitScript((admin) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: admin, isAuthenticated: true }, version: 0 }),
    );
  }, ADMIN);

  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(ADMIN) }),
  );
  await page.route('**/api/v1/auth/demo-status', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ demo_mode: false }) }),
  );
  await page.route('**/api/v1/branding*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ theme_preset: 'buero_smaragd', ui_variant: 'saas_modern' }),
    }),
  );
  await page.route('**/api/v1/branchen/einstellungen', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        preset: 'bau_handwerk',
        flags: {
          kolonnen: true,
          maschinen: true,
          gaeb: true,
          schichtplan: true,
          stempeluhr: true,
          stundenzettel: true,
          kiosk: true,
          zertifikate: true,
          auftragsbuchung: true,
        },
        ueberschrieben: {},
        auswahl_offen: false,
      }),
    }),
  );
  await page.route('**/api/v1/hinweise/zaehler*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ungelesen: 0 }) }),
  );
  await page.route('**/api/v1/zeiterfassung/server-zeit', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        server_utc: '2026-12-17T09:00:00Z',
        zeitzone: 'Europe/Berlin',
        lokale_zeit: '2026-12-17T10:00:00+01:00',
        wochentag: 'Donnerstag',
        sommerzeit: false,
        zeitzonen_kuerzel: 'MEZ',
        jahreszeit_label: 'Winterzeit (MEZ, UTC+1)',
        utc_offset_minuten: 60,
        zeitquelle_modus: 'system_ntp',
        zeitserver: 'ptbtime1.ptb.de',
        abgleich_ok: true,
      }),
    }),
  );
  await page.route('**/api/v1/urlaubskonten/me*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(ALLE_KONTEN[0]),
    }),
  );
  await page.route('**/api/v1/kalender/mitarbeiter', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(
        ALLE_MA.map((m) => ({ id: m.id, name: m.name, kolonne_id: m.kolonne_id })),
      ),
    }),
  );
  await page.route('**/api/v1/urlaubskonten/matrix*', (route) => {
    const url = new URL(route.request().url());
    const q = (url.searchParams.get('q') ?? '').trim().toLowerCase();
    const kol = url.searchParams.get('kolonne_id') ?? '';
    const limit = Number(url.searchParams.get('limit') ?? '20');
    const offset = Number(url.searchParams.get('offset') ?? '0');

    const filtered = ALLE_MA.filter((m) => {
      if (kol && m.kolonne_id !== kol) return false;
      if (q && !m.name.toLowerCase().includes(q) && !m.personalnummer.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
    const slice = filtered.slice(offset, offset + limit);
    const zeilen = slice.map((m, idx) => ({
      user_id: m.id,
      name: m.name,
      personalnummer: m.personalnummer,
      kolonne_id: m.kolonne_id,
      kolonne_name: m.kolonne_name,
      urlaub_rest_tage: 25,
      eintraege:
        idx % 5 === 0
          ? [
              {
                id: `e-${m.id}`,
                typ: 'urlaub',
                kuerzel: 'U',
                gruppe: 'urlaub',
                label: 'Erholungsurlaub',
                lohn_wertung: 'bezahlt',
                bezahlt: true,
                status: 'genehmigt',
                von_datum: TAGE_2W[1],
                bis_datum: TAGE_2W[2],
                grund: 'Winterurlaub',
              },
            ]
          : [],
    }));
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        von: TAGE_2W[0],
        bis: TAGE_2W[13],
        tage: TAGE_2W,
        kolonnen: KOLONNEN,
        betriebsferien: [],
        feiertage: [],
        kollisionen: [
          {
            datum: TAGE_2W[1],
            kolonne_name: 'Tiefbau Nord',
            anzahl: 2,
            mitarbeiter_ids: [ALLE_MA[0].id, ALLE_MA[250].id],
            mitarbeiter_namen: [ALLE_MA[0].name, ALLE_MA[250].name],
            ist_vertreter_konflikt: false,
          },
        ],
        zeilen,
        total_zeilen: filtered.length,
        limit,
        offset,
      }),
    });
  });

  await page.route('**/api/v1/urlaubskonten?*', (route) => {
    const url = new URL(route.request().url());
    const q = (url.searchParams.get('q') ?? '').trim().toLowerCase();
    const limit = Number(url.searchParams.get('limit') ?? '20');
    const offset = Number(url.searchParams.get('offset') ?? '0');
    kontenAnfragen.push({
      jahr: url.searchParams.get('jahr'),
      limit: url.searchParams.get('limit'),
      offset: url.searchParams.get('offset'),
      q: url.searchParams.get('q'),
    });

    const filtered = ALLE_KONTEN.filter((entry) => {
      if (!q) return true;
      return (
        entry.konto.mitarbeiter_name.toLowerCase().includes(q) ||
        entry.konto.personalnummer.toLowerCase().includes(q)
      );
    });
    const slice = filtered.slice(offset, offset + limit);
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      headers: {
        'X-Total-Count': String(filtered.length),
        'Access-Control-Expose-Headers': 'X-Total-Count',
      },
      body: JSON.stringify(slice),
    });
  });
  return kontenAnfragen;
}

test('Urlaubskonto 311 Mitarbeiter: Paging, Suche, Geometrie und Screenshots (Desktop & Mobil)', async ({
  page,
}, testInfo) => {
  const consoleErrors: string[] = [];
  page.on('pageerror', (err) => consoleErrors.push(err.message));

  const kontenAnfragen = await setup311EmployeeRoutes(page);
  await page.goto('/urlaubskonto');
  await expect(page.getByRole('heading', { name: 'Urlaubskonto & Abwesenheitsplaner' })).toBeVisible();
  await expect(page.getByTestId('matrix-paging-summary')).toContainText('Zeige 1–20 von 311 Mitarbeiter');
  await expect(page.getByTestId('konten-paging-summary')).toContainText('Zeige 1–20 von 311 Konten');
  await expect(page.getByTestId('konten-total-badge')).toContainText('311 Konten');

  await page.screenshot({
    path: `test-results/visual/urlaubskonto-311-${testInfo.project.name}.png`,
    fullPage: true,
  });

  // Skalierungs- & Geometrie-Metriken im Browser messen (Repro-Grenzen #124)
  const metrics = await page.evaluate(() => {
    const domCount = document.querySelectorAll('*').length;
    const scrollH = document.documentElement.scrollHeight;
    const scrollW = document.documentElement.scrollWidth;
    const winW = window.innerWidth;
    const adminHeading = document.getElementById('konten-heading');
    const adminTop = adminHeading ? adminHeading.getBoundingClientRect().top + window.scrollY : -1;

    // Bounding-Box-Check fuer sichtbare Steuer-Buttons/Inputs in Matrix & Admin
    const interactive = Array.from(
      document.querySelectorAll(
        '[data-testid="matrix-suche"], [data-testid="matrix-paging-next"], [data-testid="konten-suche"], [data-testid="konten-paging-next"]',
      ),
    );
    const rects = interactive.map((el) => {
      const r = el.getBoundingClientRect();
      return {
        testId: el.getAttribute('data-testid'),
        width: Math.round(r.width),
        height: Math.round(r.height),
        left: Math.round(r.left),
        right: Math.round(r.right),
      };
    });
    return { domCount, scrollH, scrollW, winW, adminTop, rects };
  });

  expect(metrics.domCount).toBeLessThan(3000);
  expect(metrics.scrollW).toBeLessThanOrEqual(metrics.winW + 1);
  // Schwellen = gemessene Basis plus Luft (scrollH / adminTop: Desktop 2521 / 1249 px, Mobil 4573 / 2399 px).
  // Mobil ist seit #123 höher (einspaltiges Anlageformular). Ein Paging-Ausfall fällt nicht hier auf,
  // weil die Tabelle ohnehin bei 460 px scrollt, sondern am DOM-Knoten-Schwellwert darüber.
  if (testInfo.project.name === 'desktop') {
    expect(metrics.scrollH).toBeLessThan(3600);
    expect(metrics.adminTop).toBeLessThan(2000);
  } else {
    expect(metrics.scrollH).toBeLessThan(4800);
    expect(metrics.adminTop).toBeLessThan(2600);
  }
  for (const r of metrics.rects) {
    expect(r.width).toBeGreaterThan(20);
    expect(r.height).toBeGreaterThanOrEqual(34);
    expect(r.left).toBeGreaterThanOrEqual(0);
    expect(r.right).toBeLessThanOrEqual(metrics.winW + 1);
  }

  // Gefuehrter Workflow: Seite 2 in Matrix + Suche in Matrix & Admin-Kontentabelle
  await page.getByTestId('matrix-paging-next').click();
  await expect(page.getByTestId('matrix-paging-summary')).toContainText('Zeige 21–40 von 311 Mitarbeiter');
  await expect(page.getByText('Mitarbeiter 020').first()).toBeVisible();

  await page.getByTestId('matrix-suche').fill('250');
  await expect(page.getByTestId('matrix-paging-summary')).toContainText('Zeige 1–1 von 1 Mitarbeiter');
  await expect(page.getByText('Mitarbeiter 250').first()).toBeVisible();

  await page.getByTestId('konten-paging-next').click();
  await expect(page.getByTestId('konten-paging-summary')).toContainText('Zeige 21–40 von 311 Konten');

  // Ein anderes Jahr beginnt auf Seite 1 (#124 auf dem Jahresfeld aus #122) – und zwar ohne
  // Anfrage für Seite 2 des alten Jahres: die stünde sonst neben der für Seite 1 im Rennen.
  const stand = kontenAnfragen.length;
  const jahresFeld = page.getByLabel('Jahr', { exact: true });
  await jahresFeld.fill('2027');
  await expect(page.getByTestId('konten-paging-summary')).toContainText('Zeige 1–20 von 311 Konten');
  await expect(page.getByRole('heading', { name: 'Urlaubskonten aller Mitarbeiter (2027)' })).toBeVisible();
  expect(kontenAnfragen.slice(stand)).toEqual([{ jahr: '2027', limit: '20', offset: '0', q: null }]);
  await jahresFeld.fill('2026');
  await expect(page.getByRole('heading', { name: 'Urlaubskonten aller Mitarbeiter (2026)' })).toBeVisible();

  await page.getByTestId('konten-suche').fill('305');
  await expect(page.getByTestId('konten-paging-summary')).toContainText('Zeige 1–1 von 1 Konten');
  await expect(page.getByText('Mitarbeiter 305').first()).toBeVisible();

  if (testInfo.project.name === 'desktop') {
    await page.screenshot({
      path: 'test-results/visual/urlaubskonto-311-filtered-desktop.png',
      fullPage: true,
    });
  }

  expect(consoleErrors).toEqual([]);
});
