/**
 * #92 – Stempelkarte bietet nur "Arbeit starten", das Stempelfolge-Gate lehnt ab.
 *
 * Ursache: Gate und Karte hatten verschiedenen Blick. Das Gate las den letzten
 * Stempel überhaupt, die Karte leitete ihren Status aus dem Statistikfenster ab.
 * Lag der offene Stempel davor, zeigte die Karte "Nicht eingestempelt" - der
 * einzige Knopf "Arbeit starten" war genau der, den das Gate ablehnte. Lag er
 * im Fenster, zeigte sie die alte Schicht als laufend - ohne Knopf, um heute zu
 * starten. Jetzt zählen Gate, Kolonnen-Stempeln und Status seit gestern 00:00
 * Ortszeit, die Karte zeigt den Status des Servers, und der Hinweis auf den
 * offenen Stempel bleibt bis zum Abschluss der Schicht stehen.
 *
 * Die App läuft als Vite-Dev-Server mit fester Uhr; alle API-Antworten kommen aus
 * fix-92-stempelfolge-fenster-fixtures.ts (Gate und Status wie im Backend).
 */
import { test, expect } from '@playwright/test';
import {
  DISPONENT_USER,
  MA_USER,
  karte,
  markieren,
  ohneNeuladen,
  seiteOeffnen,
  stempeln,
  toast,
  type Typ,
} from './fix-92-stempelfolge-fenster-fixtures';
import { bericht, farbschema, foto, insBild, kartePruefen, toastWeg } from './fix-92-nachweis';

const LAEUFT = 'Eingestempelt — Arbeitszeit läuft';
const RUHT = 'Nicht eingestempelt';
const PAUSE = 'Aktuell in der Pause';

interface Fall {
  name: string;
  /** Feste Uhr der Seite. */
  jetzt: string;
  /** Stempel vor dem Öffnen der Seite: [Typ, Zeitstempel]. */
  anfang: [Typ, string][];
  badge: string;
  aktiv: string[];
  hinweis: string | null;
  /** Knopf der Header-Stempelleiste. */
  kopf: string;
  /** Hauptknopf des Cockpit-Panels. */
  panel: string;
}

/**
 * Vier Datenlagen, in denen Gate und Statistikfenster vorher auseinanderliefen
 * oder gerade nicht - jedes Mal mit einem Stempel, der nie geschlossen wurde.
 */
const FAELLE: Fall[] = [
  {
    name: 'Repro: offener Stempel vor 45 Tagen',
    jetzt: '2026-12-17T06:30:00+01:00',
    anfang: [['kommen', '2026-11-02T07:00:00+01:00']],
    badge: RUHT,
    aktiv: ['kommen'],
    hinweis: 'Offener Stempel vom 2.11.2026',
    kopf: 'Arbeit starten',
    panel: 'Einstempeln (Kommen)',
  },
  {
    // Montag: das Statistikfenster beginnt am 1.6., der Stempel liegt davor.
    name: 'offener Stempel vor dem Statistikfenster (Sonntag)',
    jetzt: '2026-06-01T06:30:00+02:00',
    anfang: [['kommen', '2026-05-31T12:00:00+02:00']],
    badge: LAEUFT,
    aktiv: ['pause-start', 'dienstgang', 'gehen'],
    hinweis: 'Offener Stempel vom 31.5.2026',
    kopf: 'Feierabend',
    panel: 'Ausstempeln (Gehen)',
  },
  {
    name: 'offener Stempel im Statistikfenster, vor dem Gate-Fenster',
    jetzt: '2026-06-17T06:30:00+02:00',
    anfang: [['kommen', '2026-06-15T07:00:00+02:00']],
    badge: RUHT,
    aktiv: ['kommen'],
    hinweis: 'Offener Stempel vom 15.6.2026',
    kopf: 'Arbeit starten',
    panel: 'Einstempeln (Kommen)',
  },
  {
    // Die Schicht von gestern Abend läuft noch: der Hinweis "Offener Stempel vom
    // 17.12." steht hier trotz laufender Nachtschicht - sein Wortlaut nennt beide
    // Wege (Feierabend stempeln oder korrigieren).
    name: 'Nachtschicht über Mitternacht bleibt geschützt',
    jetzt: '2026-12-18T02:00:00+01:00',
    anfang: [
      ['kommen', '2026-12-17T23:50:00+01:00'],
      ['pause_start', '2026-12-17T23:55:00+01:00'],
    ],
    badge: PAUSE,
    aktiv: ['pause-ende', 'gehen'],
    hinweis: 'Offener Stempel vom 17.12.2026',
    kopf: 'Pause beenden',
    panel: 'Pause beenden',
  },
];

