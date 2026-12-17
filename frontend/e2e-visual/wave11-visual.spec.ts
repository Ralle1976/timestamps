/**
 * Visual-Proof Wave 11: Forensik-Zeitachse (/audit, alle 11 Ereignistypen
 * und 8 Anomalie-Marker) und Wunschbericht-Builder mit gerenderter
 * Ergebnistabelle (/auswertung, Gruppierung + Zusammenfassungen + Filter ueber
 * die echte Komponente). Light/Dark via timestamps_color_mode, Desktop
 * 1440x900 und Mobil 390x844. Jeder Lauf verlangt eine fehlerfreie Konsole.
 * Die Verhaltenstests stehen in wave11-verhalten.spec.ts.
 */
import { test, expect, type Page } from '@playwright/test';
import {
  aufnehmen,
  forensikSeite,
  modusPruefen,
  seiteVorbereiten,
  wunschberichtRechnen,
  wunschberichtVorbereiten,
  type Farbmodus,
} from './wave11-schritte';

async function beweis(
  page: Page,
  projekt: string,
  modus: Farbmodus,
  datei: string,
  seite: (page: Page) => Promise<void>
): Promise<void> {
  const mobil = projekt === 'mobil';
  if (mobil) await page.setViewportSize({ width: 390, height: 844 });
  const sitzung = await seiteVorbereiten(page, modus);
  await seite(page);
  await modusPruefen(page, modus);
  await aufnehmen(page, datei, mobil);
  expect(sitzung.fehler, 'Konsolen- und Seitenfehler').toEqual([]);
}

for (const [projekt, gerät] of [
  ['desktop', 'Desktop'],
  ['mobil', 'Mobil'],
] as const) {
  for (const [modus, deutsch] of [
    ['light', 'hell'],
    ['dark', 'dunkel'],
  ] as const) {
    const suffix = `${modus}-${projekt}`;

    test(`Forensik-Zeitachse ${deutsch} (${gerät})`, async ({ page }, testInfo) => {
      test.skip(testInfo.project.name !== projekt, `${gerät}-Ansicht`);
      await beweis(page, projekt, modus, `wave11-forensik-${suffix}.png`, forensikSeite);
    });

    test(`Wunschbericht-Tabelle ${deutsch} (${gerät})`, async ({ page }, testInfo) => {
      test.skip(testInfo.project.name !== projekt, `${gerät}-Ansicht`);
      await beweis(page, projekt, modus, `wave11-wunschbericht-${suffix}.png`, async (seite) => {
        await wunschberichtVorbereiten(seite);
        await wunschberichtRechnen(seite);
      });
    });
  }
}
