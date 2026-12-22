/**
 * Mock API for urlaubskonto-kollision-issue214.spec.ts (#214).
 *
 * The scenario of the spec as the backend answers it: one Kolonne of the
 * own tenant with, besides the applicant and a colleague, a member whose
 * employee master belongs to another tenant. Both are on approved leave in
 * the period. The colleague is listed by name; the other entry names the
 * reason her name is withheld.
 *
 * ISSUE214_ALT=1 answers like the backend before the fix (the id in place
 * of the name), which shows that the spec fails there.
 *
 * Live mode: with TIMESTAMPS_E2E_TOKEN the requests pass through to the real
 * backend (VITE_API_URL of the dev server); the answers of the two routes
 * of the workflow end up in `antworten` for the report.
 */
import { type Locator, type Page } from '@playwright/test';

export const KOLLEGE_NAME = 'Kim Kollegin';
export const NAME_OHNE_STAMMSATZ = 'Person nicht im Mandant';
/** Known to the other tenant only; it must not reach this tenant's answers. */
export const FREMDNAME = 'Freddie Fremd';
export const ANTRAG_NINA_ID = 'dddddddd-0000-4000-8000-000000000001';

const TENANT = '87654321-4321-4321-4321-210987654321';
const ADMIN_ID = '12345678-1234-1234-1234-123456789013';
const NINA_ID = '12345678-1234-1234-1234-123456789012';
const KOLLEGE_ID = 'cccccccc-0000-4000-8000-000000000002';
const FREMDER_ID = 'cccccccc-0000-4000-8000-000000000003';

const ADMIN = {
  id: ADMIN_ID,
  email: 'alex.admin@demo.local',
  vorname: 'Alex',
  nachname: 'Admin',
  rolle: 'admin',
  tenant_id: TENANT,
  erfasst_eigene_zeit: false,
};

const KONTO = {
  id: 'e1',
  tenant_id: TENANT,
  user_id: ADMIN_ID,
  mitarbeiter_name: 'Alex Admin',
  personalnummer: '100',
  vertreter_id: null,
  jahr: 2026,
  jahresanspruch_tage: 30,
  uebertrag_tage: 0,
  eintrittsdatum: null,
  austrittsdatum: null,
  verfallen_am: '2027-03-31',
  verreichte_tage_snapshot: null,
  notiz: null,
};

const STAND = {
  jahr: 2026,
  jahresanspruch_tage: 30,
  anspruch_anteilig_tage: 30,
  bewegungen_tage: 0,
  uebertrag_tage: 0,
  uebertrag_verfallen: false,
  verfallen_am: '2027-03-31',
  verbraucht_tage: 12,
  verbleibend_tage: 18,
  gesamtkontingent_tage: 30,
};

const KONTEXT_WARNUNG = '2 Team-Kollision(en) in der Kolonne im beantragten Zeitraum.';

export interface Server {
  live: boolean;
  /** Live mode: answer per method and path, of the routes of the workflow. */
  antworten: Record<string, unknown>;
}

