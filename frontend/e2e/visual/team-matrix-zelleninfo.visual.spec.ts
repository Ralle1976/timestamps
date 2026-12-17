/**
 * Visual Proof & E2E für #65 (qa-key:kalender:zelleninfo-nur-title-tooltip):
 * Status, Fehlbuchungen, Hinweise und Export-Sperre einer Team-Matrix-Zelle
 * sind ohne Tooltip lesbar — Antippen bzw. Klick einer Zelle klappt die
 * Begründung als Zeile unter dem Mitarbeiter auf.
 *
 * Profile: Desktop 1440x900 (Maus + Tastatur) und Pixel 7 (Touch-Tap).
 * Zusätzlich wird per Bounding-Box geprüft, dass der Detailblock beim
 * horizontalen Scrollen der Matrix im Sichtfenster bleibt und nicht clippt.
 */
import { expect, test, type Locator, type Page } from '@playwright/test';
import { DETAILS, SCROLLER, TAGE, setupTeamMatrixApi, zelle } from './fixtures/teamMatrixZellen';

const SHOT_DIR = 'test-results/team-matrix-zelleninfo';

async function assertCleanLayout(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow).toBeLessThanOrEqual(2);
}

/** Der Detailblock liegt vollständig im Sichtfenster des Matrix-Scrollers. */
async function expectImSichtfenster(page: Page) {
  const geo = await page.evaluate(
    ({ scrollerSel, detailsSel }) => {
      const scroller = document.querySelector(scrollerSel);
      const details = document.querySelector(detailsSel);
      if (!(scroller instanceof HTMLElement) || !(details instanceof HTMLElement)) return null;
      const s = scroller.getBoundingClientRect();
      const d = details.getBoundingClientRect();
      return {
        scrollLeft: scroller.scrollLeft,
        scrollWidth: scroller.scrollWidth,
        clientWidth: scroller.clientWidth,
        sLinks: s.left,
        sRechts: s.right,
        dLinks: d.left,
        dRechts: d.right,
        breite: d.width,
        textBreite: details.scrollWidth,
        textSichtbar: details.clientWidth,
      };
    },
    { scrollerSel: SCROLLER, detailsSel: DETAILS },
  );
  if (!geo) throw new Error('Matrix-Scroller oder Detailblock nicht gefunden');
  expect(geo.dLinks).toBeGreaterThanOrEqual(geo.sLinks - 1);
  expect(geo.dRechts).toBeLessThanOrEqual(geo.sRechts + 1);
  expect(Math.abs(geo.breite - geo.clientWidth)).toBeLessThanOrEqual(2);
  expect(geo.textBreite).toBeLessThanOrEqual(geo.textSichtbar + 1);
  return geo;
}

async function naechsterFrame(page: Page) {
  await page.evaluate(
    () =>
      new Promise<void>((aufloesen) =>
        requestAnimationFrame(() => requestAnimationFrame(() => aufloesen())),
      ),
  );
}

async function enableDarkMode(page: Page) {
  const toggle = page.getByTestId('color-mode-toggle');
  if ((await toggle.getAttribute('aria-pressed')) !== 'true') {
    await toggle.click();
    await expect(toggle).toHaveAttribute('aria-pressed', 'true');
  }
}

async function expectVollstaendigeDetails(page: Page) {
  const block = page.locator(DETAILS);
  await expect(block).toBeVisible();
  await expect(block).toContainText('Anna Beispiel');
  await expect(block).toContainText('Mi, 02.12.2026');
  await expect(block).toContainText('Unvollständig');
  await expect(block).toContainText('Gehen-Stempel fehlt');
  await expect(block).toContainText('Pause kürzer als gesetzlich');
  await expect(block).toContainText('Ruhezeit zum Folgetag nur 10,5 h');
  await expect(block).toContainText(
    'Export gesperrt: Offener Korrekturantrag vom 02.12.',
  );
}

/**
 * Zelle gezielt ins freie Sichtfenster holen (vertikal Mitte, horizontal rechts
 * der haftenden Namensspalte) — wie ein Nutzer scrollt, bevor er antippt.
 */
async function inSicht(cell: Locator) {
  await cell.evaluate((el) => {
    el.scrollIntoView({ block: 'center', inline: 'center' });
    const scroller = el.closest('.overflow-x-auto');
    const namensSpalte = scroller?.querySelector('tbody th');
    if (!(scroller instanceof HTMLElement)) return;
    const s = scroller.getBoundingClientRect();
    const c = el.getBoundingClientRect();
    const sticky = namensSpalte instanceof HTMLElement ? namensSpalte.offsetWidth : 0;
    const zielMitte = s.left + sticky + (scroller.clientWidth - sticky) / 2;
    scroller.scrollLeft += c.left + c.width / 2 - zielMitte;
  });
}

