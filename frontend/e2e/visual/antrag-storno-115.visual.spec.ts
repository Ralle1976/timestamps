/**
 * Visual-Proof & Layout-Gate fuer Issue #115:
 * Genehmigter Urlaub kann storniert / Genehmigung aufgehoben werden
 * (Meine Antraege + Admin-Panel "Genehmigte Antraege (Storno)").
 *
 * Prueft Desktop (1440x900) & Smartphone (Pixel 7) inkl. DOM-Bounding-Boxes,
 * elementFromPoint-Ueberlappungs-Check, Clipping & horizontalem Overflow.
 */
import { expect, test, type Page } from '@playwright/test';
import { mitMockApi } from './ms12.mock';

const API = '/api/v1';

const ADMIN_USER = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'admin@demo.local',
  vorname: 'Admin',
  nachname: 'Demo',
  rolle: 'admin',
  tenant_id: '22222222-2222-2222-2222-222222222222',
  erfasst_eigene_zeit: true,
};

interface MockAntrag {
  id: string;
  user_id: string;
  mitarbeiter_name: string;
  mitarbeiter_aktiv: boolean;
  typ: string;
  von_datum: string;
  bis_datum: string;
  dauer_stunden: number;
  grund: string;
  status: string;
  genehmigt_von?: string | null;
  genehmigt_am?: string | null;
  storniert_von?: string | null;
  storniert_am?: string | null;
  storno_grund?: string | null;
  created_at: string;
}

async function setupAntraegeMocks(page: Page) {
  const ownApproved: MockAntrag = {
    id: 'aaaa1111-1111-1111-1111-111111111111',
    user_id: ADMIN_USER.id,
    mitarbeiter_name: 'Admin Demo',
    mitarbeiter_aktiv: true,
    typ: 'urlaub',
    von_datum: '2026-08-10',
    bis_datum: '2026-08-14',
    dauer_stunden: 40,
    grund: 'Sommerurlaub Familie',
    status: 'genehmigt',
    genehmigt_von: ADMIN_USER.id,
    genehmigt_am: '2026-08-01T09:00:00Z',
    created_at: '2026-07-25T10:00:00Z',
  };
  const teamApproved: MockAntrag = {
    id: 'bbbb2222-2222-2222-2222-222222222222',
    user_id: '33333333-3333-3333-3333-333333333333',
    mitarbeiter_name: 'Lukas Becker',
    mitarbeiter_aktiv: true,
    typ: 'urlaub',
    von_datum: '2026-09-07',
    bis_datum: '2026-09-11',
    dauer_stunden: 40,
    grund: 'Herbsturlaub',
    status: 'genehmigt',
    genehmigt_von: ADMIN_USER.id,
    genehmigt_am: '2026-08-05T11:30:00Z',
    created_at: '2026-08-01T08:00:00Z',
  };
  const store = [ownApproved, teamApproved];
  const stornoPayloads: Array<{ id: string; grund: string }> = [];

  await mitMockApi(page);

  await page.route(/\/api\/v1\/antraege/, async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname;

    if (path === `${API}/antraege` && req.method() === 'GET') {
      const alle = url.searchParams.get('alle') === 'true';
      const statusFilter = url.searchParams.get('status_filter');
      let rows = alle ? [...store] : store.filter((r) => r.user_id === ADMIN_USER.id);
      if (statusFilter) rows = rows.filter((r) => r.status === statusFilter);
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(rows) });
      return;
    }
    const stornoMatch = path.match(new RegExp(`^${API}/antraege/([^/]+)/stornieren$`));
    if (stornoMatch && req.method() === 'PATCH') {
      const id = stornoMatch[1];
      const body = req.postDataJSON() as { grund: string };
      stornoPayloads.push({ id, grund: body.grund });
      const item = store.find((r) => r.id === id);
      if (!item) {
        await route.fulfill({ status: 404, contentType: 'application/json', body: '{"detail":"Not found"}' });
        return;
      }
      item.status = 'storniert';
      item.storniert_von = ADMIN_USER.id;
      item.storniert_am = '2026-08-06T12:00:00Z';
      item.storno_grund = body.grund;
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(item) });
      return;
    }
    if (path === `${API}/antraege/vorschau-tage` && req.method() === 'GET') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          von_datum: '2026-08-10',
          bis_datum: '2026-08-14',
          arbeitstage_netto: 5,
          kalender_tage: 5,
          feiertage_im_zeitraum: [],
          betriebsferien_tage: 0,
          geschaetzte_stunden: 40,
          wochen_arbeitstage: [0, 1, 2, 3, 4],
        }),
      });
      return;
    }
    await route.fulfill({ status: 200, contentType: 'application/json', body: '{}' });
  });

  return { stornoPayloads };
}