/** Opens a page as admin, light or dark, with the mock API (or live, see the header). */
export async function appOeffnen(
  page: Page,
  pfad: string,
  farbe: 'hell' | 'dunkel',
): Promise<Server> {
  const token = process.env.TIMESTAMPS_E2E_TOKEN;
  const alt = process.env.ISSUE214_ALT === '1';
  const server: Server = { live: Boolean(token), antworten: {} };

  const abwesenheiten = [
    {
      user_id: KOLLEGE_ID,
      name: KOLLEGE_NAME,
      typ: 'urlaub',
      von_datum: '2026-07-08',
      bis_datum: '2026-07-09',
      ist_vertreter: false,
    },
    {
      user_id: FREMDER_ID,
      name: alt ? FREMDER_ID : NAME_OHNE_STAMMSATZ,
      typ: 'urlaub',
      von_datum: '2026-07-08',
      bis_datum: '2026-07-10',
      ist_vertreter: false,
    },
  ];

  await page.addInitScript(
    ({ user, zugang, farbschema }) => {
      localStorage.setItem('timestamps_access_token', zugang);
      localStorage.setItem('timestamps_refresh_token', 'visual-proof-refresh');
      localStorage.setItem(
        'auth-storage',
        JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 }),
      );
      localStorage.setItem('timestamps_color_mode', farbschema);
    },
    {
      user: ADMIN,
      zugang: token ?? 'visual-proof-token',
      farbschema: farbe === 'dunkel' ? 'dark' : 'light',
    },
  );
  await page.emulateMedia({ colorScheme: farbe === 'dunkel' ? 'dark' : 'light' });

  await page.route('**/api/v1/**', async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const pfadApi = url.pathname.replace('/api/v1', '');
    const methode = req.method();

    if (server.live) {
      const antwort = await route.fetch();
      const schluessel = `${methode} ${pfadApi}`;
      if (
        antwort.ok() &&
        (pfadApi === '/urlaubskonten/kollisionen' || pfadApi.endsWith('/kontext')) &&
        (antwort.headers()['content-type'] ?? '').includes('json')
      ) {
        server.antworten[schluessel] = await antwort.json();
      }
      await route.fulfill({ response: antwort });
      return;
    }

    const json = (daten: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(daten) });

    if (pfadApi === '/auth/demo-status') return json({ demo_mode: false, sandbox_active: false });
    if (pfadApi === '/auth/me') return json(ADMIN);
    if (pfadApi === '/branding') return json({ theme_preset: 'buero_smaragd', ui_variant: 'werkbank_klar' });
    if (pfadApi === '/branchen/einstellungen') {
      return json({
        preset: 'bau_handwerk',
        preset_name: 'Bau & Handwerk',
        flags: { kolonnen: true, stempeluhr: true, auftragsbuchung: true },
        ueberschrieben: {},
        auswahl_offen: false,
        preset_gewaehlt_am: '2026-12-01T09:00:00+01:00',
      });
    }
    if (pfadApi === '/hinweise/zaehler') return json({ warnung: 0, kritisch: 0 });
    if (pfadApi === '/hinweise') return json({ hinweise: [], zaehler: { warnung: 0, kritisch: 0 } });
    if (pfadApi === '/korrekturen/inbox/zaehler') return json({ offen: 0, kritisch: 0, count: 0 });
    if (pfadApi === '/notifications/live-alerts') return json({ worked_today_min: 0, alerts: [] });
    if (pfadApi === '/audit-history') return json({ total: 0, items: [] });

    if (pfadApi === '/urlaubskonten/me') return json({ konto: KONTO, stand: STAND });
    if (pfadApi === '/urlaubskonten/matrix') {
      return json({
        von: url.searchParams.get('von'),
        bis: url.searchParams.get('bis'),
        tage: [], kolonnen: [], betriebsferien: [], feiertage: [], kollisionen: [], zeilen: [],
      });
    }
    if (pfadApi === '/urlaubskonten/kollisionen') {
      const von = url.searchParams.get('von') ?? '';
      const bis = url.searchParams.get('bis') ?? '';
      return json(abwesenheiten.filter((a) => a.von_datum <= bis && a.bis_datum >= von));
    }
    if (pfadApi === '/antraege') {
      const alle = url.searchParams.get('alle') === 'true';
      return json(
        alle
          ? [
              {
                id: ANTRAG_NINA_ID,
                user_id: NINA_ID,
                mitarbeiter_name: 'Nina Neu',
                mitarbeiter_aktiv: true,
                mitarbeiter_austrittsdatum: null,
                typ: 'urlaub',
                von_datum: '2026-07-06',
                bis_datum: '2026-07-10',
                dauer_stunden: 40,
                grund: 'Sommerurlaub',
                status: 'offen',
                genehmigt_von: null,
                genehmigt_am: null,
                ablehnungsgrund: null,
                created_at: '2026-06-15T09:00:00Z',
              },
            ]
          : [],
      );
    }
    if (pfadApi === `/antraege/${ANTRAG_NINA_ID}/kontext`) {
      return json({
        antrag_id: ANTRAG_NINA_ID,
        mitarbeiter_id: NINA_ID,
        mitarbeiter_name: 'Nina Neu',
        mitarbeiter_aktiv: true,
        eintrittsdatum: '2026-01-02',
        austrittsdatum: null,
        ausgeschieden: false,
        beschaeftigungsstatus: 'aktiv',
        antrag_nach_austritt: false,
        urlaubskonto_vorhanden: true,
        jahr: 2026,
        jahresanspruch_tage: 30.0,
        verbraucht_tage: 10.0,
        resturlaub_tage: 20.0,
        beantragte_arbeitstage: 5.0,
        geschaetzte_stunden: 40.0,
        resturlaub_nach_genehmigung: 15.0,
        resturlaub_ueberschritten: false,
        kollisionen: abwesenheiten,
        warnungen: [KONTEXT_WARNUNG],
      });
    }
    return json([]);
  });

  await page.goto(pfad, { waitUntil: 'domcontentloaded' });
  return server;
}

/** The entries of a collision list end free of clipping: nothing cut off inside the row. */
export async function zellenMaengel(liste: Locator): Promise<string[]> {
  return liste.evaluate((ul) =>
    Array.from(ul.querySelectorAll('li'))
      .filter((li) => li.scrollWidth > li.clientWidth + 1)
      .map((li) => `Eintrag läuft seitlich über: ${li.textContent}`),
  );
}
