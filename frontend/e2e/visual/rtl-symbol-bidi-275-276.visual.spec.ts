/**
 * Visual-Proof & DOM-Geometrie-Test für Issues #275 & #276:
 * - #275: Logische Symbolabstände (me- und ms-Klassen) halten in ar (dir="rtl") und de (dir="ltr") >= 4 px Luft.
 * - #276: Übersetzungen (Wunschbericht, Forensik-Zeitachse, Rechtskompass) & Bidi-Isolation
 *         verhindern verdrehte Zahlen/Satzzeichen in RTL ("Tage zurück 30", ":Beleg im System").
 */
import { expect, test, type Locator, type Page, type TestInfo } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { ADMIN_USER, api } from '../../e2e-visual/wave11-fixtures';

const SHOT_DIR =
  process.env.VISUAL_SHOT_DIR || path.join(process.cwd(), 'test-results', 'visual-275-276');

function shotPath(testInfo: TestInfo, name: string): string {
  mkdirSync(SHOT_DIR, { recursive: true });
  const prefix = testInfo.project.name === 'desktop' ? 'desktop' : 'mobil';
  return path.join(SHOT_DIR, `${prefix}-${name}.png`);
}

async function seedAndStub(page: Page, locale: 'ar' | 'de') {
  await page.addInitScript(
    ({ user, loc }) => {
      localStorage.setItem('timestamps_access_token', 'visual-proof-token');
      localStorage.setItem('timestamps_refresh_token', 'visual-proof-refresh');
      localStorage.setItem(
        'auth-storage',
        JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 }),
      );
      localStorage.setItem('timestamps_color_mode', 'light');
      localStorage.setItem('timestamps_locale', loc);
    },
    { user: ADMIN_USER, loc: locale },
  );
  await api(page);
  await page.route('**/api/v1/stundenzettel/mitarbeiter*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([{ id: ADMIN_USER.id, name: 'Rita Sachbearbeitung', personalnummer: '1001' }]),
    }),
  );
  await page.route('**/api/v1/hinweise/einstellungen*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        regeln: {
          ausstempelung_stunden: 12,
          antrag_stunden: 48,
          zertifikat_tage: 30,
          budget_warnung_prozent: 80,
          budget_kritisch_prozent: 100,
          ampel_gelb_stunden: 20,
          ampel_rot_stunden: 40,
        },
      }),
    }),
  );
  await page.route('**/api/v1/hinweise', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        hinweise: [],
        zaehler: { warnung: 0, kritisch: 0 },
        regeln: {
          ausstempelung_stunden: 12,
          antrag_stunden: 48,
          zertifikat_tage: 30,
          budget_warnung_prozent: 80,
          budget_kritisch_prozent: 100,
          ampel_gelb_stunden: 20,
          ampel_rot_stunden: 40,
        },
        zeitpunkt: '2026-12-19T18:00:00Z',
      }),
    }),
  );
}

async function measureSymbolGap(element: Locator): Promise<number> {
  return element.evaluate((el) => {
    const symbol = el.querySelector('svg')?.getBoundingClientRect();
    if (!symbol) throw new Error(`Kein SVG-Symbol in: ${el.textContent?.trim()}`);
    const range = document.createRange();
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let left = Infinity;
    let right = -Infinity;
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      if (n.parentElement?.closest('[aria-hidden="true"]')) continue;
      for (const m of (n.textContent ?? '').matchAll(/\S+/g)) {
        range.setStart(n, m.index!);
        range.setEnd(n, m.index! + m[0].length);
        const r = range.getClientRects()[0];
        if (!r) continue;
        left = Math.min(left, r.left);
        right = Math.max(right, r.right);
      }
    }
    if (!Number.isFinite(left)) throw new Error(`Kein Text in: ${el.outerHTML}`);
    return symbol.left < left ? left - symbol.right : symbol.left - right;
  });
}

