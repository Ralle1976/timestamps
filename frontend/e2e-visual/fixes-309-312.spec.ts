/**
 * Browser- und Visual-Proof-Tests für die Frontend-Issues #309, #310, #311, #312:
 * - #309: Antragsliste — Filterwechsel & Aktion während laufender Listenanfrage
 * - #310: Genehmigen-Panel — kein alter Kontext beim Wechsel auf langsamen Kontext
 * - #311: Urlaubskonto — klebende Namenszelle unter saas_modern (und werkbank_klar)
 *   vollständig deckend in Hell und Dunkel
 * - #312: Urlaubskonto — Leer-Hinweis am Smartphone komplett sichtbar + scrollLeft-Reset
 */
import { test, expect, type Page } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import path from 'node:path';
import {
  ADMIN,
  KOLLISIONEN,
  NEBEN_ANTWORTEN,
  ZEILEN,
  konto,
  matrix,
  stand,
} from './fix-125-urlaubskonto-format-fixtures';

const SHOT_DIR = path.join(process.cwd(), 'visual-proof', 'qa-309-312');

function shotPath(name: string): string {
  mkdirSync(SHOT_DIR, { recursive: true });
  return path.join(SHOT_DIR, name);
}

async function seedAuth(page: Page): Promise<void> {
  await page.addInitScript((user) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-proof-refresh');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 }),
    );
  }, ADMIN);
}

