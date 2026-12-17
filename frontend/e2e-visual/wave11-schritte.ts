/**
 * Gemeinsame Schritte der Wave-11-Proofs: Seite vorbereiten (Login, Farbschema,
 * API-Stub, Konsolenfehler), Forensik-Zeitachse und Wunschbericht bis zum
 * Ergebnis fuehren, Farbschema pruefen, Screenshot aufnehmen.
 */
import { expect, type Page } from '@playwright/test';
import path from 'node:path';
import { ADMIN_USER, api, type Anfrage, type Antworten } from './wave11-fixtures';
import { FORENSIK } from './wave11-forensik-fixture';

export const AUSGABE = path.join(process.cwd(), 'visual-proof');
export type Farbmodus = 'light' | 'dark';

export const ANOMALIE_LABELS = [
  'Nach Festschreibung',
  'Rückwirkend',
  'Spät erfasst',
  'Drift-Spitze',
  'Nachtstempel',
  'Eigenentscheid',
  'Storno-Häufung',
  'Korrektur-Häufung',
];

/** Lucide-Klasse des Marker-Symbols je Schweregrad */
export const MARKER_FORM: Record<string, string> = {
  hoch: 'lucide-alert-octagon',
  mittel: 'lucide-alert-triangle',
  niedrig: 'lucide-info',
};

export interface Sitzung {
  /** Konsolen- und Seitenfehler, in der Reihenfolge des Auftretens */
  fehler: string[];
  /** Alle API-Aufrufe, in der Reihenfolge des Eintreffens */
  anfragen: Anfrage[];
}

/** Kalendertag im Browser-Format JJJJ-MM-TT, `offsetTage` Tage von heute */
export function lokalerTag(offsetTage: number): string {
  const tag = new Date();
  tag.setDate(tag.getDate() + offsetTage);
  return `${tag.getFullYear()}-${String(tag.getMonth() + 1).padStart(2, '0')}-${String(tag.getDate()).padStart(2, '0')}`;
}

export async function seiteVorbereiten(page: Page, modus: Farbmodus, varianten: Antworten = {}): Promise<Sitzung> {
  await page.addInitScript(
    ({ user, mode }) => {
      localStorage.setItem('timestamps_access_token', 'visual-proof-token');
      localStorage.setItem(
        'auth-storage',
        JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
      );
      localStorage.setItem('timestamps_color_mode', mode);
    },
    { user: ADMIN_USER, mode: modus }
  );
  const fehler: string[] = [];
  page.on('pageerror', (fehlerIm) => fehler.push(`pageerror :: ${fehlerIm.message}`));
  page.on('console', (nachricht) => {
    if (nachricht.type() === 'error') {
      fehler.push(`${nachricht.location().url} :: ${nachricht.text()}`);
    }
  });
  const anfragen = await api(page, varianten);
  return { fehler, anfragen };
}

/** Wie pruefeModus in scripts/visual-proof-bmf.mjs: data-theme muss stimmen. */
export async function modusPruefen(page: Page, erwartet: Farbmodus): Promise<void> {
  const ist = await page.evaluate(() => document.documentElement.getAttribute('data-theme'));
  if (ist !== erwartet) {
    throw new Error(`Color mode not applied: data-theme="${ist}" statt "${erwartet}"`);
  }
}

export async function aufnehmen(page: Page, datei: string, mobil: boolean): Promise<void> {
  // mobil-Projekt laeuft mit Pixel 7 (deviceScaleFactor 2.625): scale 'css'
  // haelt die PNG bei echten 390 px Breite statt Geraetepixeln.
  await page.screenshot({
    path: path.join(AUSGABE, datei),
    fullPage: true,
    ...(mobil ? { scale: 'css' as const } : {}),
  });
}

export const ereignisKarten = (page: Page) =>
  page.getByTestId('forensik-timeline').locator('[data-testid^="forensik-ereignis-"]');

