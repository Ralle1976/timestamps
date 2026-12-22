/**
 * #125 – Urlaubskonto-Darstellung: ISO- statt deutsche Datumsformate, Punkt
 * statt Komma, negative Reste in Grün, Ehemalige ohne Kennzeichnung, sechs
 * Karten in einem 5-Spalten-Raster.
 *
 * Szenario: Ein Admin öffnet /urlaubskonto (eigenes Konto mit negativem
 * Rest), prüft einen Wunschzeitraum auf Kollisionen und liest die
 * Kontenliste mit Aktiven, einem Ehemaligen und einem Konto ohne Stammsatz.
 *
 * Die App läuft als Vite-Dev-Server, alle API-Antworten kommen aus
 * fix-125-urlaubskonto-format-fixtures.ts.
 */
import { test, expect, type Locator, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import {
  deDatum,
  kartenMessen,
  plusEinTag,
  seiteOeffnen,
} from './fix-125-urlaubskonto-format-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof', 'qa-125-urlaubskonto-format');
const STAND = 'section[aria-labelledby="stand-heading"]';

async function foto(ziel: Locator, projekt: string, name: string): Promise<void> {
  fs.mkdirSync(AUSGABE, { recursive: true });
  await ziel.scrollIntoViewIfNeeded();
  await ziel.screenshot({ path: path.join(AUSGABE, `${projekt}-${name}.png`) });
}

/** Messwerte je Schritt für den QA-Bericht (ein JSON pro Projekt). */
function bericht(projekt: string, name: string, inhalt: unknown): void {
  fs.mkdirSync(AUSGABE, { recursive: true });
  const datei = path.join(AUSGABE, `bericht-${projekt}.json`);
  const alt: Record<string, unknown> = fs.existsSync(datei)
    ? JSON.parse(fs.readFileSync(datei, 'utf8'))
    : {};
  fs.writeFileSync(datei, JSON.stringify({ ...alt, [name]: inhalt }, null, 2));
}

/** Mobil wie am Abend getestet: dunkles Farbschema. */
async function farbschema(page: Page, projekt: string): Promise<void> {
  await page.emulateMedia({ colorScheme: projekt === 'mobil' ? 'dark' : 'light' });
}

/** Scrollt das Ziel in die Bildmitte und nennt ein anderes Element, das über seiner Mitte liegt. */
async function deckung(ziel: Locator): Promise<string | null> {
  await ziel.evaluate((el) => el.scrollIntoView({ block: 'center', inline: 'nearest' }));
  return ziel.evaluate((el) => {
    const r = el.getBoundingClientRect();
    const vorne = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    if (!vorne || vorne === el || el.contains(vorne)) return null;
    return `${vorne.tagName.toLowerCase()} ${vorne.getAttribute('data-testid') ?? ''} class="${vorne.getAttribute('class') ?? ''}"`;
  });
}

/** Horizontale Ausdehnung der Seite über den sichtbaren Bereich (0 = keine). */
function seitenUeberlauf(page: Page): Promise<number> {
  return page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
}