async function assertGermanBidiInversionsZero(page: Page, routeLabel: string) {
  const inversions = await page.evaluate(() => {
    const issues: string[] = [];
    const main = document.querySelector('main') ?? document.body;
    const walker = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
    const range = document.createRange();

    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const parent = node.parentElement;
      if (!parent || parent.closest('[aria-hidden="true"], svg, script, style')) continue;
      const style = window.getComputedStyle(parent);
      if (style.display === 'none' || style.visibility === 'hidden') continue;
      const text = (node.textContent ?? '').trim();
      if (text.length < 3) continue;
      if (/[\u0600-\u06FF]/.test(text) || !/[A-Za-zÄÖÜäöüß]/.test(text)) continue;

      const tokens = [...text.matchAll(/\S+/g)];
      if (tokens.length === 0) continue;

      if (/^\d+[.)]?\s+[A-Za-zÄÖÜäöüß]/.test(text) && tokens.length >= 2) {
        const first = tokens[0];
        const second = tokens[1];
        range.setStart(node, first.index!);
        range.setEnd(node, first.index! + first[0].length);
        const r1 = range.getClientRects()[0];
        range.setStart(node, second.index!);
        range.setEnd(node, second.index! + second[0].length);
        const r2 = range.getClientRects()[0];
        if (r1 && r2 && Math.abs(r1.top - r2.top) < 6 && r1.left > r2.left) {
          issues.push(`LEAD_NUM_FLIP: "${text.slice(0, 60)}" (num.left=${r1.left} > word.left=${r2.left})`);
        }
      }

      if (/[A-Za-zÄÖÜäöüß0-9)][.:]$/.test(text)) {
        const punctIdx = text.length - 1;
        const raw = node.textContent ?? '';
        const rawIdx = raw.lastIndexOf(text[punctIdx]);
        if (rawIdx > 0) {
          range.setStart(node, rawIdx - 1);
          range.setEnd(node, rawIdx);
          const prevRect = range.getClientRects()[0];
          range.setStart(node, rawIdx);
          range.setEnd(node, rawIdx + 1);
          const punctRect = range.getClientRects()[0];
          if (
            prevRect &&
            punctRect &&
            Math.abs(prevRect.top - punctRect.top) < 6 &&
            punctRect.left < prevRect.left - 1
          ) {
            issues.push(
              `TRAILING_PUNCT_FLIP: "${text.slice(-50)}" (punct.left=${punctRect.left} < prev.left=${prevRect.left})`,
            );
          }
        }
      }
    }
    return issues;
  });

  expect(inversions, `${routeLabel}: Bidi-Umkehrung in deutschen Texten`).toEqual([]);
}