const clockinStatus = (protokoll: { pfad: string; status: number }[]): number[] =>
  protokoll.filter((z) => z.pfad === '/zeiterfassung/clockin').map((z) => z.status);

test.describe('#92 Stempelfolge-Fenster', () => {
  test.use({ timezoneId: 'Europe/Berlin' });

  test('Dashboard: Repro - Arbeit starten wird angenommen, der Stempelweg geht weiter', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    const fall = FAELLE[0];
    await farbschema(page, projekt);
    const { server, protokoll } = await seiteOeffnen(page, MA_USER, fall.anfang, '/dashboard', fall.jetzt);
    await markieren(page);

    // Vorher: gleicher Anblick wie im Ticket - nur "Arbeit starten", der alte
    // Stempel bleibt als Hinweis sichtbar, bis er korrigiert ist.
    await expect(page.getByTestId('stamp-status-badge')).toHaveText(fall.badge);
    expect(await karte(page)).toEqual({ badge: fall.badge, aktiv: fall.aktiv });
    await expect(page.getByTestId('offener-vortag-warning')).toContainText(fall.hinweis ?? '');
    await expect(page.getByTestId('offener-vortag-fix-link')).toHaveAttribute('href', '/antraege?tab=zeit');
    await kartePruefen(page, projekt, '1-karte-alter-stempel');

    // Der Unterschied: der Stempel wird angenommen (vorher 422 vom Gate).
    await page.getByTestId('stamp-btn-kommen').click();
    await toast(page, LAEUFT);
    await expect(page.getByTestId('stamp-status-badge')).toHaveText(LAEUFT);
    expect(await karte(page)).toEqual({ badge: LAEUFT, aktiv: ['pause-start', 'dienstgang', 'gehen'] });
    await expect(page.getByTestId('offener-vortag-warning')).toContainText(fall.hinweis ?? '');
    await expect(page.getByTestId('header-stamp-primary')).toContainText('Feierabend');
    await toastWeg(page);
    await kartePruefen(page, projekt, '2-arbeit-gestartet');

    await page.getByTestId('stamp-btn-pause-start').click();
    await toast(page, 'Pause gestartet');
    await expect(page.getByTestId('stamp-status-badge')).toHaveText(PAUSE);
    expect(await karte(page)).toEqual({ badge: PAUSE, aktiv: ['pause-ende', 'gehen'] });
    await toastWeg(page);
    await kartePruefen(page, projekt, '3-pause');

    await page.getByTestId('stamp-btn-pause-ende').click();
    await expect(page.getByTestId('stamp-status-badge')).toHaveText(LAEUFT);

    await page.getByTestId('stamp-btn-gehen').click();
    await toast(page, 'Ausgestempelt — Feierabend erfasst');
    await expect(page.getByTestId('stamp-status-badge')).toHaveText(RUHT);
    expect(await karte(page)).toEqual({ badge: RUHT, aktiv: ['kommen'] });
    await ohneNeuladen(page, 'nach Feierabend');
    await toastWeg(page);
    await kartePruefen(page, projekt, '4-feierabend');

    expect(server.eintraege.map((e) => e.typ)).toEqual([
      'gehen',
      'pause_ende',
      'pause_start',
      'kommen',
      'kommen',
    ]);
    const status = clockinStatus(protokoll);
    expect(status).toEqual([200, 200, 200, 200]);
    bericht(projekt, 'dashboard-stempelweg', { clockinStatus: status, eintraege: server.eintraege.length });
  });

  for (const [nr, fall] of FAELLE.entries()) {
    test(`Dashboard: ${fall.name}`, async ({ page }, testInfo) => {
      const projekt = testInfo.project.name;
      await farbschema(page, projekt);
      await seiteOeffnen(page, MA_USER, fall.anfang, '/dashboard', fall.jetzt);
      await markieren(page);

      // Karte und Header zeigen denselben Zustand, den das Gate ansieht.
      await expect(page.getByTestId('stamp-status-badge')).toHaveText(fall.badge);
      expect(await karte(page)).toEqual({ badge: fall.badge, aktiv: fall.aktiv });
      const hinweis = page.getByTestId('offener-vortag-warning');
      if (fall.hinweis) {
        await expect(hinweis).toContainText(fall.hinweis);
        await expect(page.getByTestId('offener-vortag-fix-link')).toHaveAttribute('href', '/antraege?tab=zeit');
      } else {
        await expect(hinweis).toHaveCount(0);
      }
      await expect(page.getByTestId('header-stamp-primary')).toContainText(fall.kopf);
      await ohneNeuladen(page, fall.name);
      await kartePruefen(page, projekt, `fall-${nr + 1}-dashboard`);
      bericht(projekt, `fall-${nr + 1}-dashboard`, {
        badge: fall.badge,
        aktiv: fall.aktiv,
        hinweis: fall.hinweis,
        kopf: fall.kopf,
      });
    });

    test(`Cockpit: ${fall.name}`, async ({ page }, testInfo) => {
      const projekt = testInfo.project.name;
      await farbschema(page, projekt);
      await seiteOeffnen(page, DISPONENT_USER, fall.anfang, '/cockpit', fall.jetzt);

      await expect(page.getByTestId('cockpit-stamp-primary')).toContainText(fall.panel);
      // "Pause starten" gibt es nur bei laufender Arbeitszeit.
      await expect(page.getByTestId('cockpit-stamp-pause')).toHaveCount(fall.aktiv.includes('pause-start') ? 1 : 0);
      await expect(page.getByTestId('header-stamp-primary')).toContainText(fall.kopf);
      await insBild(page, '[data-testid="cockpit-meine-zeit-panel"]');
      await foto(page, projekt, `fall-${nr + 1}-cockpit`);
      bericht(projekt, `fall-${nr + 1}-cockpit`, { panel: fall.panel, kopf: fall.kopf });
    });
  }

  test('Dashboard: Sonntag-Stempel - nach der Zeitkorrektur ist der Weg frei', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    const fall = FAELLE[1];
    await farbschema(page, projekt);
    const { server, protokoll } = await seiteOeffnen(page, MA_USER, fall.anfang, '/dashboard', fall.jetzt);
    await expect(page.getByTestId('stamp-status-badge')).toHaveText(LAEUFT);
    // Vorher stand hier "Arbeit starten" - und das Gate lehnte den Klick ab.
    await expect(page.getByTestId('stamp-btn-kommen')).toHaveCount(0);

    // Zeitkorrektur: der Feierabend vom Sonntag wird nachgetragen.
    stempeln(server, 'gehen', '2026-05-31T16:00:00+02:00');
    await page.reload();

    await expect(page.getByTestId('stamp-status-badge')).toHaveText(RUHT);
    await expect(page.getByTestId('offener-vortag-warning')).toHaveCount(0);
    await page.getByTestId('stamp-btn-kommen').click();
    await toast(page, LAEUFT);
    await expect(page.getByTestId('stamp-status-badge')).toHaveText(LAEUFT);
    expect(clockinStatus(protokoll)).toEqual([200]);
    bericht(projekt, 'sonntag-nach-korrektur', { clockinStatus: clockinStatus(protokoll) });
  });

  test('Dashboard: Stempel im Statistikfenster - Arbeit starten wird angenommen', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    const fall = FAELLE[2];
    await farbschema(page, projekt);
    const { protokoll } = await seiteOeffnen(page, MA_USER, fall.anfang, '/dashboard', fall.jetzt);
    // Vorher zeigte die Karte die zwei Tage alte Schicht als laufend - ohne
    // Knopf, um heute zu starten.
    await expect(page.getByTestId('stamp-btn-kommen')).toBeEnabled();

    await page.getByTestId('stamp-btn-kommen').click();
    await toast(page, LAEUFT);
    await expect(page.getByTestId('stamp-status-badge')).toHaveText(LAEUFT);
    await expect(page.getByTestId('offener-vortag-warning')).toContainText(fall.hinweis ?? '');
    expect(clockinStatus(protokoll)).toEqual([200]);
    bericht(projekt, 'statistikfenster-start', { clockinStatus: clockinStatus(protokoll) });
  });

  test('Dashboard: Nachtschicht - Pause beenden geht, Arbeit starten gibt es nicht', async ({ page }, testInfo) => {
    const projekt = testInfo.project.name;
    const fall = FAELLE[3];
    await farbschema(page, projekt);
    const { protokoll } = await seiteOeffnen(page, MA_USER, fall.anfang, '/dashboard', fall.jetzt);
    await expect(page.getByTestId('stamp-btn-kommen')).toHaveCount(0);

    await page.getByTestId('stamp-btn-pause-ende').click();
    await toast(page, 'Pause beendet — Arbeitszeit läuft weiter');
    await expect(page.getByTestId('stamp-status-badge')).toHaveText(LAEUFT);
    await page.getByTestId('stamp-btn-gehen').click();
    await toast(page, 'Ausgestempelt — Feierabend erfasst');
    await expect(page.getByTestId('stamp-status-badge')).toHaveText(RUHT);
    await expect(page.getByTestId('stamp-btn-kommen')).toBeEnabled();
    expect(clockinStatus(protokoll)).toEqual([200, 200]);
    bericht(projekt, 'nachtschicht', { clockinStatus: clockinStatus(protokoll) });
  });
});
