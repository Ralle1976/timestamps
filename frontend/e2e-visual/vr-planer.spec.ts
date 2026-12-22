/**
 * Visual-Proof des VR-Leitstands (S-VR-Planer): 3D-Bühne mit Schichtplanwand,
 * Stationen und Aktionsflügeln, der 2D-Zwilling derselben Panels und die
 * Info-Panels. Screenshots in 1920×1080 (Desktop), 393×852 (Mobil) und
 * 852×393 (Landscape). Die XR-Session lässt sich im Headless-Browser nicht
 * starten — ihre beiden Exit-Wege decken die Unit-Tests ab; hier wird die
 * Bedienung der Flächen und der Kamera (Maus, Mausrad, Touch, Pinch) im echten Render geprüft.
 *
 * Die API ist gemockt (ms14-api-fixtures.ts) — am Node gibt es keine Datenbank.
 */
import { expect, test, type Page } from '@playwright/test';
import path from 'node:path';
import { mockApi, setupAuth } from './ms14-api-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof');

/** Viewport je Playwright-Projekt: Landscape läuft wie Desktop mit Maus. */
const ANSICHTEN = {
  desktop: { breite: 1920, hoehe: 1080, projekt: 'desktop' },
  mobil: { breite: 393, hoehe: 852, projekt: 'mobil' },
  quer: { breite: 852, hoehe: 393, projekt: 'desktop' },
} as const;
type Ansicht = keyof typeof ANSICHTEN;

const KPI = {
  stand: '2026-12-08T09:30:00+01:00',
  mitarbeiter: { gesamt: 38, aktiv: 34, heute_im_dienst: 27, heute_offen: 3 },
  heute: { gekommen: 24, gegangen: 2, offene_schichten: 3 },
  antraege: { offen: 4, krank: 1 },
  korrekturen: { offen: 1, rueckfrage: 2 },
  monatsabschluss: { stufe: 'Freigegeben', stufe_nummer: 3, abgeschlossen: 31, gesamt: 38 },
  audit: { integritaet_prozent: 99.6, eintraege: 1204 },
  ueberstunden_stunden: 47.5,
  urlaub: { offene_antraege_tage: 6, resturlaub_tage: 112 },
  export: { gesperrt: true, letzter_lauf: '2026-12-01T06:00:00+01:00' },
  hinweise: { offen: 2 },
  fehler: ['ueberstunden'],
};

const API_KEYS = [
  { id: 'k-1', tenant_id: 't', name: 'Buchhaltung', prefix: 'zk_demo_71c4', scope: 'read', is_active: true, letzte_nutzung_am: '2026-12-07T22:10:00+01:00', gueltig_bis: null, created_at: '2026-10-02T10:00:00+02:00' },
  { id: 'k-2', tenant_id: 't', name: 'Disposition Sync', prefix: 'zk_demo_5b90', scope: 'read_write', is_active: true, letzte_nutzung_am: null, gueltig_bis: '2027-06-30T12:00:00+02:00', created_at: '2026-11-18T09:00:00+01:00' },
  { id: 'k-3', tenant_id: 't', name: 'Altes CRM', prefix: 'zk_demo_0d37', scope: 'admin', is_active: false, letzte_nutzung_am: '2026-08-14T07:45:00+02:00', gueltig_bis: null, created_at: '2026-01-05T12:00:00+01:00' },
];

async function oeffnen(page: Page): Promise<void> {
  await setupAuth(page);
  await mockApi(page, { kpi: KPI, apiKeys: API_KEYS });
  await page.goto('/cockpit/vr');
  await expect(page.getByTestId('vr-room-panel')).toBeVisible();
  // Board, KPI und alle fünf Sculta-Modelle stehen, bevor der erste Screenshot fällt —
  // signalisiert über das data-Attribut der Statusleiste (kein Debug-Text in der UI).
  await expect(page.getByTestId('vr-stage-status')).toHaveAttribute('data-modelle', '5', { timeout: 30_000 });
  await expect(page.getByRole('tab', { name: /Konflikt-Inbox/ })).toBeVisible();
}

async function schuss(page: Page, name: string, ansicht: Ansicht, voll = false) {
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(400); // OrbitControls-Dämpfung auslaufen lassen
  await page.screenshot({ path: path.join(AUSGABE, `vr-planer-${name}-${ansicht}.png`), fullPage: voll, scale: 'css' });
}

/** Fläche der Bühne (Canvas inkl. Statuszeile) allein — für die Detailprüfung der Texturen. */
async function buehne(page: Page, name: string, ansicht: Ansicht) {
  await page.getByTestId('vr-cockpit-canvas-host').locator('..').screenshot({
    path: path.join(AUSGABE, `vr-planer-${name}-${ansicht}.png`),
  });
}

/** Mitte der Wand anvisieren — im Bereich der mittleren Zeilen, unter dem Kopf und über dem Fuß. */
async function wandAnvisieren(page: Page): Promise<{ x: number; y: number }> {
  const box = (await page.getByTestId('vr-cockpit-canvas-host').boundingBox())!;
  const x = box.x + box.width * 0.5;
  const y = box.y + box.height * 0.45;
  return { x, y };
}

/** Zwei Finger auseinanderziehen — der Zoom der Bühne auf Touch-Geräten (zwei Finger = Dolly). */
async function pinch(page: Page, mitte: { x: number; y: number }): Promise<void> {
  const cdp = await page.context().newCDPSession(page);
  const finger = (abstand: number) =>
    [abstand, -abstand].map((dx, id) => ({ x: mitte.x + dx, y: mitte.y, id, radiusX: 4, radiusY: 4, force: 1 }));
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: finger(40) });
  for (let i = 1; i <= 6; i++) {
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: finger(40 + i * 22) });
    await page.waitForTimeout(40);
  }
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await cdp.detach();
}

