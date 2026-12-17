/**
 * Mock-API und Helfer für den Schnellwahl-Kreis (QuickStampDial, #94).
 * Bildet beide Server-Gates nach: Stempelfolge #90 (clockin_service.py,
 * _ERLAUBTE_FOLGETYPEN) und ArbZG-§5-Ruhezeit (arbzg_service.py). Alle Antworten
 * werden im Browser-Kontext beantwortet; kein Backend nötig.
 */
import { expect, type Page } from '@playwright/test';

/** Screenshot folder; QA94_SHOT_DIR writes the proof images straight into visual-proof/. */
export const SHOT_DIR = process.env.QA94_SHOT_DIR ?? 'test-results/visual';
export const DESKTOP = { width: 1440, height: 900 };
export const SMARTPHONE = { width: 393, height: 852 };
export const LANDSCAPE = { width: 852, height: 393 };

export const RUHT = 'Nicht eingestempelt';
export const LAEUFT = 'Eingestempelt — Arbeitszeit läuft';
export const PAUSE = 'Aktuell in der Pause';
export const RUHEZEIT = 'Gesetzliche Ruhezeit aktiv (ArbZG §5)';

type Typ = 'kommen' | 'gehen' | 'pause_start' | 'pause_ende' | 'dienstgang';
type Letzter = Typ | 'none';

interface Eintrag {
  id: string;
  typ: Typ;
  timestamp: string;
}

const STUNDE = 60 * 60 * 1000;
const MIN_RUHEZEIT_MS = 11 * STUNDE;

/** Mirror of _ERLAUBTE_FOLGETYPEN, keyed by the newest valid stamp. */
const FOLGE_ERLAUBT: Record<Letzter, readonly Typ[]> = {
  none: ['kommen', 'dienstgang'],
  gehen: ['kommen', 'dienstgang'],
  kommen: ['pause_start', 'dienstgang', 'gehen'],
  pause_ende: ['pause_start', 'dienstgang', 'gehen'],
  dienstgang: ['pause_start', 'dienstgang', 'gehen'],
  pause_start: ['pause_ende', 'gehen'],
};

/** Taking up work fails at the rest period; leaving never does. */
const ARBEITSAUFNAHME: readonly Typ[] = ['kommen', 'dienstgang', 'pause_ende'];

/** Mirror of SCHICHTGRENZEN_TYPEN (schichtpaarung.py): only these bound a shift. */
const SCHICHTGRENZEN: readonly Typ[] = ['gehen', 'kommen', 'dienstgang'];

function stempel(typ: Typ, vorMs: number, id: string): Eintrag {
  return { id, typ, timestamp: new Date(Date.now() - vorMs).toISOString() };
}

export function schnellwahlServer() {
  const server = { eintraege: [] as Eintrag[], gesendet: [] as Typ[], abgelehnt: [] as Typ[] };
  const letzter = (): Letzter => server.eintraege[0]?.typ ?? 'none';
  /** Like letztes_schichtende(): the newest boundary must be the 'gehen'. */
  const schichtende = (): Eintrag | undefined => {
    const [neueste, zweites] = server.eintraege.filter((e) => SCHICHTGRENZEN.includes(e.typ));
    if (neueste?.typ === 'gehen') return neueste;
    if (zweites?.typ === 'gehen' && neueste?.timestamp === zweites.timestamp) return zweites;
    return undefined;
  };
  const ruhezeitAktiv = (): boolean => {
    const ende = schichtende();
    return Boolean(ende && Date.now() - Date.parse(ende.timestamp) < MIN_RUHEZEIT_MS);
  };
  const ruhezeitFreiAb = (): string | null => {
    const ende = schichtende();
    return ende && ruhezeitAktiv() ? new Date(Date.parse(ende.timestamp) + MIN_RUHEZEIT_MS).toISOString() : null;
  };
  return {
    server,
    stempel(typ: Typ, vorMs: number, id: string) {
      server.eintraege = [stempel(typ, vorMs, id), ...server.eintraege];
    },
    schichtendeMitPause() {
      server.eintraege = [stempel('pause_start', STUNDE, 'p1'), stempel('gehen', 2 * STUNDE, 'g1')];
    },
    letzter,
    ruhezeitAktiv,
    ruhezeitFreiAb,
  };
}

