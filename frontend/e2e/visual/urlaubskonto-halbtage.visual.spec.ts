/**
 * Geleiteter Workflow zu #226 – halbe Tage sind die kleinste Einheit der
 * Urlaubskonten. Anlage und Bearbeitung lehnen Vierteltage vor dem Senden ab,
 * halbe Tage gehen unverändert raus, und die 422 der API kommt deutsch im
 * Formular an. Harness wie ms12.visual.spec.ts: Auth aus localStorage, /api/v1
 * gemockt. Die 422 antwortet der Mock so, wie sie das Backend wirklich gibt
 * (tests/unit/test_urlaubskonto_halbtage_226.py).
 */
import { expect, test, type Locator, type Page } from '@playwright/test';
import { mkdir, writeFile } from 'node:fs/promises';

import { API, KONTO, MA_USER_2, STAND, mitMockApi } from './ms12.mock';

type Body = Record<string, unknown>;

/** Die 422 des Backends, Wort für Wort (Pydantic stellt „Value error, “ voran). */
const HALBTAGE_422 = {
  detail: [
    {
      type: 'value_error',
      loc: ['body', 'jahresanspruch_tage'],
      msg: 'Value error, jahresanspruch_tage muss in halben Tagen angegeben werden (z. B. 28 oder 28,5)',
      input: 30.25,
    },
  ],
};

function kontoAntwort(body: Body, name: string, pnr: string, anteilig: number, rest: number) {
  const konto = {
    ...KONTO,
    user_id: body.user_id ?? KONTO.user_id,
    mitarbeiter_name: name,
    personalnummer: pnr,
    jahresanspruch_tage: body.jahresanspruch_tage ?? KONTO.jahresanspruch_tage,
    uebertrag_tage: body.uebertrag_tage ?? KONTO.uebertrag_tage,
    vertreter_id: body.vertreter_id ?? null,
    eintrittsdatum: body.eintrittsdatum ?? null,
    austrittsdatum: body.austrittsdatum ?? null,
    notiz: body.notiz ?? null,
  };
  return {
    konto,
    stand: {
      ...STAND,
      jahresanspruch_tage: konto.jahresanspruch_tage,
      anspruch_anteilig_tage: anteilig,
      uebertrag_tage: konto.uebertrag_tage,
      verbleibend_tage: rest,
      gesamtkontingent_tage: rest,
    },
  };
}

/** POST und PATCH aufgezeichnet; `postStatus` lässt die Anlage die echte 422 antworten. */
async function schreibwegeMocken(page: Page) {
  const posts: Body[] = [];
  const patches: Body[] = [];
  const steuerung = { postStatus: 201 };

  await page.route(`**${API}/urlaubskonten`, async (route) => {
    if (route.request().method() !== 'POST') {
      await route.fallback();
      return;
    }
    const body = route.request().postDataJSON() as Body;
    posts.push(body);
    await route.fulfill({
      status: steuerung.postStatus,
      contentType: 'application/json',
      body: JSON.stringify(
        steuerung.postStatus === 422 ? HALBTAGE_422 : kontoAntwort(body, 'Erika Beispiel', '102', 25.7, 28.7),
      ),
    });
  });
  await page.route(`**${API}/urlaubskonten/*`, async (route) => {
    if (route.request().method() !== 'PATCH') {
      await route.fallback();
      return;
    }
    const body = route.request().postDataJSON() as Body;
    patches.push(body);
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(kontoAntwort(body, 'Max Mustermann', '101', 26.7, 20.7)),
    });
  });
  return { posts, patches, steuerung };
}

type Box = { x: number; y: number; breite: number; hoehe: number };

const schneiden = (a: Box, b: Box) =>
  a.x < b.x + b.breite && b.x < a.x + a.breite && a.y < b.y + b.hoehe && b.y < a.y + a.hoehe;

/** Aus der Bildmitte: ins Bild holbar, nicht beschnitten, nicht verdeckt. */
async function ausBildmitte(el: HTMLElement) {
  el.scrollIntoView({ block: 'center' });
  const r = el.getBoundingClientRect();
  const cx = Math.min(Math.max(r.left + r.width / 2, 1), window.innerWidth - 2);
  const cy = Math.min(Math.max(r.top + r.height / 2, 1), window.innerHeight - 2);
  const hit = document.elementFromPoint(cx, cy);
  return {
    imBild: r.left >= -1 && r.right <= window.innerWidth + 1 && r.top >= -1 && r.bottom <= window.innerHeight + 1,
    beschnitten: el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1,
    verdecktVon: hit !== null && hit !== el && !el.contains(hit) ? hit.tagName : null,
  };
}

/** Alles in einem Scroll-Stand auf Dokumentkoordinaten: Reihenfolge und
 *  Überlappung zeigen sich nur im selben Bild. Die Meldung steht mittig. */