test.describe('#125 Urlaubskonto-Formate und Statusfarben', () => {
  test('Mein Stand: Komma statt Punkt, Verfallsdatum deutsch, negativer Rest rot', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    await seiteOeffnen(page);
    const stand = page.locator(STAND);
    const karte = (label: string) => stand.locator('.grid > div').filter({ hasText: label });
    const werte = ['30,0', '30,0', '0,0', '0,0', '30,5', '-0,5'];

    await expect(stand).toContainText('Übertrag Vorjahr gültig bis 31.03.2027');
    await expect(stand).not.toContainText(/20\d\d-\d\d-\d\d/);
    await expect(stand.locator('.grid > div p:nth-of-type(2) span:first-child')).toHaveText(werte);

    // Negativer Rest ist kein Erfolg: rot statt grün, und die Zahl liegt frei.
    const rest = karte('Verbleibend').locator('span').first();
    await expect(rest).toHaveClass(/text-danger-600/);
    await expect(rest).not.toHaveClass(/text-success-600/);
    const deckt = await deckung(rest);
    if (projekt === 'mobil' && deckt && /scenario/i.test(deckt)) {
      // #126 (eigener Auftrag): der fixierte Szenario-Guide-Button liegt je nach Scrollposition über der Karte.
      testInfo.annotations.push({ type: '#126', description: `Restwert verdeckt durch: ${deckt}` });
    } else {
      expect(deckt, 'Restwert liegt frei').toBeNull();
    }

    const karten = await kartenMessen(page);
    for (const k of karten) {
      expect(k.ueberstand, `${k.key}: Einheit ragt über die Karte`).toBeLessThanOrEqual(0);
      expect(k.gleicheZeile, `${k.key}: Einheit steht unter der Zahl`).toBe(true);
    }
    const zeilen = new Set(karten.map((k) => k.y)).size;
    // Desktop: sechs Karten in einer Zeile. Mobil: zwei Spalten, drei Zeilen.
    expect(zeilen).toBe(projekt === 'mobil' ? 3 : 1);
    const ueberlauf = await seitenUeberlauf(page);
    expect(ueberlauf, 'seite breiter als der Bildschirm').toBeLessThanOrEqual(0);

    await page.screenshot({ path: path.join(AUSGABE, `${projekt}-1-seite-oben.png`) });
    await foto(stand, projekt, '1-mein-stand');
    bericht(projekt, 'mein-stand', { werte, karten, zeilen, seitenUeberlauf: ueberlauf, deckt });
  });

  test('Kontenliste: Ehemalige gekennzeichnet, Rest nach Vorzeichen gefärbt', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    await seiteOeffnen(page);
    const tabelle = page.locator('section[aria-labelledby="konten-heading"] table').first();
    const zellen = (name: string) => tabelle.getByRole('row', { name: new RegExp(name) }).locator('td');
    const rest = (name: string) => zellen(name).nth(6);

    // Neunte Zelle: „Bearbeiten“ aus #123; dessen Vertreter-/Eintritt-/Austritt-Zeile steht
    // unter dem Namen. toHaveText liest textContent – zwischen Badge und Zeile steht dort
    // kein Leerzeichen, obwohl sie auf getrennten Zeilen liegen.
    await expect(zellen('Erik Ehemalig')).toHaveText([
      'Erik Ehemalig#102 AusgeschiedenAustritt: 30.09.2026', '20,0 Tage', '20,0 Tage', '2,5 Tage', '0,0 Tage', '26,0 Tage', '-3,5 Tage', '31.03.2027', 'Bearbeiten',
    ]);
    await expect(zellen('Anna Aktiv')).toHaveText([
      'Anna Aktiv#101', '25,0 Tage', '25,0 Tage', '3,0 Tage', '+2,0 Tage', '15,5 Tage', '14,5 Tage', '31.03.2027', 'Bearbeiten',
    ]);
    // Konto ohne Stammsatz: kein Kennzeichen, Anzeige über die Konto-ID.
    await expect(zellen('22345678')).toHaveText([
      '22345678', '10,0 Tage', '10,0 Tage', '0,0 Tage', '0,0 Tage', '8,0 Tage', '2,0 Tage', '31.03.2027', 'Bearbeiten',
    ]);

    await expect(rest('Anna Aktiv')).toHaveClass(/text-success-600/);
    await expect(rest('Erik Ehemalig')).toHaveClass(/text-danger-600/);
    await expect(rest('Erik Ehemalig')).not.toHaveClass(/text-success-600/);
    await expect(tabelle).not.toContainText(/20\d\d-\d\d-\d\d/);

    const badge = tabelle.getByText('Ausgeschieden', { exact: true });
    await expect(badge).toHaveCount(1);
    await expect(badge).toHaveAttribute('title', /ausgeschieden/);
    const badgeDeckt = await deckung(badge);
    expect(badgeDeckt, 'Ausgeschieden-Badge liegt frei').toBeNull();
    const ueberlauf = await seitenUeberlauf(page);
    expect(ueberlauf, 'Tabelle weitet die Seite').toBeLessThanOrEqual(0);

    const lauf = tabelle.locator('..');
    await foto(lauf, projekt, '2-kontenliste');
    let restDeckt: string | null = null;
    if (projekt === 'mobil') {
      // Die Tabelle scrollt in ihrem eigenen Bereich bis zur Rest-Spalte. Seit #230
      // klebt die Namensspalte links: die Rest-Spalte wird an deren rechten Rand
      // gescrollt und muss dort frei liegen.
      await lauf.evaluate((el) => {
        const zellenDerZeile = [...el.querySelectorAll('tbody tr')].find((tr) =>
          tr.textContent?.includes('Erik Ehemalig'),
        )?.querySelectorAll('td');
        if (!zellenDerZeile) throw new Error('Zeile „Erik Ehemalig“ fehlt');
        const [name, rest] = [zellenDerZeile[0], zellenDerZeile[6]];
        el.scrollLeft += rest.getBoundingClientRect().left - name.getBoundingClientRect().right;
      });
      await expect(rest('Erik Ehemalig')).toBeInViewport();
      restDeckt = await deckung(rest('Erik Ehemalig'));
      await foto(lauf, projekt, '2b-kontenliste-rechts');
    }
    bericht(projekt, 'kontenliste', {
      badge: await badge.innerText(),
      badgeFrei: badgeDeckt === null,
      seitenUeberlauf: ueberlauf,
      restFrei: restDeckt === null,
    });
    if (projekt === 'mobil') {
      expect(restDeckt, 'Rest-Spalte liegt neben dem klebenden Namen frei').toBeNull();
    }
  });

  test('Kollisionsprüfung und Matrix: Labels statt API-Typen, Datumsangaben deutsch', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    await farbschema(page, projekt);
    const server = await seiteOeffnen(page);
    const matrix = page.locator('section[aria-labelledby="abwesenheits-matrix-heading"]');
    await expect(matrix).toContainText('12,5 T');

    // Matrix: Tooltip des Eintrags und Kollisions-Zusammenfassung im deutschen Format.
    const von = server.matrix.von;
    expect(von, 'Matrix-Zeitraum aus der Anfrage').toMatch(/^\d{4}-\d{2}-\d{2}$/);
    const zelle = matrix.getByRole('row', { name: /Anna Aktiv/ }).locator('td[title]').first();
    await expect(zelle).toHaveAttribute('title', new RegExp(`${deDatum(von)} – ${deDatum(plusEinTag(von))}`));
    await expect(zelle).not.toHaveAttribute('title', /20\d\d-\d\d-\d\d/);
    const kollision = matrix
      .getByText('Erkannte Team- & Vertreter-Kollisionen im sichtbaren Zeitraum')
      .locator('xpath=../following-sibling::ul[1]')
      .locator('li')
      .first();
    await expect(kollision).toContainText(deDatum(von));
    await expect(kollision).not.toContainText(von);
    // Der Spaltenkopf nennt den Kollisionstag im deutschen Format (Screenreader).
    await expect(matrix.getByRole('columnheader', { name: new RegExp(`Kollision am ${deDatum(von)}`) })).toHaveCount(1);
    await expect(matrix.getByRole('columnheader', { name: /20\d\d-\d\d-\d\d/ })).toHaveCount(0);

    // Wunschzeitraum prüfen: Label statt API-Typ, Datum deutsch, Vertreter-Hinweis bleibt.
    const pruefung = page.locator('section[aria-labelledby="kollision-heading"]');
    await pruefung.getByLabel('Von').fill('2027-01-04');
    await pruefung.getByLabel('Bis').fill('2027-01-08');
    await pruefung.getByRole('button', { name: 'Zeitraum prüfen' }).click();
    const liste = pruefung.locator('ul');
    await expect(liste).toContainText('Urlaub: 04.01.2027 – 08.01.2027');
    await expect(liste).toContainText('Überstundenabbau: 06.01.2027 – 06.01.2027');
    await expect(liste).not.toContainText(/20\d\d-\d\d-\d\d/);
    await expect(liste).not.toContainText(/(urlaub|fza):/);
    await expect(liste.getByText('Ihr Vertreter')).toHaveCount(1);

    await foto(matrix, projekt, '4-matrix');
    await foto(pruefung, projekt, '3-kollisionen');
    bericht(projekt, 'kollisionen-und-matrix', {
      matrix: server.matrix,
      tooltip: await zelle.getAttribute('title'),
      kollision: (await kollision.innerText()).replace(/\s+/g, ' '),
      liste: (await liste.innerText()).replace(/\s+/g, ' '),
    });
  });

  test('Raster: sechs Karten in einer Zeile ab Tablet-Querformat', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'Breakpoints betreffen nur den Desktop');
    await seiteOeffnen(page);
    const messung: Record<string, unknown> = {};
    for (const breite of [1024, 1280, 1440]) {
      await page.setViewportSize({ width: breite, height: 900 });
      const karten = await kartenMessen(page);
      expect(new Set(karten.map((k) => k.y)).size, `${breite}px: Karten in einer Zeile`).toBe(1);
      for (const k of karten) {
        expect(k.ueberstand, `${breite}px ${k.key}: Einheit ragt über die Karte`).toBeLessThanOrEqual(0);
        expect(k.gleicheZeile, `${breite}px ${k.key}: Einheit unter der Zahl`).toBe(true);
        expect(k.labelZeilen, `${breite}px ${k.key}: Label umbrochen`).toBe(1);
      }
      messung[breite] = karten;
    }
    bericht('desktop', 'raster', messung);
  });
});