/** Gemeinsamer Ablauf für Maus/Klick und Touch-Tap. Liefert die Seitenfehler. */
async function workflow(page: Page, profil: 'desktop' | 'mobil') {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await setupTeamMatrixApi(page);
  await page.goto('/kalender');
  const canvas = page.getByTestId('canvas-kalender-team-matrix');
  await expect(canvas).toBeVisible();
  // Geometrie-Checks vergeleichen Pixel: erst nach geladenen Schriften messen.
  await page.evaluate(() => document.fonts.ready);

  const bedienen = async (target: Locator) =>
    profil === 'mobil' ? target.tap() : target.click();
  const zelleBedienen = async (id: string, datum: string) => {
    const target = zelle(page, id, datum);
    await inSicht(target);
    await bedienen(target);
  };
  const zelleVoll = zelle(page, 'u1', TAGE[1]);

  // Vorher: Begründung nur im title-Tooltip der Zelle.
  await expect(zelleVoll).toHaveAttribute('title', /Fehlbuchungen: Gehen-Stempel fehlt/);
  await expect(page.locator(DETAILS)).toHaveCount(0);
  // Der Accessible Name trägt Status, Stunden und Begründung ohne Tooltip.
  await expect(zelleVoll).toHaveAccessibleName(
    /Anna Beispiel, .*02\.12\.2026 – Unvollständig, 6,50 h – Fehlbuchungen: Gehen-Stempel fehlt/,
  );

  await zelleBedienen('u1', TAGE[1]);
  await expectVollstaendigeDetails(page);
  await expect(zelleVoll).toHaveAttribute('aria-expanded', 'true');
  await expect(zelleVoll).toHaveAttribute(
    'aria-controls',
    await page.locator(DETAILS).getAttribute('id'),
  );
  await expect(page.locator(DETAILS)).toHaveCount(1);
  // Der Block sitzt direkt unter der Zeile des Mitarbeiters.
  const zeile = await canvas.locator('tbody tr').nth(0).boundingBox();
  const block = await page.locator(DETAILS).boundingBox();
  if (!zeile || !block) throw new Error('Zeile oder Detailblock ohne Bounding-Box');
  expect(Math.abs(block.y - (zeile.y + zeile.height))).toBeLessThanOrEqual(2);
  await expectImSichtfenster(page);

  // Erneutes Antippen schließt, danach wieder öffnen.
  await zelleBedienen('u1', TAGE[1]);
  await expect(page.locator(DETAILS)).toHaveCount(0);
  await expect(zelleVoll).toHaveAttribute('aria-expanded', 'false');
  await zelleBedienen('u1', TAGE[1]);
  await expectVollstaendigeDetails(page);

  // Eine andere Zelle übernimmt: nur ein Block, nur deren Inhalt.
  await zelleBedienen('u2', TAGE[0]);
  const blockArbzg = page.locator(DETAILS);
  await expect(blockArbzg).toHaveCount(1);
  await expect(blockArbzg).toContainText('Max Beispiel');
  await expect(blockArbzg).toContainText('ArbZG-Verstoß');
  await expect(blockArbzg).toContainText('Tagesarbeitszeit über 10 h');
  await expect(blockArbzg).not.toContainText('Gehen-Stempel fehlt');
  await expect(zelleVoll).toHaveAttribute('aria-expanded', 'false');

  // Feiertagsname aus dem Spaltenkopf-Tooltip steht im Block.
  await zelleBedienen('u3', TAGE[5]);
  await expect(page.locator(DETAILS)).toContainText('1. Advent');

  // Zelle ohne Befund sagt das ausdrücklich.
  await zelleBedienen('u3', TAGE[0]);
  await expect(page.locator(DETAILS)).toContainText('Bernd Beispiel');
  await expect(page.locator(DETAILS)).toContainText('Vollständig');
  await expect(page.locator(DETAILS)).toContainText('Keine Fehlbuchungen');

  // „Schließen“ blendet den Block aus und setzt den Fokus zurück auf die Zelle.
  await bedienen(
    page.locator(DETAILS).getByRole('button', { name: 'Details schließen' }),
  );
  await expect(page.locator(DETAILS)).toHaveCount(0);
  await expect(zelle(page, 'u3', TAGE[0])).toBeFocused();

  // Client-Filter (Schnellsuche) blendet die Zeile aus → kein verwaister Block;
  // ohne Filter ist die aufgeklappte Zeile wieder da.
  await zelleBedienen('u1', TAGE[1]);
  await expectVollstaendigeDetails(page);
  const suche = page.getByTestId('team-matrix-search');
  await suche.fill('Bernd');
  await expect(page.locator(DETAILS)).toHaveCount(0);
  await expect(canvas.getByText('Anna Beispiel', { exact: true })).toHaveCount(0);
  await suche.fill('');
  await expectVollstaendigeDetails(page);

  // Umfangs-Filter lädt die Matrix neu → nichts bleibt aufgeklappt.
  await page.getByTestId('team-matrix-kolonne-filter').selectOption('__ohne__');
  await expect(canvas.getByText('Bernd Beispiel', { exact: true })).toBeVisible();
  await expect(page.locator(DETAILS)).toHaveCount(0);
  await page.getByRole('button', { name: 'Matrix-Filter zurücksetzen' }).click();
  await expect(canvas.getByText('Anna Beispiel', { exact: true })).toBeVisible();
  await expect(page.locator(DETAILS)).toHaveCount(0);
  await zelleBedienen('u1', TAGE[1]);
  await expectVollstaendigeDetails(page);

  await assertCleanLayout(page);
  await page.screenshot({
    path: `${SHOT_DIR}/team-matrix-${profil}-detail-offen.png`,
    scale: 'css',
  });
  return errors;
}