async function assertAntraegeLayout(page: Page, selectors: string[]) {
  const audit = await page.evaluate((sels) => {
    const docOverflow = document.documentElement.scrollWidth > document.documentElement.clientWidth + 1;
    const clipped: string[] = [];
    const small: string[] = [];
    const overlaps: string[] = [];

    for (const sel of sels) {
      const root = document.querySelector(sel);
      if (!root) continue;
      for (const el of Array.from(root.querySelectorAll('button, textarea, select, input'))) {
        if (!el.checkVisibility({ visibilityProperty: true })) continue;
        el.scrollIntoView({ behavior: 'instant', block: 'center', inline: 'center' });
        const r = el.getBoundingClientRect();
        const tag = `${el.tagName}:${el.getAttribute('data-testid') ?? el.textContent?.trim().slice(0, 30)}`;
        if (r.height < 36) small.push(`${tag}:${Math.round(r.height)}`);
        if (r.left < -1 || r.right > document.documentElement.clientWidth + 1) {
          clipped.push(`${tag}:${Math.round(r.left)}..${Math.round(r.right)}`);
        }
        const cx = Math.min(Math.max(r.left + r.width / 2, 1), document.documentElement.clientWidth - 2);
        const cy = Math.min(Math.max(r.top + r.height / 2, 1), window.innerHeight - 2);
        const hit = document.elementFromPoint(cx, cy);
        if (hit && hit !== el && !el.contains(hit)) {
          overlaps.push(`${tag}->${hit.tagName}`);
        }
      }
    }
    return { docOverflow, clipped, small, overlaps };
  }, selectors);

  expect(audit.docOverflow, 'Horizontales Ueberlaufen erkannt').toBe(false);
  expect(audit.clipped, 'Elemente abgeschnitten').toEqual([]);
  expect(audit.small, 'Touch-Ziel zu klein').toEqual([]);
  expect(audit.overlaps, 'Elemente ueberdeckt').toEqual([]);
}

test('Issue #115 Visual-Proof: Genehmigten Urlaub stornieren (Meine Antraege & Admin-Panel)', async ({ page }, testInfo) => {
  const proj = testInfo.project.name;
  const { stornoPayloads } = await setupAntraegeMocks(page);

  await page.goto('/antraege');
  await expect(page.getByRole('heading', { name: /Anträge/, level: 1 })).toBeVisible();

  const ownCard = page.getByTestId('antrag-card-aaaa1111-1111-1111-1111-111111111111');
  await expect(ownCard).toBeVisible();
  await ownCard.getByTestId('antrag-storno-btn-aaaa1111-1111-1111-1111-111111111111').click();

  const stornoBox = page.getByTestId('antrag-storno-box-aaaa1111-1111-1111-1111-111111111111');
  await expect(stornoBox).toBeVisible();
  await assertAntraegeLayout(page, ['[data-testid="antrag-storno-box-aaaa1111-1111-1111-1111-111111111111"]']);

  await stornoBox.getByTestId('antrag-storno-grund-aaaa1111-1111-1111-1111-111111111111').fill('Baustelle vorgezogen');
  await page.screenshot({
    path: `test-results/visual/antrag-storno-115-${proj}-1-list-storno-box.png`,
    fullPage: true,
  });

  await stornoBox.getByTestId('antrag-storno-confirm-aaaa1111-1111-1111-1111-111111111111').click();
  await expect(ownCard.getByTestId('antrag-status-storniert')).toBeVisible();
  await expect(ownCard.getByText('Stornierungsbegründung: Baustelle vorgezogen')).toBeVisible();

  // Switch Admin approval panel to "Genehmigte Anträge (Storno)"
  await page.getByTestId('approval-tab-genehmigt').click();
  const adminSection = page.getByTestId('approval-genehmigt-section');
  await expect(adminSection).toBeVisible();
  await expect(adminSection.getByText('Antragsgrund: Herbsturlaub')).toBeVisible();
  await assertAntraegeLayout(page, ['[data-testid="approval-genehmigt-section"]']);

  await adminSection.getByTestId('antrag-storno-grund-bbbb2222-2222-2222-2222-222222222222').fill('Personalplanung geaendert');
  await page.screenshot({
    path: `test-results/visual/antrag-storno-115-${proj}-2-admin-genehmigt-tab.png`,
    fullPage: true,
  });

  await adminSection.getByTestId('antrag-storno-confirm-bbbb2222-2222-2222-2222-222222222222').click();
  await expect(adminSection.getByText('Aktuell liegen keine genehmigten Anträge vor.')).toBeVisible();

  await page.screenshot({
    path: `test-results/visual/antrag-storno-115-${proj}-3-storniert-badge.png`,
    fullPage: true,
  });

  expect(stornoPayloads).toEqual([
    { id: 'aaaa1111-1111-1111-1111-111111111111', grund: 'Baustelle vorgezogen' },
    { id: 'bbbb2222-2222-2222-2222-222222222222', grund: 'Personalplanung geaendert' },
  ]);
});