/** Oeffnet /audit und prueft die gerenderte Zeitachse, bis nur das Bild fehlt. */
export async function forensikSeite(page: Page): Promise<void> {
  await page.goto('/audit');
  const zeitachse = page.getByTestId('forensik-timeline');
  await expect(zeitachse).toBeVisible();
  await expect(zeitachse.getByText(`Diese Liste enthält ${FORENSIK.gesamt} Ereignisse`)).toBeVisible();

  const karten = ereignisKarten(page);
  await expect(karten).toHaveCount(FORENSIK.gesamt);
  await expect(zeitachse.locator('#forensik-mitarbeiter option')).toContainText(['Petra Baumann', 'Nora Blank']);

  // Jeder Marker traegt Form (Symbol), Text (Label) und Schweregrad - nie nur Farbe.
  for (const label of ANOMALIE_LABELS) {
    const marker = karten.locator('li').filter({ hasText: label }).first();
    await expect(marker).toBeVisible();
    await expect(marker.locator('svg')).toHaveCount(1);
    await expect(marker).toContainText('Schweregrad');
  }
  const formen = await karten.locator('li svg').evaluateAll((symbole) =>
    symbole.map(
      (symbol) => Array.from(symbol.classList).find((klasse) => klasse.startsWith('lucide-')) ?? ''
    )
  );
  const erwartet = FORENSIK.ereignisse.flatMap((ereignis) =>
    ereignis.anomalien.map((fund) => MARKER_FORM[fund.grad])
  );
  expect(formen.sort()).toEqual(erwartet.sort());

  // Die Liste liegt im Seitenfluss: nichts in der Karte scrollt innen.
  const scroller = await zeitachse.evaluate((karte) =>
    Array.from(karte.querySelectorAll<HTMLElement>('*'))
      .filter((teil) => /(auto|scroll)/.test(getComputedStyle(teil).overflowY) && teil.scrollHeight > teil.clientHeight + 1)
      .map((teil) => `${teil.tagName.toLowerCase()}.${teil.className}`)
  );
  expect(scroller).toEqual([]);

  // Erste Karte aufgeklappt, damit der Proof auch Kennung und Rohwerte zeigt
  await karten.first().locator('summary').click();
  await expect(karten.first().locator('details dd').first()).toHaveText(FORENSIK.ereignisse[0].id);
}

export const wunschberichtKarte = (page: Page) => page.getByTestId('wunschbericht-builder');

/** Oeffnet /auswertung und wartet den Spaltenkatalog ab; liefert die Builder-Karte. */
export async function wunschberichtVorbereiten(page: Page): Promise<ReturnType<typeof wunschberichtKarte>> {
  await page.goto('/auswertung');
  await page.getByTestId('analytics-tab-wunschbericht').click();
  const karte = wunschberichtKarte(page);
  await expect(karte.getByRole('group', { name: 'Spalten (5/27)' })).toBeVisible();
  return karte;
}

/** Gruppiert nach Mitarbeiter mit zwei Zusammenfassungen und einem Kundenfilter. */
export async function wunschberichtRechnen(page: Page): Promise<void> {
  const karte = wunschberichtKarte(page);
  const spalten = karte.getByRole('group', { name: /^Spalten \(\d+\/\d+\)$/ });
  const gruppen = karte.getByRole('group', { name: 'Gruppieren nach' });

  await gruppen.getByRole('button', { name: 'Mitarbeiter', exact: true }).click();
  await expect(spalten.getByRole('button', { name: 'Kunde', exact: true })).toBeDisabled();
  await spalten.getByRole('button', { name: 'Anzahl', exact: true }).click();
  await spalten.getByRole('button', { name: 'Summe Stunden', exact: true }).click();

  await karte.getByRole('button', { name: 'Filter hinzufügen' }).click();
  await karte.getByLabel('Filter 1: Spalte').selectOption({ label: 'Kunde' });
  await karte.getByLabel('Filter 1: Operator').selectOption({ label: 'enthält' });
  await karte.getByPlaceholder('Wert', { exact: true }).fill('Bau');

  await karte.getByRole('button', { name: 'Berechnen' }).click();
  await expect(karte.getByRole('heading', { name: /Ergebnis: 4 Zeilen/ })).toBeVisible();
  for (const [name, stunden] of [
    ['Petra Baumann', '23,50'],
    ['Ivo Kessler', '13,50'],
    ['Tomas Demmwald', '23,25'],
    ['Marta Roth', '8,00'],
  ]) {
    await expect(karte.getByRole('row', { name: new RegExp(name) })).toContainText(stunden);
  }
}