test.describe('Team-Matrix Zell-Details ohne Tooltip (#65)', () => {
  test('Desktop: Klick, Tastatur (Escape), Vollbild, Filter, Dark Mode', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'Läuft nur im Desktop-Projekt');

    const errors = await workflow(page, 'desktop');
    const canvas = page.getByTestId('canvas-kalender-team-matrix');

    // Vollbild: Escape innerhalb der Matrix schließt nur den Block (Fokus bleibt
    // auf der Zelle), das Vollbild bleibt. Escape an der Arbeitsfläche selbst
    // (Fokus auf „Zurück“) beendet das Vollbild und lässt die Zeile aufgeklappt —
    // der Block ist keine Schicht über der Matrix.
    await page.getByTestId('canvas-maximize-kalender-team-matrix').click();
    await expect(canvas).toHaveAttribute('data-maximized', 'true');
    await expect(page.locator(DETAILS)).toBeVisible();
    await expectImSichtfenster(page);
    await page.screenshot({ path: `${SHOT_DIR}/team-matrix-desktop-vollbild-detail-offen.png` });
    await zelle(page, 'u1', TAGE[1]).focus();
    await page.keyboard.press('Escape');
    await expect(page.locator(DETAILS)).toHaveCount(0);
    await expect(canvas).toHaveAttribute('data-maximized', 'true');
    await expect(zelle(page, 'u1', TAGE[1])).toBeFocused();
    await zelle(page, 'u1', TAGE[0]).focus();
    await page.keyboard.press('Enter');
    await expect(page.locator(DETAILS)).toContainText('Anna Beispiel');
    await page.getByTestId('canvas-close-kalender-team-matrix').focus();
    await page.keyboard.press('Escape');
    await expect(canvas).toHaveAttribute('data-maximized', 'false');
    await expect(page.locator(DETAILS)).toBeVisible();

    // Tastatur: Fokus auf der Zelle, Escape schließt, Fokus bleibt.
    await zelle(page, 'u1', TAGE[0]).focus();
    await page.keyboard.press('Escape');
    await expect(page.locator(DETAILS)).toHaveCount(0);
    await expect(zelle(page, 'u1', TAGE[0])).toBeFocused();
    // Der Vollbild-Button blendet nach dem Vollbild zurück; Ruhezustand abwarten.
    await page
      .getByTestId('canvas-maximize-kalender-team-matrix')
      .evaluate((el) =>
        Promise.all(
          el.getAnimations({ subtree: true }).map((animation) => animation.finished),
        ),
      );
    await page.screenshot({ path: `${SHOT_DIR}/team-matrix-desktop-geschlossen.png` });

    await enableDarkMode(page);
    await zelle(page, 'u1', TAGE[1]).click();
    await expectVollstaendigeDetails(page);
    await page.locator(DETAILS).scrollIntoViewIfNeeded();
    await assertCleanLayout(page);
    await page.screenshot({
      path: `${SHOT_DIR}/team-matrix-desktop-dark-detail-offen.png`,
    });

    expect(errors).toEqual([]);
  });

  test('Pixel 7: Touch-Tap öffnet die Begründung, Block haftet beim Scrollen im Fenster', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'mobil', 'Läuft nur im Mobil-Projekt (Touch)');

    const errors = await workflow(page, 'mobil');
    const scroller = page.locator(SCROLLER);
    const links = await expectImSichtfenster(page);
    expect(links.scrollWidth).toBeGreaterThan(links.clientWidth);

    // Ganz nach rechts gescrollt: Block haftet links und ist vollständig lesbar.
    await scroller.evaluate((el) => {
      el.scrollLeft = el.scrollWidth;
    });
    await naechsterFrame(page);
    const rechts = await expectImSichtfenster(page);
    expect(rechts.scrollLeft).toBeGreaterThan(0);
    await assertCleanLayout(page);
    await page.screenshot({
      path: `${SHOT_DIR}/team-matrix-mobil-detail-scroll-rechts.png`,
      scale: 'css',
    });
    await page.locator(DETAILS).getByRole('button', { name: 'Details schließen' }).tap();
    await expect(page.locator(DETAILS)).toHaveCount(0);

    // Ohne offenen Block sieht die Matrix unverändert aus.
    await scroller.evaluate((el) => {
      el.scrollLeft = 0;
    });
    await page.screenshot({ path: `${SHOT_DIR}/team-matrix-mobil-geschlossen.png`, scale: 'css' });

    expect(errors).toEqual([]);
  });
});