export async function setupQuickStampDialApi(page: Page) {
  const api = schnellwahlServer();
  const { server } = api;
  const user = {
    id: 'ma-1',
    email: 'ma@example.com',
    vorname: 'Lukas',
    nachname: 'Becker',
    rolle: 'mitarbeiter',
    tenant_id: 't1',
    erfasst_eigene_zeit: true,
    erfassungsmodus: 'kommen_gehen',
  };
  const json = (body: unknown) => ({ status: 200, contentType: 'application/json', body: JSON.stringify(body) });

  await page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem('timestamps.planer.mobil_hinweis_aus', '1');
    localStorage.setItem('timestamps_color_mode', 'light');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }),
    );
  }, user);

  await page.route('**/api/v1/**', (route) => route.fulfill(json([])));
  await page.route('**/api/v1/auth/me', (route) => route.fulfill(json(user)));
  await page.route('**/api/v1/auth/demo-status', (route) => route.fulfill(json({ demo_mode: false })));
  await page.route(
    '**/api/v1/branding*',
    (route) => route.fulfill(json({ theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' })),
  );
  await page.route(
    '**/api/v1/branchen/einstellungen',
    (route) =>
      route.fulfill(
        json({
          preset: 'bau_handwerk',
          flags: { stempeluhr: true },
          ueberschrieben: {},
          auswahl_offen: false,
        }),
      ),
  );
  await page.route('**/api/v1/hinweise/zaehler*', (route) => route.fulfill(json({ ungelesen: 0 })));
  await page.route(
    '**/api/v1/zeiterfassung/server-zeit',
    (route) =>
      route.fulfill(
        json({
          server_utc: new Date().toISOString(),
          zeitzone: 'Europe/Berlin',
          zeitquelle_modus: 'system_ntp',
          abgleich_ok: true,
        }),
      ),
  );
  await page.route('**/api/v1/gps/policy*', (route) => route.fulfill(json({ gps_modus: 'aus' })));
  await page.route('**/api/v1/zeiterfassung/history*', (route) =>
    route.fulfill(json(server.eintraege)),
  );
  await page.route('**/api/v1/zeiterfassung/meine/status', (route) =>
    route.fulfill(
      json({
        erfasst_eigene_zeit: true,
        darf_stempeln: true,
        ist_readonly: false,
        status: 'ruht',
        letzter_eintrag_typ: api.letzter() === 'none' ? null : api.letzter(),
        letzter_eintrag_am: server.eintraege[0]?.timestamp ?? null,
        heute_eintraege: server.eintraege.length,
        ruhezeit_aktiv: api.ruhezeitAktiv(),
        ruhezeit_frei_ab: api.ruhezeitFreiAb(),
        arbzg_zeitzone: 'Europe/Berlin',
      }),
    ),
  );
  await page.route('**/api/v1/zeiterfassung/clockin', async (route) => {
    const { typ } = (await route.request().postDataJSON()) as { typ: Typ };
    const folgeOk = FOLGE_ERLAUBT[api.letzter()].includes(typ);
    const ruhezeitOk = !(ARBEITSAUFNAHME.includes(typ) && api.ruhezeitAktiv());
    if (!folgeOk || !ruhezeitOk) {
      server.abgelehnt.push(typ);
      await route.fulfill({
        ...json({
          detail: {
            message: folgeOk ? 'ArbZG §5: 11-Stunden-Ruhezeit nicht eingehalten.' : 'Ungültiger Stempelübergang.',
            regel: folgeOk ? 'ArbZG_5_Ruhezeit' : 'Stempelfolge_Ungueltig',
          },
        }),
        status: 422,
      });
      return;
    }
    const eintrag = stempel(typ, 0, `e${server.gesendet.length + 1}`);
    server.gesendet.push(typ);
    server.eintraege.unshift(eintrag);
    await route.fulfill(json(eintrag));
  });

  return api;
}

/** IDs der angebotenen Kreis-Aktionen in Reihenfolge des Kreises. */
export const kreisAktionen = (page: Page): Promise<string[]> =>
  page
    .locator('[data-testid="quick-stamp-dial"] [data-testid^="dial-action-"]')
    .evaluateAll((els) =>
      els.map((el) => (el.getAttribute('data-testid') ?? '').replace('dial-action-', '')),
    );

export async function oeffneKreis(page: Page): Promise<void> {
  // Idempotent: nach einem Beweisbild ist der Kreis noch offen, ein Klick wuerde ihn schliessen.
  const trigger = page.getByTestId('quick-stamp-dial-trigger');
  if ((await trigger.getAttribute('aria-expanded')) !== 'true') await trigger.click();
  // The radial menu container is a zero-size box; its buttons are what shows.
  await expect
    .poll(async () => (await kreisAktionen(page)).length)
    .toBeGreaterThan(0);
}

export async function expectKreis(page: Page, erwartet: string[]): Promise<void> {
  // Poll: the rest period arrives with /meine/status, a moment after the status itself.
  await expect.poll(() => kreisAktionen(page)).toEqual(erwartet);
}

export async function stempelPerKreis(page: Page, aktion: string, badge: string): Promise<void> {
  await oeffneKreis(page);
  await page.getByTestId(`dial-action-${aktion}`).click();
  // Success closes the menu; a 422 leaves it open with an error toast.
  await expect(page.getByTestId('quick-stamp-dial-trigger')).toHaveAttribute('aria-expanded', 'false');
  await expect(page.getByTestId('stamp-status-badge')).toHaveText(badge);
}
