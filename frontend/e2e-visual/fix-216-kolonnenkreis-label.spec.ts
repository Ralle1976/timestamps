/**
 * E2E- & Visual-Proof-Test für GitHub Issue #216: „Matrix und
 * Kollisionsprüfung rechnen mit einem unterschiedlichen Kolonnenkreis“.
 *
 * Oberfläche des Fixes auf /urlaubskonto: Das Etikett in der festen ersten
 * Spalte der Abwesenheitsmatrix nennt die Haupt-Kolonne, sonst alle Kolonnen
 * des Zeitraums („Kolonne Nord, Kolonne Sued“), ohne Kolonne `null` - Desktop
 * und Smartphone, gemessen am DOM (Bounding Boxes, elementFromPoint, Overflow).
 *
 * Dazu der Zeitraum-Wechsel mit Kolonnenfilter: Die eigene Kolonne gehört nur
 * im Zeitraum der Mitgliedschaft zu einem. Lehnt die API den Filter im neuen
 * Zeitraum ab (403), setzt die Matrix ihn zurück und lädt ohne ihn. Eine
 * überholte Ablehnung lässt einen inzwischen neu gewählten Filter stehen.
 *
 * Muster wie urlaubskonto-zeitraum-issue120.spec.ts: Auth aus localStorage,
 * alle API-Antworten gemockt, echte Seite vom Dev-Server. Die Matrix startet in
 * der Woche des heutigen Tags: feste Uhr (Donnerstag im Zeitraum der
 * Mitgliedschaft), sonst hinge der Ablauf am Kalenderdatum.
 */
import { expect, test, type Page, type Route } from '@playwright/test';
import { appendFileSync, mkdirSync } from 'node:fs';
import path from 'node:path';

import {
  BEFRISTETE_KOLONNE,
  MITARBEITERIN,
  ohneMitgliedschaft,
  setupKolonnenkreisMocks,
} from './fix-216-kolonnenkreis-label-fixtures';

const OUT_DIR = process.env.VISUAL_OUT ?? path.join(process.cwd(), 'visual-proof');
mkdirSync(OUT_DIR, { recursive: true });

type Box = { x: number; y: number; w: number; h: number };

function messen(page: Page) {
  return page.evaluate(() => {
    const box = (r: DOMRect): Box => ({
      x: Math.round(r.left * 10) / 10,
      y: Math.round(r.top * 10) / 10,
      w: Math.round(r.width * 10) / 10,
      h: Math.round(r.height * 10) / 10,
    });
    const scroll = document.querySelector('[data-testid="abwesenheits-matrix-scroll"]') as HTMLElement;
    const scrollTopVorher = scroll.scrollTop;
    const zeilen = [...scroll.querySelectorAll('tbody tr')].map((tr) => {
      const th = tr.querySelector('th') as HTMLElement;
      const label = th.querySelector('div.truncate.text-ink-muted') as HTMLElement;
      const name = th.querySelector('div.truncate.font-semibold') as HTMLElement;
      // erst in das Sichtfenster scrollen: elementFromPoint liefert außerhalb null
      label.scrollIntoView({ block: 'center', inline: 'nearest' });
      const badge = th.querySelector('span.shrink-0');
      const r = label.getBoundingClientRect();
      const nr = name.getBoundingClientRect();
      const br = badge?.getBoundingClientRect() ?? null;
      const thBox = th.getBoundingClientRect();
      const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return {
        name: name.textContent,
        text: label.textContent,
        title: label.getAttribute('title'),
        labelBox: box(r),
        thBox: box(thBox),
        badgeBox: br ? box(br) : null,
        clientWidth: label.clientWidth,
        scrollWidth: label.scrollWidth,
        abgeschnitten: label.scrollWidth > label.clientWidth,
        hitIstLabel: hit === label || label.contains(hit),
        hitTag: hit ? `${hit.tagName.toLowerCase()}.${(hit.className || '').toString().split(' ')[0]}` : null,
        nameUeberlapptBadge: br ? nr.right > br.left : false,
        labelInZelle: r.left >= thBox.left - 0.5 && r.right <= thBox.right + 0.5,
      };
    });
    return {
      viewport: { w: window.innerWidth, h: window.innerHeight },
      dokumentScrollWidth: document.documentElement.scrollWidth,
      scrollBox: box(scroll.getBoundingClientRect()),
      scrollLeft: scroll.scrollLeft,
      scrollWidth: scroll.scrollWidth,
      listenGescrollt: scroll.scrollTop !== scrollTopVorher,
      zeilen,
    };
  });
}