test.describe('Issues #309 & #310: Anträge Race-Conditions', () => {
  test('#309: zuletzt gewählter Filter und Zurückziehen gewinnen gegen laufende Listenanfrage', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'Logik-Ablauf einmal auf Desktop');
    await seedAuth(page);

    let offenStatus: 'offen' | 'zurückgezogen' = 'offen';
    const antraegeListe = () => [
      {
        id: '11111111-1111-1111-1111-111111111111',
        user_id: ADMIN.id,
        mitarbeiter_name: 'Alex Admin',
        mitarbeiter_aktiv: true,
        typ: 'urlaub',
        von_datum: '2026-07-06',
        bis_datum: '2026-07-10',
        grund: 'Sommer',
        status: offenStatus,
        created_at: '2026-06-15T09:00:00Z',
      },
      {
        id: '22222222-2222-2222-2222-222222222222',
        user_id: ADMIN.id,
        mitarbeiter_name: 'Alex Admin',
        mitarbeiter_aktiv: true,
        typ: 'urlaub',
        von_datum: '2026-08-03',
        bis_datum: '2026-08-04',
        grund: 'Genehmigt-Test',
        status: 'genehmigt',
        created_at: '2026-06-10T09:00:00Z',
      },
      {
        id: '33333333-3333-3333-3333-333333333333',
        user_id: ADMIN.id,
        mitarbeiter_name: 'Alex Admin',
        mitarbeiter_aktiv: true,
        typ: 'urlaub',
        von_datum: '2026-09-01',
        bis_datum: '2026-09-02',
        grund: 'Abgelehnt-Test',
        status: 'abgelehnt',
        ablehnungsgrund: 'Hochsaison',
        created_at: '2026-06-05T09:00:00Z',
      },
    ];

    let delayGenehmigtMs = 0;
    let delayAlleMs = 0;

    await page.route('**/api/v1/**', async (route) => {
      const req = route.request();
      const url = new URL(req.url());
      const pfad = url.pathname.replace('/api/v1', '');
      const json = (daten: unknown, status = 200) =>
        route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(daten) });

      if (pfad === '/auth/me') return json(ADMIN);
      if (pfad === '/antraege/11111111-1111-1111-1111-111111111111/withdraw' && req.method() === 'PATCH') {
        offenStatus = 'zurückgezogen';
        return json(antraegeListe()[0]);
      }
      if (pfad.startsWith('/antraege/') && pfad.endsWith('/kontext')) {
        return json({
          antrag_id: '11111111-1111-1111-1111-111111111111',
          mitarbeiter_id: ADMIN.id,
          mitarbeiter_name: 'Alex Admin',
          mitarbeiter_aktiv: true,
          ausgeschieden: false,
          beschaeftigungsstatus: 'aktiv',
          antrag_nach_austritt: false,
          urlaubskonto_vorhanden: true,
          jahr: 2026,
          jahresanspruch_tage: 30,
          verbraucht_tage: 5,
          resturlaub_tage: 25,
          beantragte_arbeitstage: 5,
          geschaetzte_stunden: 40,
          resturlaub_nach_genehmigung: 20,
          resturlaub_ueberschritten: false,
          genehmigung_geblockt: false,
          kollisionen: [],
          warnungen: [],
        });
      }
      if (pfad === '/antraege' && req.method() === 'GET') {
        const filter = url.searchParams.get('status_filter');
        if (filter === 'genehmigt' && delayGenehmigtMs > 0) {
          await new Promise((r) => setTimeout(r, delayGenehmigtMs));
        } else if (!filter && !url.searchParams.get('alle') && delayAlleMs > 0) {
          const wait = delayAlleMs;
          delayAlleMs = 0;
          await new Promise((r) => setTimeout(r, wait));
        }
        const alle = antraegeListe();
        const gefiltert = filter ? alle.filter((a) => a.status === filter) : alle;
        return json(gefiltert);
      }
      return json(pfad in NEBEN_ANTWORTEN ? NEBEN_ANTWORTEN[pfad] : []);
    });

    await page.goto('/antraege');
    const select = page.getByLabel('Status filtern');
    await expect(page.getByTestId('antrag-card-11111111-1111-1111-1111-111111111111')).toBeVisible();

    // 1. Filterwechsel während laufender Listenanfrage: "abgelehnt" muss gegen verzögertes "genehmigt" gewinnen.
    delayGenehmigtMs = 600;
    await select.selectOption('genehmigt');
    await select.selectOption('abgelehnt');
    await expect(select).toHaveValue('abgelehnt');
    await expect(page.getByTestId('antrag-card-33333333-3333-3333-3333-333333333333')).toBeVisible();
    // Nach Ablauf der Verzögerung darf der alte Filter nicht zurückspringen.
    await page.waitForTimeout(700);
    await expect(select).toHaveValue('abgelehnt');
    await expect(page.getByTestId('antrag-card-33333333-3333-3333-3333-333333333333')).toBeVisible();

    // 2. Zurückziehen während laufender Listenanfrage: Stand nach dem PATCH muss sichtbar sein.
    delayGenehmigtMs = 0;
    await select.selectOption('');
    const cardOpen = page.getByTestId('antrag-card-11111111-1111-1111-1111-111111111111');
    await expect(cardOpen).toBeVisible();

    await cardOpen.getByRole('button', { name: 'Zurückziehen' }).click();
    await select.selectOption('genehmigt');
    delayAlleMs = 600;
    await select.selectOption('');
    // Während der noch laufenden Listenanfrage wird der offene Antrag zurückgezogen.
    await cardOpen.getByRole('button', { name: 'Ja, zurückziehen' }).click();

    await expect(cardOpen).toContainText('Zurückgezogen');
    await expect(cardOpen.getByRole('button', { name: 'Zurückziehen' })).toHaveCount(0);
  });

  test('#310: Genehmigen-Panel zeigt beim Wechsel während des Ladens nie Namen, Umfang oder Sperre des vorigen Antrags', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'Logik-Ablauf einmal auf Desktop');
    await seedAuth(page);

    const ANTRAG_A = {
      id: 'aaaa1111-1111-1111-1111-111111111111',
      user_id: '22345678-1234-1234-1234-123456789002',
      mitarbeiter_name: 'E2E Test',
      mitarbeiter_aktiv: true,
      typ: 'urlaub',
      von_datum: '2032-05-05',
      bis_datum: '2032-05-05',
      grund: 'Gesperrt',
      status: 'offen',
      created_at: '2026-06-15T09:00:00Z',
    };
    const ANTRAG_B = {
      id: 'bbbb2222-2222-2222-2222-222222222222',
      user_id: '22345678-1234-1234-1234-123456789003',
      mitarbeiter_name: 'QA qa-mit',
      mitarbeiter_aktiv: true,
      typ: 'urlaub',
      von_datum: '2032-06-10',
      bis_datum: '2032-06-11',
      grund: 'Frei',
      status: 'offen',
      created_at: '2026-06-16T09:00:00Z',
    };

    let releaseBKontext!: () => void;
    const bKontextGate = new Promise<void>((res) => {
      releaseBKontext = res;
    });

    await page.route('**/api/v1/**', async (route) => {
      const req = route.request();
      const url = new URL(req.url());
      const pfad = url.pathname.replace('/api/v1', '');
      const json = (daten: unknown) =>
        route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(daten) });

      if (pfad === '/auth/me') return json(ADMIN);
      if (pfad === '/antraege') {
        return json(url.searchParams.get('alle') ? [ANTRAG_A, ANTRAG_B] : []);
      }
      if (pfad === `/antraege/${ANTRAG_A.id}/kontext`) {
        return json({
          antrag_id: ANTRAG_A.id,
          mitarbeiter_id: ANTRAG_A.user_id,
          mitarbeiter_name: 'E2E Test',
          mitarbeiter_aktiv: true,
          ausgeschieden: false,
          beschaeftigungsstatus: 'aktiv',
          antrag_nach_austritt: false,
          urlaubskonto_vorhanden: true,
          jahr: 2032,
          jahresanspruch_tage: 30,
          verbraucht_tage: 2,
          resturlaub_tage: 28,
          beantragte_arbeitstage: 1,
          geschaetzte_stunden: 8,
          resturlaub_nach_genehmigung: 27,
          resturlaub_ueberschritten: false,
          genehmigung_geblockt: true,
          kollisionen: [],
          warnungen: ['Antrag überschneidet sich mit bereits genehmigter Abwesenheit: Urlaub, 05.05.2032 – 05.05.2032. Eine Genehmigung ist nicht möglich.'],
        });
      }
      if (pfad === `/antraege/${ANTRAG_B.id}/kontext`) {
        await bKontextGate;
        return json({
          antrag_id: ANTRAG_B.id,
          mitarbeiter_id: ANTRAG_B.user_id,
          mitarbeiter_name: 'QA qa-mit',
          mitarbeiter_aktiv: true,
          ausgeschieden: false,
          beschaeftigungsstatus: 'aktiv',
          antrag_nach_austritt: false,
          urlaubskonto_vorhanden: true,
          jahr: 2032,
          jahresanspruch_tage: 30,
          verbraucht_tage: 0,
          resturlaub_tage: 30,
          beantragte_arbeitstage: 2,
          geschaetzte_stunden: 16,
          resturlaub_nach_genehmigung: 28,
          resturlaub_ueberschritten: false,
          genehmigung_geblockt: false,
          kollisionen: [],
          warnungen: [],
        });
      }
      return json(pfad in NEBEN_ANTWORTEN ? NEBEN_ANTWORTEN[pfad] : []);
    });

    await page.goto('/antraege');
    const card = page.getByTestId('approval-context-card');
    await expect(card).toContainText('E2E Test');
    await expect(page.getByTestId('approval-gesperrt-hinweis')).toBeVisible();
    await expect(page.getByTestId('approval-umfang')).toContainText('1,0');

    // Wechsel auf Antrag B, dessen Kontext noch hängt.
    await page.locator('#approval-select').selectOption(ANTRAG_B.id);

    // Während des Ladens: Name von B, KEIN alter Name A, KEIN alter Umfang, KEIN falscher Sperr-Hinweis!
    await expect(card).toContainText('QA qa-mit');
    await expect(card).not.toContainText('E2E Test');
    await expect(page.getByTestId('approval-umfang')).toHaveCount(0);
    await expect(page.getByTestId('approval-gesperrt-hinweis')).toHaveCount(0);
    await expect(card).toContainText('Lade Resturlaub, Beschäftigungsstatus und Team-Kollisionen');
    await expect(page.getByTestId('approval-open-confirm-btn')).toBeDisabled();

    // Nach Abschluss des Kontexts: B-Umfang sichtbar, Genehmigen freigegeben.
    releaseBKontext();
    await expect(page.getByTestId('approval-umfang')).toContainText('2,0');
    await expect(page.getByTestId('approval-umfang')).toContainText('16,0');
    await expect(page.getByTestId('approval-gesperrt-hinweis')).toHaveCount(0);
    await expect(page.getByTestId('approval-open-confirm-btn')).toBeEnabled();
  });
});