async function anordnungMessen(page: Page, testId: string) {
  return page.evaluate((id) => {
    const form = document.querySelector(`[data-testid="${id}"]`)!;
    const feld = (text: string) => {
      const label = Array.from(form.querySelectorAll('label')).find((l) =>
        l.textContent?.trim().startsWith(text),
      );
      const input = label?.querySelector('input');
      if (!input) throw new Error(`kein Feld „${text}“ in ${id}`);
      return input;
    };
    const box = (el: Element) => {
      const r = el.getBoundingClientRect();
      return {
        x: Math.round(r.left),
        y: Math.round(r.top + window.scrollY),
        breite: Math.round(r.width),
        hoehe: Math.round(r.height),
      };
    };
    const meldung = form.querySelector('[role="alert"]');
    const senden = form.querySelector('button[type="submit"]');
    if (!meldung || !senden) throw new Error(`keine Meldung oder kein Senden-Knopf in ${id}`);
    meldung.scrollIntoView({ block: 'center' });
    const r = meldung.getBoundingClientRect();
    const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    return {
      thema: document.documentElement.getAttribute('data-theme'),
      viewport: `${window.innerWidth}x${window.innerHeight}`,
      breite: window.innerWidth,
      docUeberlauf: document.documentElement.scrollWidth > window.innerWidth + 1,
      meldungImBild: r.top >= -1 && r.bottom <= window.innerHeight + 1,
      meldungVerdecktVon: hit !== null && hit !== meldung && !meldung.contains(hit) ? hit.tagName : null,
      text: meldung.textContent?.trim() ?? '',
      boxen: {
        meldung: box(meldung),
        anspruch: box(feld('Jahresanspruch (Tage)')),
        uebertrag: box(feld('Übertrag (Tage)')),
        senden: box(senden),
      },
    };
  }, testId);
}

async function layoutPruefen(
  page: Page,
  suffix: string,
  tag: string,
  testId: string,
  thema: string,
): Promise<void> {
  const bericht = await anordnungMessen(page, testId);
  const form = page.getByTestId(testId);
  const ziele = {
    meldung: form.locator('[role="alert"]'),
    anspruch: form.getByLabel('Jahresanspruch (Tage) *'),
    uebertrag: form.getByLabel(/Übertrag \(Tage\)/),
    senden: form.getByRole('button', { name: /Konto anlegen|Änderungen speichern/ }),
  };
  const messungen: Record<string, Box & Awaited<ReturnType<typeof ausBildmitte>>> = {};
  for (const [name, ziel] of Object.entries(ziele)) {
    messungen[name] = { ...bericht.boxen[name], ...(await ziel.evaluate(ausBildmitte)) };
  }
  const paare: [string, string][] = [
    ['meldung', 'anspruch'], ['meldung', 'uebertrag'], ['meldung', 'senden'],
    ['anspruch', 'uebertrag'], ['anspruch', 'senden'], ['uebertrag', 'senden'],
  ];
  const ueberlappungen = paare
    .filter(([a, b]) => schneiden(messungen[a], messungen[b]))
    .map(([a, b]) => `${a}/${b}`);
  await mkdir('test-results/visual', { recursive: true });
  await writeFile(
    `test-results/visual/urlaubskonto-226-layout-${tag}-${suffix}.json`,
    JSON.stringify({ ...bericht, ziele: messungen, ueberlappungen }, null, 2),
  );

  const { meldung, anspruch, uebertrag, senden } = messungen;
  expect(bericht.thema).toBe(thema);
  expect(bericht.docUeberlauf).toBe(false);
  expect(bericht.meldungImBild).toBe(true);
  expect(bericht.meldungVerdecktVon).toBeNull();
  expect(ueberlappungen).toEqual([]);
  expect(meldung.y + meldung.hoehe, 'Meldung über den Feldern').toBeLessThanOrEqual(
    Math.min(anspruch.y, uebertrag.y),
  );
  expect(senden.y, 'Knopf unter den Feldern').toBeGreaterThanOrEqual(
    Math.max(anspruch.y + anspruch.hoehe, uebertrag.y + uebertrag.hoehe),
  );
  for (const [name, m] of Object.entries(messungen)) {
    expect(m.x >= 0 && m.x + m.breite <= bericht.breite + 1, `${name} ragt aus dem Viewport`).toBe(true);
    expect(m.imBild, `${name} im Bild`).toBe(true);
    expect(m.beschnitten, `${name} beschnitten`).toBe(false);
    expect(m.verdecktVon, `${name} verdeckt`).toBeNull();
  }
}

/** Bildnachweis als JPEG (klein genug fürs Repo). */
async function foto(ziel: Page | Locator, name: string) {
  await ziel.screenshot({ path: `test-results/visual/${name}.jpg`, type: 'jpeg', quality: 80 });
}

const MODI = [
  { name: 'hell', storage: 'light' },
  { name: 'dunkel', storage: 'dark' },
];

