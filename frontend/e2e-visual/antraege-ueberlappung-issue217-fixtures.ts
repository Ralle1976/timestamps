/**
 * Mock-API für antraege-ueberlappung-issue217.spec.ts (GitHub Issue #217).
 *
 * Bildet die Regeln aus backend/app/services/antrag_ueberlappung.py nach: ein
 * offener Antrag auf bereits genehmigt eigene Tage (Altdaten) wird im Prüf-Kontext
 * als gesperrt gemeldet, eine Anlage auf diese Tage mit 409 abgelehnt - daneben
 * ein unkritischer Antrag. `halteKontext` hält die erste Kontext-Antwort zurück,
 * um das Lade-Fenster des Panels zu prüfen.
 */
import { type Page } from '@playwright/test';

const TENANT = '11111111-1111-1111-1111-111111111111';
const ADMIN_ID = '12345678-1234-1234-1234-123456789013';
const MA_DOPPEL_ID = '22345678-1234-1234-1234-123456789014';
export const ANTRAG_DOPPEL_ID = 'aaaa1111-1111-1111-1111-111111111111';
export const ANTRAG_FREI_ID = 'bbbb2222-2222-2222-2222-222222222222';
export const ANTRAG_NEU_ID = 'dddd4444-4444-4444-4444-444444444444';

const GEBUCHTE_WOCHE = { von: '2026-07-06', bis: '2026-07-10' };
const NENNUNG = 'bereits genehmigter Abwesenheit: Urlaub, 06.07.2026 – 10.07.2026';
export const ANLAGE_409 = `Zeitraum überschneidet sich mit ${NENNUNG}. Ein Tag kann nicht doppelt abwesend sein, anderen Zeitraum wählen.`;
const GENEHMIGUNG_409 = `Antrag überschneidet sich mit ${NENNUNG}. Eine Genehmigung ist nicht möglich.`;

const ADMIN_USER = {
  id: ADMIN_ID,
  email: 'admin@demo.local',
  vorname: 'Rita',
  nachname: 'Sachbearbeitung',
  rolle: 'admin',
  tenant_id: TENANT,
  erfasst_eigene_zeit: false,
};