for (const [ansicht, { breite, hoehe, projekt }] of Object.entries(ANSICHTEN) as [Ansicht, (typeof ANSICHTEN)[Ansicht]][]) {
  test.describe(`VR-Leitstand ${breite}×${hoehe}`, () => {
    test.skip(({ isMobile }) => isMobile !== (projekt === 'mobil'), `läuft nur im Projekt ${projekt}`);

    test('Bühne, Wand per Zeiger wählen, Panels wechseln', async ({ page }, testInfo) => {
      const fehler: string[] = [];
      page.on('pageerror', (e) => fehler.push(e.message));
      await page.setViewportSize({ width: breite, height: hoehe });
      await oeffnen(page);

      // Käufer-Veto-Nachweis (Mobil): Die Statusleiste der Bühne klebt über der fixen
      // Bottom-Nav statt hinter ihr zu verschwinden — im Ruhezustand und nach Scroll.
      if (testInfo.project.name === 'mobil') {
        const ueberNav = async () => {
          const status = await page.getByTestId('vr-stage-status').boundingBox();
          const nav = await page.getByTestId('mobile-bottom-nav').boundingBox();
          return !!status && !!nav && status.y + status.height <= nav.y + 1;
        };
        expect(await ueberNav(), 'Statusleiste der Bühne muss über der Bottom-Nav stehen').toBe(true);
        await page.mouse.wheel(0, 240);
        await page.waitForTimeout(150);
        expect(await ueberNav(), 'Statusleiste muss auch nach Scroll über der Bottom-Nav stehen').toBe(true);
      }

      // Mobil und Quer: die fünf Stationen stehen mit Zahl im lesbaren 2D-Block — die Leiste
      // im Raum ist dort zu klein. Im Quer-Format passt der ganze Block in den Bildschirm.
      if (testInfo.project.name === 'mobil' || ansicht === 'quer') {
        const stationen = page.getByTestId('vr-stage-stationen');
        await expect(stationen).toBeVisible();
        await expect(stationen).toContainText('Mitarbeiter');
        await expect(stationen).toContainText('Baustellen & Aufträge');
        await expect(stationen).toHaveCSS('font-size', '13px');
      }
      if (ansicht === 'quer') {
        await page.getByTestId('vr-stage-status').scrollIntoViewIfNeeded();
        const status = (await page.getByTestId('vr-stage-status').boundingBox())!;
        expect(status.y + status.height, 'Statusblock muss im Quer-Format ganz in den Bildschirm passen').toBeLessThanOrEqual(hoehe + 1);
      }

      // 1) Ruhezustand: Leitstand mit Schichtplanwand, Stationen, Nav- und Werkzeugstreifen.
      await buehne(page, 'buehne', ansicht);
      await schuss(page, 'seite', ansicht);

      // 2) Zeiger auf die Wand: Hover nennt die Zelle, Klick/Tippen öffnet das Aktionspanel.
      const ziel = await wandAnvisieren(page);
      const touch = testInfo.project.name === 'mobil';
      if (!touch) {
        await page.mouse.move(ziel.x, ziel.y, { steps: 6 });
        await expect(page.getByTestId('vr-stage-ziel')).toContainText(/Zelle: .+ · (Tag|Früh|Spät|Nacht)/);
        await page.mouse.click(ziel.x, ziel.y);
      } else {
        await page.touchscreen.tap(ziel.x, ziel.y);
      }
      await expect(page.getByTestId('vr-aktion-formular')).toBeVisible();
      await schuss(page, 'aktion', ansicht, true);
      await buehne(page, 'aktion-buehne', ansicht);

      // 3) Nahaufnahme: Mausrad bzw. zwei Finger zoomen an die Wand — die Texturen müssen auch nah scharf bleiben.
      //    OrbitControls wendet das Dolly im Event an; der Render-on-demand-Loop muss es auch zeichnen.
      const host = page.getByTestId('vr-cockpit-canvas-host');
      const fern = await host.screenshot();
      if (touch) await pinch(page, ziel);
      else {
        await page.mouse.move(ziel.x, ziel.y);
        for (let i = 0; i < 3; i++) await page.mouse.wheel(0, -900);
      }
      await page.waitForTimeout(700);
      expect((await host.screenshot()).equals(fern), touch ? 'Zwei-Finger-Zoom muss das Bild ändern' : 'Mausrad-Zoom muss das Bild ändern').toBe(false);
      await buehne(page, 'wand-nah', ansicht);
      await page.getByRole('button', { name: 'Kamera zentrieren' }).click();

      // 4) Panel-Wechsel im Raum — die Tabs des 2D-Zwillings, per Klick oder Tippen.
      for (const panel of ['inbox', 'auswertung', 'audit', 'integrationen', 'hilfe'] as const) {
        await page.getByTestId(`vr-tab-${panel}`).click();
        await expect(page.getByTestId(`vr-tab-${panel}`)).toHaveAttribute('aria-selected', 'true');
        await buehne(page, `panel-${panel}`, ansicht);
      }
      await schuss(page, 'hilfe-seite', ansicht, true);

      expect(fehler, 'keine unbehandelten Fehler im Renderer').toEqual([]);

      // 5) „VR verlassen“ der Seite ohne Session: derselbe Weg wie die Fläche im Raum — zurück ins Cockpit.
      await page.getByTestId('leave-vr-btn').click();
      await expect(page).toHaveURL(/\/cockpit$/);
    });
  });
}