function protokoll(projekt: string, titel: string, daten: unknown): void {
  appendFileSync(
    path.join(OUT_DIR, 'fix-216-dom-messung.txt'),
    `
== ${projekt}: ${titel}
${JSON.stringify(daten, null, 1)}
`,
    'utf8'
  );
}

const istMatrixAntwort = (url: URL) => url.pathname.endsWith('/urlaubskonten/matrix');
const mitKolonne = (url: URL, id: string) =>
  istMatrixAntwort(url) && url.searchParams.get('kolonne_id') === id;

test.describe('GitHub #216: Kolonnenkreis der Abwesenheitsmatrix', () => {
  test.beforeEach(async ({ page }) => {
    await page.clock.install({ time: new Date('2026-12-17T09:00:00Z') });
  });

  test('Etikett der Kolonne: Mehrfach-, lange Einzel-Kolonne, ohne Kolonne', async ({ page }, testInfo) => {
    test.setTimeout(150_000);
    const projekt = testInfo.project.name;
    await setupKolonnenkreisMocks(page);
    await page.goto('/urlaubskonto', { waitUntil: 'domcontentloaded' });

    const scroll = page.getByTestId('abwesenheits-matrix-scroll');
    await expect(scroll).toBeVisible({ timeout: 60_000 });
    await expect(scroll.locator('tbody tr')).toHaveCount(5, { timeout: 60_000 });
    const section = page.locator('section[aria-labelledby="abwesenheits-matrix-heading"]');
    await section.scrollIntoViewIfNeeded();
    await page.evaluate(() => document.fonts.ready);

    await page.screenshot({ path: path.join(OUT_DIR, `fix-216-seite-${projekt}.png`), scale: 'css' });
    await section.screenshot({ path: path.join(OUT_DIR, `fix-216-matrix-${projekt}.png`), scale: 'css' });

    await page.evaluate(() => {
      const el = document.querySelector('[data-testid="abwesenheits-matrix-scroll"]') as HTMLElement;
      el.scrollLeft = 0;
    });
    const vorScroll = await messen(page);
    protokoll(projekt, 'ohne horizontalen Bildlauf', vorScroll);
    // nur ein eigener Blick, wo die Liste höher ist als ihr Behälter
    if (vorScroll.listenGescrollt) {
      await section.screenshot({
        path: path.join(OUT_DIR, `fix-216-matrix-zeilen-${projekt}.png`),
        scale: 'css',
      });
    }

    // etikettierte Zeilen: die Mehrfach-Kolonne, die lange Einzel-Kolonne, die ohne Kolonne
    const nachName = Object.fromEntries(vorScroll.zeilen.map((z) => [z.name, z]));
    expect(nachName['Berta Beurlaubt'].text).toBe('Kolonne Nord, Kolonne Sued');
    expect(nachName['Berta Beurlaubt'].title).toBe('Kolonne Nord, Kolonne Sued');
    expect(nachName['Cem Yilmaz-Demiroglu'].title).toBe('Kolonne Südstadt-Großprojekte Tiefbau');
    expect(nachName['Doris Ohne-Kolonne'].text).toBe('Verwaltung / ohne Kolonne');
    expect(nachName['Doris Ohne-Kolonne'].title).toBeNull();
    // jede Zelle: Etikett frei sichtbar (elementFromPoint trifft es selbst), in der Zelle,
    // Name und Resturlaub-Marke ohne Überlappung
    for (const z of vorScroll.zeilen) {
      expect(z.hitIstLabel, `${projekt} ${z.name}: Etikett verdeckt (${z.hitTag})`).toBe(true);
      expect(z.labelInZelle, `${projekt} ${z.name}: Etikett außerhalb der Zelle`).toBe(true);
      expect(z.nameUeberlapptBadge, `${projekt} ${z.name}: Name überlappt die Urlaubstage-Marke`).toBe(false);
      if (z.abgeschnitten) {
        expect(z.title, `${projekt} ${z.name}: abgeschnitten ohne tooltip`).toBe(z.text);
      }
    }
    // die Seite scrollt nicht seitwärts; der Tagesspiegel scrollt in seinem eigenen Behälter
    expect(
      vorScroll.dokumentScrollWidth,
      `${projekt}: Seite breiter als das Sichtfenster`
    ).toBeLessThanOrEqual(vorScroll.viewport.w);

    if (vorScroll.scrollWidth > vorScroll.scrollBox.w) {
      // feste erste Spalte: nach seitlichem Bildlauf bleibt sie am linken Rand und trifft sich
      await page.evaluate(() => {
        const el = document.querySelector('[data-testid="abwesenheits-matrix-scroll"]') as HTMLElement;
        el.scrollLeft = el.scrollWidth;
      });
      const nachScroll = await messen(page);
      protokoll(projekt, 'nach seitlichem Bildlauf ans Ende', nachScroll);
      expect(nachScroll.scrollLeft).toBeGreaterThan(0);
      for (const z of nachScroll.zeilen) {
        expect(
          Math.abs(z.thBox.x - nachScroll.scrollBox.x),
          `${projekt} ${z.name}: erste Spalte klebt nicht`
        ).toBeLessThan(1);
        expect(z.hitIstLabel, `${projekt} ${z.name}: Etikett nach Bildlauf verdeckt (${z.hitTag})`).toBe(
          true
        );
      }
      await section.screenshot({
        path: path.join(OUT_DIR, `fix-216-matrix-scroll-${projekt}.png`),
        scale: 'css',
      });
    } else {
      // passt ohne seitlichen Bildlauf (Desktop): nichts zu beweisen
      protokoll(projekt, 'Tagesspiegel passt ohne seitlichen Bildlauf', {
        scrollWidth: vorScroll.scrollWidth,
        sichtbar: vorScroll.scrollBox.w,
      });
    }
  });

  test('Befristete Mitgliedschaft: Kolonnenfilter fällt weg, die Liste bleibt', async ({ page }, testInfo) => {
    const anfragen: string[] = [];
    page.on('request', (req) => {
      const url = new URL(req.url());
      if (istMatrixAntwort(url)) anfragen.push(url.search);
    });
    await setupKolonnenkreisMocks(page, MITARBEITERIN);
    await page.goto('/urlaubskonto', { waitUntil: 'domcontentloaded' });

    const zeilen = page.getByTestId('abwesenheits-matrix-scroll').locator('tbody tr');
    await expect(zeilen).toHaveCount(5, { timeout: 60_000 });
    const filter = page.getByRole('combobox', { name: 'Kolonne filtern' });
    await filter.selectOption(BEFRISTETE_KOLONNE);
    await expect.poll(() => anfragen.some((a) => a.includes(`kolonne_id=${BEFRISTETE_KOLONNE}`))).toBe(true);
    anfragen.length = 0;

    // nächster Zeitraum: dort gehört die Kolonne der Mitarbeiterin nicht mehr (403)
    const ohneFilter = page.waitForResponse((res) => {
      const url = new URL(res.url());
      return istMatrixAntwort(url) && !url.searchParams.has('kolonne_id');
    });
    await page.getByRole('button', { name: 'Nächster Zeitraum' }).click();
    await ohneFilter;

    // die API lehnte den Filter ab, die Matrix setzte ihn zurück und lädt ohne ihn
    expect(anfragen.some((a) => a.includes(`kolonne_id=${BEFRISTETE_KOLONNE}`))).toBe(true);
    await expect(filter).toHaveValue('');
    await expect(page.getByText('Kein Zugriff auf diese Kolonne')).toHaveCount(0);
    await expect(zeilen).toHaveCount(5);
    protokoll(testInfo.project.name, 'Kolonnenfilter nach gewechseltem Zeitraum', {
      anfragen,
      filter: await filter.inputValue(),
    });
    await page.screenshot({
      path: path.join(OUT_DIR, `fix-216-filter-zurueck-${testInfo.project.name}.png`),
      scale: 'css',
    });
  });

  test('Überholte Ablehnung lässt einen neu gewählten Filter stehen', async ({ page }, testInfo) => {
    const anfragen: string[] = [];
    page.on('request', (req) => {
      const url = new URL(req.url());
      if (istMatrixAntwort(url)) anfragen.push(url.search);
    });
    await setupKolonnenkreisMocks(page, MITARBEITERIN);
    // die Ablehnung des alten Filters im neuen Zeitraum kommt erst an, nachdem
    // längst ein anderer gewählt ist
    let ablehnungFreigeben = () => {};
    const ablehnung = new Promise<void>((auflösen) => {
      ablehnungFreigeben = auflösen;
    });
    await page.route('**/api/v1/**', async (route: Route) => {
      const url = new URL(route.request().url());
      const fremd = ohneMitgliedschaft(url.searchParams.get('von') ?? '', url.searchParams.get('bis') ?? '');
      if (!mitKolonne(url, BEFRISTETE_KOLONNE) || !fremd) return route.fallback();
      await ablehnung;
      await route.fulfill({
        status: 403,
        contentType: 'application/json',
        body: JSON.stringify({ detail: 'Kein Zugriff auf diese Kolonne' }),
      });
    });
    await page.goto('/urlaubskonto', { waitUntil: 'domcontentloaded' });

    const zeilen = page.getByTestId('abwesenheits-matrix-scroll').locator('tbody tr');
    await expect(zeilen).toHaveCount(5, { timeout: 60_000 });
    const filter = page.getByRole('combobox', { name: 'Kolonne filtern' });
    const ersteMitFilter = page.waitForResponse((res) =>
      mitKolonne(new URL(res.url()), BEFRISTETE_KOLONNE)
    );
    await filter.selectOption(BEFRISTETE_KOLONNE);
    await ersteMitFilter;

    // nächster Zeitraum: die Anfrage mit dem alten Filter bleibt unterwegs
    await page.getByRole('button', { name: 'Nächster Zeitraum' }).click();
    await expect
      .poll(() => anfragen.filter((a) => a.includes(`kolonne_id=${BEFRISTETE_KOLONNE}`)).length)
      .toBe(2);

    // inzwischen fällt die Wahl auf die andere Kolonne; ihre Antwort kommt zuerst
    await filter.selectOption('c1');
    await page.waitForResponse((res) => mitKolonne(new URL(res.url()), 'c1'));
    const stand = anfragen.length;

    // jetzt erst die überholte Ablehnung: sie darf den neuen Filter nicht entfernen
    const ablehnungsAntwort = page.waitForResponse((res) => res.status() === 403);
    ablehnungFreigeben();
    await (await ablehnungsAntwort).finished();
    // nur ein eigener Blick, bis die Antwort verarbeitet ist
    await page.waitForTimeout(500);

    expect(await filter.inputValue()).toBe('c1');
    expect(anfragen.slice(stand)).toEqual([]);
    await expect(page.getByText('Kein Zugriff auf diese Kolonne')).toHaveCount(0);
    await expect(zeilen).toHaveCount(5);
    protokoll(testInfo.project.name, 'Überholte Ablehnung', {
      anfragen,
      filter: await filter.inputValue(),
    });
    await page.screenshot({
      path: path.join(OUT_DIR, `fix-216-filter-gehalten-${testInfo.project.name}.png`),
      scale: 'css',
    });
  });
});