async function setupUrlaubskontoMock(
  page: Page,
  uiVariant: 'saas_modern' | 'werkbank_klar',
  farbschema: 'hell' | 'dunkel',
  mitLeerJahr2028 = false,
) {
  const VERA_ID = '22345678-1234-1234-1234-123456789005';
  const [admin, anna, erik, ohne] = ZEILEN;
  const kolonnen = Array.from({ length: 9 }, (_, i) => ({
    konto: konto(
      `22345678-1234-1234-1234-${String(900 + i).padStart(12, '0')}`,
      `Kolonne ${String(i + 1).padStart(2, '0')}`,
      String(200 + i),
      true,
    ),
    stand: stand(30, 0, 4 + i * 2),
  }));
  const konten2026 = [
    admin,
    { konto: { ...anna.konto, vertreter_id: VERA_ID, eintrittsdatum: '2024-03-01' }, stand: anna.stand },
    erik,
    ohne,
    ...kolonnen,
  ];

  await page.emulateMedia({ colorScheme: farbschema === 'dunkel' ? 'dark' : 'light' });
  await seedAuth(page);

  await page.route('**/api/v1/**', (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const pfad = url.pathname.replace('/api/v1', '');
    const json = (daten: unknown, kopf: Record<string, string> = {}) =>
      route.fulfill({ status: 200, contentType: 'application/json', headers: kopf, body: JSON.stringify(daten) });

    if (pfad === '/branding') {
      return json({ theme_preset: 'buero_smaragd', ui_variant: uiVariant });
    }
    if (pfad === '/urlaubskonten/me') return json(konten2026[0]);
    if (pfad === '/urlaubskonten/kollisionen') return json(KOLLISIONEN);
    if (pfad === '/urlaubskonten/matrix') return json(matrix(url));
    if (pfad === '/urlaubskonten') {
      const jahr = url.searchParams.get('jahr');
      const q = (url.searchParams.get('q') ?? '').trim().toLowerCase();
      if (mitLeerJahr2028 && jahr === '2028') {
        return json([], { 'X-Total-Count': '0' });
      }
      const gefiltert = q
        ? konten2026.filter(
            (z) =>
              (z.konto.mitarbeiter_name ?? '').toLowerCase().includes(q) ||
              (z.konto.personalnummer ?? '').toLowerCase().includes(q),
          )
        : konten2026;
      return json(gefiltert, { 'X-Total-Count': String(gefiltert.length) });
    }
    if (pfad === '/kalender/mitarbeiter') {
      return json([{ id: VERA_ID, name: 'Vera Vertreterin', kolonne_id: null }]);
    }
    if (pfad === '/auth/me') return json(ADMIN);
    return json(pfad in NEBEN_ANTWORTEN ? NEBEN_ANTWORTEN[pfad] : []);
  });

  await page.goto('/urlaubskonto');
  await expect(page.locator('html')).toHaveAttribute('data-ui-variant', uiVariant);
  await expect(page.locator('html')).toHaveAttribute(
    'data-theme',
    farbschema === 'dunkel' ? 'dark' : 'light',
  );
  await expect(page.getByRole('heading', { name: /Urlaubskonten aller Mitarbeiter/ })).toBeVisible();
}