for (const modus of MODI) {
  test(`Urlaubskonto #226 [${modus.name}]: Vierteltage bleiben im Formular, halbe Tage gehen raus`, async ({ page }, testInfo) => {
    await page.addInitScript((mode) => localStorage.setItem('timestamps_color_mode', mode), modus.storage);
    await mitMockApi(page);
    const schreib = await schreibwegeMocken(page);
    const suffix = `${modus.name}-${testInfo.project.name}`;

    await page.goto('/urlaubskonto');
    const createForm = page.getByTestId('urlaubskonto-create-form');
    const anlageFehler = page.getByTestId('urlaubskonto-fehler');
    const anlegen = createForm.getByRole('button', { name: /Konto anlegen/ });
    await createForm.getByLabel('Mitarbeiter *').selectOption(MA_USER_2);

    // 1. Der Repro des Tickets: 30,25 / 0,75 – keine Anfrage, Hinweis auf halbe Tage
    await createForm.getByLabel('Jahresanspruch (Tage) *').fill('30.25');
    await createForm.getByLabel('Übertrag (Tage)').fill('0.75');
    await anlegen.click();
    await expect(anlageFehler).toContainText('Jahresanspruch muss in halben Tagen angegeben werden');
    expect(schreib.posts).toHaveLength(0);

    await layoutPruefen(page, suffix, 'anlage', 'urlaubskonto-create-form', modus.storage);
    await anlageFehler.scrollIntoViewIfNeeded();
    await foto(page, `urlaubskonto-226-anlage-${suffix}`);
    await foto(createForm, `urlaubskonto-226-anlage-formular-${suffix}`);

    // 2. Auch der Übertrag allein: 30 / 0,75
    await createForm.getByLabel('Jahresanspruch (Tage) *').fill('30');
    await createForm.getByLabel('Übertrag (Tage)').fill('0.75');
    await anlegen.click();
    await expect(anlageFehler).toContainText('Übertrag muss in halben Tagen angegeben werden');
    expect(schreib.posts).toHaveLength(0);

    // 3. 28,5 / 3,5 gehen unverändert raus
    await createForm.getByLabel('Jahresanspruch (Tage) *').fill('28.5');
    await createForm.getByLabel('Übertrag (Tage)').fill('3.5');
    await anlegen.click();
    await expect(page.getByTestId('urlaubskonto-erfolg')).toContainText('28,5 Tage');
    expect(schreib.posts).toHaveLength(1);
    expect(schreib.posts[0]).toMatchObject({ jahresanspruch_tage: 28.5, uebertrag_tage: 3.5 });

    // 4. Bearbeiten: 30,3 bleibt im Formular, 32,5 / 4,5 werden gespeichert
    await page.getByRole('button', { name: 'Urlaubskonto von Max Mustermann bearbeiten' }).click();
    const editForm = page.getByTestId('urlaubskonto-edit-form');
    const editFehler = page.getByTestId('urlaubskonto-edit-fehler');
    const speichern = editForm.getByRole('button', { name: /Änderungen speichern/ });
    await editForm.getByLabel('Jahresanspruch (Tage) *').fill('30.3');
    await speichern.click();
    await expect(editFehler).toContainText('Jahresanspruch muss in halben Tagen angegeben werden');
    expect(schreib.patches).toHaveLength(0);

    await layoutPruefen(page, suffix, 'bearbeiten', 'urlaubskonto-edit-form', modus.storage);
    await editFehler.scrollIntoViewIfNeeded();
    await foto(page, `urlaubskonto-226-bearbeiten-${suffix}`);

    await editForm.getByLabel('Jahresanspruch (Tage) *').fill('32.5');
    await editForm.getByLabel('Übertrag (Tage) *').fill('4.5');
    await speichern.click();
    await expect(page.getByTestId('urlaubskonto-erfolg')).toContainText('Max Mustermann');
    await expect(editForm).toBeHidden();
    expect(schreib.patches).toHaveLength(1);
    expect(schreib.patches[0]).toMatchObject({ jahresanspruch_tage: 32.5, uebertrag_tage: 4.5 });

    // 5. Antwortet die API mit ihrer 422 (hier auf eine Anlage, die das Formular
    //    durchlässt), steht der deutsche Text im Formular – ohne den Präfix von Pydantic
    await createForm.getByLabel('Mitarbeiter *').selectOption(MA_USER_2);
    await createForm.getByLabel('Jahresanspruch (Tage) *').fill('27.5');
    schreib.steuerung.postStatus = 422;
    await anlegen.click();
    await expect(anlageFehler).toContainText(
      'jahresanspruch_tage muss in halben Tagen angegeben werden (z. B. 28 oder 28,5)',
    );
    await expect(anlageFehler).not.toContainText('Value error');
    expect(schreib.posts).toHaveLength(2);
  });
}