export async function setupAntraegeMocks(page: Page) {
  let antraegeState = [
    {
      id: ANTRAG_DOPPEL_ID,
      user_id: MA_DOPPEL_ID,
      mitarbeiter_name: 'Nina Doppel',
      mitarbeiter_aktiv: true,
      mitarbeiter_austrittsdatum: null,
      typ: 'urlaub',
      von_datum: GEBUCHTE_WOCHE.von,
      bis_datum: GEBUCHTE_WOCHE.bis,
      dauer_stunden: 40,
      grund: 'Noch einmal dieselbe Woche',
      status: 'offen',
      genehmigt_von: null,
      genehmigt_am: null,
      ablehnungsgrund: null,
      created_at: '2026-07-01T09:00:00Z',
    },
    {
      id: ANTRAG_FREI_ID,
      user_id: '32345678-1234-1234-1234-123456789015',
      mitarbeiter_name: 'Lukas Aktiv',
      mitarbeiter_aktiv: true,
      mitarbeiter_austrittsdatum: null,
      typ: 'urlaub',
      von_datum: '2026-08-03',
      bis_datum: '2026-08-05',
      dauer_stunden: 24,
      grund: 'Kurzurlaub August',
      status: 'offen',
      genehmigt_von: null,
      genehmigt_am: null,
      ablehnungsgrund: null,
      created_at: '2026-07-02T10:00:00Z',
    },
  ];

  const approveCalls: Array<{ id: string; status: string; refused?: boolean }> = [];
  const createCalls: Array<{ von_datum: string; bis_datum: string; status: number }> = [];

  // Auf Wunsch wird die erste Kontext-Antwort zurückgehalten; `gehalten` meldet, sobald
  // sie feststeht, `gibKontextFrei` lässt sie durch.
  let kontextHaelt = false;
  let aufheben: (() => void) | null = null;
  let melden: (() => void) | null = null;
  const gehalten = new Promise<void>((aufloesen) => {
    melden = aufloesen;
  });

  await page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }),
    );
    localStorage.setItem('timestamps_color_mode', 'light');
  }, ADMIN_USER);

  await page.route('**/api/v1/**', async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const pfad = url.pathname.replace('/api/v1', '');
    const json = (data: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(data) });

    if (pfad === '/auth/demo-status') {
      return json({ demo_mode: false, sandbox_active: false });
    }
    if (pfad === '/auth/me') return json(ADMIN_USER);
    if (pfad === '/branding') {
      return json({ theme_preset: 'buero_smaragd', ui_variant: 'werkbank_klar' });
    }
    if (pfad === '/branchen/einstellungen') {
      return json({
        preset: 'bau_handwerk',
        preset_name: 'Bau & Handwerk',
        flags: { kolonnen: true, stempeluhr: true, auftragsbuchung: true },
        ueberschrieben: {},
        auswahl_offen: false,
        preset_gewaehlt_am: '2026-12-01T09:00:00+01:00',
      });
    }
    if (pfad === '/hinweise/zaehler') return json({ warnung: 0, kritisch: 0 });
    if (pfad === '/hinweise') return json({ hinweise: [], zaehler: { warnung: 0, kritisch: 0 } });
    if (pfad === '/korrekturen/inbox/zaehler') return json({ offen: 0, kritisch: 0, count: 0 });
    if (pfad === '/notifications/live-alerts') return json({ worked_today_min: 0, alerts: [] });
    if (pfad === '/audit-history') return json({ total: 0, items: [] });

    if (pfad === '/antraege' && req.method() === 'POST') {
      const body = (req.postDataJSON() ?? {}) as { von_datum?: string; bis_datum?: string };
      const trifftGebuchteWoche =
        Boolean(body.von_datum) &&
        body.von_datum! <= GEBUCHTE_WOCHE.bis &&
        body.bis_datum! >= GEBUCHTE_WOCHE.von;
      if (trifftGebuchteWoche) {
        createCalls.push({ von_datum: body.von_datum!, bis_datum: body.bis_datum!, status: 409 });
        return json({ detail: ANLAGE_409 }, 409);
      }
      createCalls.push({ von_datum: body.von_datum!, bis_datum: body.bis_datum!, status: 201 });
      const neu = {
        ...antraegeState[0],
        id: ANTRAG_NEU_ID,
        user_id: ADMIN_ID,
        mitarbeiter_name: 'Rita Sachbearbeitung',
        von_datum: body.von_datum!,
        bis_datum: body.bis_datum!,
        created_at: '2026-07-03T08:00:00Z',
      };
      antraegeState = [...antraegeState, neu];
      return json(neu, 201);
    }
    if (pfad === '/antraege') {
      const alle = url.searchParams.get('alle') === 'true';
      return json(alle ? antraegeState.filter((a) => a.status === 'offen') : antraegeState);
    }
    if (pfad === '/antraege/vorschau-tage') {
      const von = url.searchParams.get('von_datum') ?? '';
      const bis = url.searchParams.get('bis_datum') ?? '';
      const tage: string[] = [];
      for (let tag = new Date(`${von}T00:00:00Z`); tag <= new Date(`${bis}T00:00:00Z`); tag.setUTCDate(tag.getUTCDate() + 1)) {
        tage.push(tag.toISOString().slice(0, 10));
      }
      const wochenenden = tage.filter(
        (t) => new Date(`${t}T00:00:00Z`).getUTCDay() % 6 === 0,
      ).length;
      const arbeitstage = tage.length - wochenenden;
      return json({
        von_datum: von,
        bis_datum: bis,
        arbeitstage,
        arbeitstage_netto: arbeitstage,
        kalendertage: tage.length,
        feiertage_anzahl: 0,
        feiertage_im_zeitraum: [],
        abzug_tage: arbeitstage,
        betriebsferien_tage: 0,
        geschaetzte_stunden: arbeitstage * 8,
        wochenenden_anzahl: wochenenden,
      });
    }
    if (pfad.endsWith('/kontext') && kontextHaelt) {
      kontextHaelt = false;
      await new Promise<void>((freigeben) => {
        aufheben = freigeben;
        melden?.();
      });
    }
    if (pfad === `/antraege/${ANTRAG_DOPPEL_ID}/kontext`) {
      return json({
        antrag_id: ANTRAG_DOPPEL_ID,
        mitarbeiter_id: MA_DOPPEL_ID,
        mitarbeiter_name: 'Nina Doppel',
        mitarbeiter_aktiv: true,
        eintrittsdatum: '2024-04-01',
        austrittsdatum: null,
        ausgeschieden: false,
        beschaeftigungsstatus: 'aktiv',
        antrag_nach_austritt: false,
        urlaubskonto_vorhanden: true,
        jahr: 2026,
        jahresanspruch_tage: 30.0,
        verbraucht_tage: 5.0,
        resturlaub_tage: 25.0,
        beantragte_arbeitstage: 5.0,
        geschaetzte_stunden: 40.0,
        resturlaub_nach_genehmigung: 20.0,
        resturlaub_ueberschritten: false,
        genehmigung_geblockt: true,
        kollisionen: [],
        warnungen: [GENEHMIGUNG_409],
      });
    }
    if (pfad === `/antraege/${ANTRAG_FREI_ID}/kontext`) {
      return json({
        antrag_id: ANTRAG_FREI_ID,
        mitarbeiter_id: '32345678-1234-1234-1234-123456789015',
        mitarbeiter_name: 'Lukas Aktiv',
        mitarbeiter_aktiv: true,
        eintrittsdatum: '2021-01-01',
        austrittsdatum: null,
        ausgeschieden: false,
        beschaeftigungsstatus: 'aktiv',
        antrag_nach_austritt: false,
        urlaubskonto_vorhanden: true,
        jahr: 2026,
        jahresanspruch_tage: 30.0,
        verbraucht_tage: 10.0,
        resturlaub_tage: 20.0,
        beantragte_arbeitstage: 3.0,
        geschaetzte_stunden: 24.0,
        resturlaub_nach_genehmigung: 17.0,
        resturlaub_ueberschritten: false,
        genehmigung_geblockt: false,
        kollisionen: [],
        warnungen: [],
      });
    }
    if (pfad.endsWith('/approve') && req.method() === 'PATCH') {
      const id = pfad.split('/').slice(-2, -1)[0];
      const { status } = req.postDataJSON() as { status: string };
      if (id === ANTRAG_DOPPEL_ID && status === 'genehmigt') {
        approveCalls.push({ id, status, refused: true });
        return json({ detail: GENEHMIGUNG_409 }, 409);
      }
      approveCalls.push({ id, status });
      antraegeState = antraegeState.map((a) => (a.id === id ? { ...a, status } : a));
      return json(antraegeState.find((a) => a.id === id));
    }
    return json([]);
  });

  return {
    approveCalls,
    createCalls,
    gehalten,
    halteKontext: () => {
      kontextHaelt = true;
    },
    gibKontextFrei: () => {
      kontextHaelt = false;
      aufheben?.();
    },
  };
}