test.describe('Issues #311 & #312: Urlaubskonto KontenTabelle auf Smartphone', () => {
  for (const uiVariant of ['saas_modern', 'werkbank_klar'] as const) {
    for (const farbschema of ['hell', 'dunkel'] as const) {
      test(`#311: klebende Namenszelle ist deckend unter ${uiVariant} (${farbschema})`, async ({
        page,
      }, testInfo) => {
        test.skip(testInfo.project.name !== 'mobil', 'waagerechter Scroll nur am Smartphone');
        await setupUrlaubskontoMock(page, uiVariant, farbschema);

        const lauf = page.getByTestId('urlaubskonten-admin-scroll');
        await expect(lauf.locator('tbody tr')).toHaveCount(13);

        await lauf.evaluate((el) => {
          el.scrollIntoView({ block: 'center' });
          el.scrollLeft = el.scrollWidth;
        });

        const messung = await lauf.evaluate((el) => {
          const td = el.querySelector<HTMLElement>('tbody tr td');
          const th = el.querySelector<HTMLElement>('thead tr th');
          if (!td || !th) throw new Error('Namenszelle oder Kopfzelle fehlt');
          const tdStyle = getComputedStyle(td);
          const thStyle = getComputedStyle(th);
          return {
            scrollLeft: el.scrollLeft,
            tdBg: tdStyle.backgroundColor,
            tdBackdrop: tdStyle.backdropFilter,
            thBg: thStyle.backgroundColor,
          };
        });

        expect(messung.scrollLeft).toBeGreaterThan(0);
        // rgb(...) ohne Alpha-Kanal — niemals rgba(..., 0.8) / rgba(..., 0.78).
        expect(messung.tdBg).toMatch(/^rgb\(/);
        expect(messung.tdBackdrop).toBe('none');
        expect(messung.thBg).toMatch(/^rgb\(/);

        if (uiVariant === 'saas_modern') {
          await lauf.evaluate((el) => el.scrollIntoView({ block: 'center' }));
          await page.screenshot({ path: shotPath(`311-${uiVariant}-${farbschema}-rechts.png`) });
        }

        // Auch im Bearbeitungszustand bleibt die Grundfläche deckend.
        await lauf
          .locator('tbody tr')
          .filter({ hasText: 'Erik Ehemalig' })
          .getByRole('button', { name: 'Urlaubskonto von Erik Ehemalig bearbeiten' })
          .click();
        const editBg = await lauf.evaluate(() => {
          const tr = [...document.querySelectorAll('[data-testid="urlaubskonten-admin-scroll"] tbody tr')].find(
            (r) => r.textContent?.includes('Erik Ehemalig'),
          );
          const td = tr?.querySelector<HTMLElement>('td');
          if (!td) throw new Error('Erik-Zeile fehlt');
          return getComputedStyle(td).backgroundColor;
        });
        expect(editBg).toMatch(/^rgb\(/);
      });
    }
  }

  for (const farbschema of ['hell', 'dunkel'] as const) {
    test(`#312: Leer-Hinweis auf Smartphone vollständig sichtbar, frisch und nach Scrollen (${farbschema})`, async ({
      page,
    }, testInfo) => {
      test.skip(testInfo.project.name !== 'mobil', 'Smartphone-Layout');
      await setupUrlaubskontoMock(page, 'saas_modern', farbschema, true);

      const lauf = page.getByTestId('urlaubskonten-admin-scroll');
      const hinweis = page.getByTestId('konten-leer-hinweis');
      await expect(lauf.locator('tbody tr')).toHaveCount(13);

      const pruefeTextboxInnerhalbScroll = async (erwarteterText: string) => {
        await expect(hinweis).toContainText(erwarteterText);
        const boxen = await page.evaluate(() => {
          const container = document.querySelector<HTMLElement>('[data-testid="urlaubskonten-admin-scroll"]');
          const node = document.querySelector<HTMLElement>('[data-testid="konten-leer-hinweis"]');
          if (!container || !node) throw new Error('Container oder Leer-Hinweis fehlt');
          const c = container.getBoundingClientRect();
          const range = document.createRange();
          range.selectNodeContents(node);
          const t = range.getBoundingClientRect();
          return {
            scrollLeft: container.scrollLeft,
            containerLeft: Math.round(c.left),
            containerRight: Math.round(c.right),
            textLeft: Math.round(t.left),
            textRight: Math.round(t.right),
            textWidth: Math.round(t.width),
            containerWidth: Math.round(c.width),
          };
        });
        expect(boxen.scrollLeft).toBe(0);
        expect(boxen.textLeft).toBeGreaterThanOrEqual(boxen.containerLeft);
        expect(boxen.textRight).toBeLessThanOrEqual(boxen.containerRight);
        expect(boxen.textWidth).toBeLessThanOrEqual(boxen.containerWidth);
      };

      // 1. Erst ganz nach rechts scrollen, dann auf leeres Jahr 2028 wechseln.
      await lauf.evaluate((el) => {
        el.scrollLeft = el.scrollWidth;
      });
      expect(await lauf.evaluate((el) => el.scrollLeft)).toBeGreaterThan(0);

      await page.getByLabel('Jahr', { exact: true }).fill('2028');
      await pruefeTextboxInnerhalbScroll('Noch keine Urlaubskonten für 2028 angelegt.');
      await lauf.evaluate((el) => el.scrollIntoView({ block: 'center' }));
      await page.screenshot({ path: shotPath(`312-leer-jahr-${farbschema}.png`) });

      // 2. Selbst wenn der Nutzer bei leerer Tabelle den Kopf waagerecht scrollt, bleibt der Hinweis im Bild.
      await lauf.evaluate((el) => {
        el.scrollLeft = el.scrollWidth;
      });
      const nachManuellScroll = await page.evaluate(() => {
        const c = document
          .querySelector<HTMLElement>('[data-testid="urlaubskonten-admin-scroll"]')!
          .getBoundingClientRect();
        const node = document.querySelector<HTMLElement>('[data-testid="konten-leer-hinweis"]')!;
        const range = document.createRange();
        range.selectNodeContents(node);
        const t = range.getBoundingClientRect();
        return {
          cLeft: Math.round(c.left),
          cRight: Math.round(c.right),
          tLeft: Math.round(t.left),
          tRight: Math.round(t.right),
        };
      });
      expect(nachManuellScroll.tLeft).toBeGreaterThanOrEqual(nachManuellScroll.cLeft);
      expect(nachManuellScroll.tRight).toBeLessThanOrEqual(nachManuellScroll.cRight);

      // 3. Zurück auf 2026, rechts scrollen, Suche "zzz" ohne Treffer -> scrollLeft=0 & vollständig sichtbar.
      await page.getByLabel('Jahr', { exact: true }).fill('2026');
      await expect(lauf.locator('tbody tr')).toHaveCount(13);
      await lauf.evaluate((el) => {
        el.scrollLeft = el.scrollWidth;
      });
      await page.getByTestId('konten-suche').fill('zzz');
      await pruefeTextboxInnerhalbScroll('Keine Urlaubskonten passend zu „zzz“ gefunden.');
      if (farbschema === 'hell') {
        await lauf.evaluate((el) => el.scrollIntoView({ block: 'center' }));
        await page.screenshot({ path: shotPath(`312-leer-suche-${farbschema}.png`) });
      }
    });
  }
});