test.describe('Issues #275 & #276 RTL/LTR Visual Proof', () => {
  test('RTL (ar): Symbolabstand >= 4 px, Arabic RTL-Treue & 0 deutsche Bidi-Drehungen', async ({
    page,
  }, testInfo) => {
    test.setTimeout(120_000);
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`));
    await seedAndStub(page, 'ar');

    // 1. /mitarbeiter: "Neuer Mitarbeiter" + "Spalten (...)"
    await page.goto('/mitarbeiter', { waitUntil: 'domcontentloaded' });
    await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
    const neuerMa = page.getByRole('button', { name: /Neuer Mitarbeiter/ });
    const spaltenBtn = page.getByRole('button', { name: /Spalten/ });
    await expect(neuerMa).toBeVisible({ timeout: 20_000 });
    expect(await measureSymbolGap(neuerMa)).toBeGreaterThanOrEqual(4);
    expect(await measureSymbolGap(spaltenBtn)).toBeGreaterThanOrEqual(4);
    await assertGermanBidiInversionsZero(page, 'ar /mitarbeiter');
    await page.screenshot({ path: shotPath(testInfo, 'ar-mitarbeiter') });

    // 2. /auswertung: Wunschbericht (Arabic translation + 320px narrow check + LTR fallback text)
    await page.goto('/auswertung', { waitUntil: 'domcontentloaded' });
    await page.getByTestId('analytics-tab-wunschbericht').click();
    const backBtn = page.getByRole('button', { name: 'العودة 30 يوماً' });
    const fwdBtn = page.getByRole('button', { name: 'التقدم 30 يوماً' });
    await expect(backBtn).toBeVisible({ timeout: 20_000 });
    expect(await measureSymbolGap(backBtn)).toBeGreaterThanOrEqual(4);
    expect(await measureSymbolGap(fwdBtn)).toBeGreaterThanOrEqual(4);
    await assertGermanBidiInversionsZero(page, 'ar /auswertung');
    await page.screenshot({ path: shotPath(testInfo, 'ar-auswertung') });

    // Check 320px narrow layout on /auswertung
    const origViewport = page.viewportSize();
    await page.setViewportSize({ width: 320, height: 640 });
    await backBtn.scrollIntoViewIfNeeded();
    await expect(backBtn).toBeVisible();
    await page.screenshot({ path: shotPath(testInfo, 'ar-auswertung-320') });
    if (origViewport) await page.setViewportSize(origViewport);

    // 3. /audit: Forensik-Zeitachse + IntegritaetsKarte
    await page.goto('/audit', { waitUntil: 'domcontentloaded' });
    const auditBack = page.getByRole('button', { name: 'العودة 30 يوماً' });
    const integritaet = page.getByRole('button', { name: /Integrität prüfen/ });
    await expect(auditBack).toBeVisible({ timeout: 20_000 });
    expect(await measureSymbolGap(auditBack)).toBeGreaterThanOrEqual(4);
    expect(await measureSymbolGap(integritaet)).toBeGreaterThanOrEqual(4);
    await assertGermanBidiInversionsZero(page, 'ar /audit');
    await page.screenshot({ path: shotPath(testInfo, 'ar-audit') });

    // 4. /hilfe: RechtsKompassSection (translated labels + 136 German entries stay LTR!)
    await page.goto('/hilfe', { waitUntil: 'domcontentloaded' });
    await expect(page.getByText('الدليل في النظام:').first()).toBeVisible({ timeout: 20_000 });
    const arColonOrder = await page
      .getByText('الدليل في النظام:')
      .first()
      .evaluate((el) => {
        const node = el.firstChild;
        if (!node || node.nodeType !== Node.TEXT_NODE) return null;
        const text = node.textContent ?? '';
        const range = document.createRange();
        range.setStart(node, 0);
        range.setEnd(node, 2);
        const firstRect = range.getClientRects()[0];
        const colonIdx = text.lastIndexOf(':');
        range.setStart(node, colonIdx);
        range.setEnd(node, colonIdx + 1);
        const colonRect = range.getClientRects()[0];
        return { firstLeft: firstRect?.left ?? 0, colonLeft: colonRect?.left ?? 0 };
      });
    expect(arColonOrder).not.toBeNull();
    expect(arColonOrder!.colonLeft).toBeLessThan(arColonOrder!.firstLeft);

    await assertGermanBidiInversionsZero(page, 'ar /hilfe');
    await page.screenshot({ path: shotPath(testInfo, 'ar-hilfe') });
    await page.getByTestId('rechtskompass-section').scrollIntoViewIfNeeded();
    await page.screenshot({ path: shotPath(testInfo, 'ar-hilfe-rechtskompass') });

    // 5. /hinweise, /stundenzettel, /merkmale, /zertifikate, /arbeitsunfaelle
    for (const [route, btnPattern] of [
      ['/hinweise', /Per Mail/],
      ['/stundenzettel', /PDF herunterladen/],
      ['/merkmale', /Neues Merkmal|Merkmal anlegen/],
      ['/zertifikate', /Zertifikat anlegen/],
      ['/arbeitsunfaelle', /Neu/],
    ] as const) {
      await page.goto(route, { waitUntil: 'domcontentloaded' });
      const btn = page.getByRole('button', { name: btnPattern }).first();
      await expect(btn).toBeVisible({ timeout: 20_000 });
      expect(await measureSymbolGap(btn), `${route} button gap`).toBeGreaterThanOrEqual(4);
      await assertGermanBidiInversionsZero(page, `ar ${route}`);
    }

    expect(errors).toEqual([]);
  });

  test('LTR (de): Symbolabstand >= 4 px und normale deutsche Darstellung', async ({
    page,
  }, testInfo) => {
    test.setTimeout(90_000);
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`));
    await seedAndStub(page, 'de');

    await page.goto('/auswertung', { waitUntil: 'domcontentloaded' });
    await expect(page.locator('html')).toHaveAttribute('dir', 'ltr');
    await page.getByTestId('analytics-tab-wunschbericht').click();
    const backBtn = page.getByRole('button', { name: '30 Tage zurück' });
    const fwdBtn = page.getByRole('button', { name: '30 Tage vor' });
    await expect(backBtn).toBeVisible({ timeout: 20_000 });
    expect(await measureSymbolGap(backBtn)).toBeGreaterThanOrEqual(4);
    expect(await measureSymbolGap(fwdBtn)).toBeGreaterThanOrEqual(4);
    await assertGermanBidiInversionsZero(page, 'de /auswertung');
    await page.screenshot({ path: shotPath(testInfo, 'de-auswertung') });

    await page.goto('/hilfe', { waitUntil: 'domcontentloaded' });
    await expect(page.getByText('Beleg im System:').first()).toBeVisible({ timeout: 20_000 });
    await assertGermanBidiInversionsZero(page, 'de /hilfe');
    await page.screenshot({ path: shotPath(testInfo, 'de-hilfe') });

    expect(errors).toEqual([]);
  });
});
