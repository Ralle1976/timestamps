/**
 * Mock-API für antraege-approval-issue127.spec.ts (GitHub Issue #127).
 *
 * Bildet den Prüf-Kontext aus backend/app/services/antrag_kontext_service.py nach:
 * ein ausgeschiedener Mitarbeiter mit Antrag nach Austritt, überschrittenem
 * Resturlaub und abwesendem Vertreter - daneben ein unkritischer Antrag.
 */
import { type Page } from '@playwright/test';

const TENANT = '11111111-1111-1111-1111-111111111111';
const ADMIN_ID = '12345678-1234-1234-1234-123456789013';
const MA_EXITED_ID = '22345678-1234-1234-1234-123456789014';
export const ANTRAG_EXITED_ID = 'aaaa1111-1111-1111-1111-111111111111';
const ANTRAG_ACTIVE_ID = 'bbbb2222-2222-2222-2222-222222222222';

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
      id: ANTRAG_EXITED_ID,
      user_id: MA_EXITED_ID,
      mitarbeiter_name: 'Max Ausgeschieden',
      mitarbeiter_aktiv: false,
      mitarbeiter_austrittsdatum: '2026-06-30',
      typ: 'urlaub',
      von_datum: '2026-07-06',
      bis_datum: '2026-07-10',
      dauer_stunden: 40,
      grund: 'Sommerurlaub nach Austritt',
      status: 'offen',
      genehmigt_von: null,
      genehmigt_am: null,
      ablehnungsgrund: null,
      created_at: '2026-06-15T09:00:00Z',
    },
    {
      id: ANTRAG_ACTIVE_ID,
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
      created_at: '2026-06-16T10:00:00Z',
    },
  ];

  const approveCalls: string[] = [];

  await page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }),
    );
    localStorage.setItem('timestamps_color_mode', 'light');
  }, ADMIN_USER);

  await page.route('**/api/v1/**', (route) => {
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

    if (pfad === '/antraege') {
      const alle = url.searchParams.get('alle') === 'true';
      if (alle) {
        return json(antraegeState.filter((a) => a.status === 'offen'));
      }
      return json([]);
    }
    if (pfad === `/antraege/${ANTRAG_EXITED_ID}/kontext`) {
      return json({
        antrag_id: ANTRAG_EXITED_ID,
        mitarbeiter_id: MA_EXITED_ID,
        mitarbeiter_name: 'Max Ausgeschieden',
        mitarbeiter_aktiv: false,
        eintrittsdatum: '2022-03-01',
        austrittsdatum: '2026-06-30',
        ausgeschieden: true,
        beschaeftigungsstatus: 'ausgeschieden',
        antrag_nach_austritt: true,
        urlaubskonto_vorhanden: true,
        jahr: 2026,
        jahresanspruch_tage: 15.0,
        verbraucht_tage: 12.0,
        resturlaub_tage: 3.0,
        beantragte_arbeitstage: 5.0,
        geschaetzte_stunden: 40.0,
        resturlaub_nach_genehmigung: -2.0,
        resturlaub_ueberschritten: true,
        kollisionen: [
          {
            user_id: '42345678-1234-1234-1234-123456789016',
            name: 'Erika Vertretung',
            typ: 'urlaub',
            von_datum: '2026-07-08',
            bis_datum: '2026-07-12',
            ist_vertreter: true,
          },
        ],
        warnungen: [
          'Mitarbeiter zum 30.06.2026 ausgeschieden.',
          'Antragszeitraum (06.07.2026 – 10.07.2026) reicht über das Austrittsdatum (30.06.2026) hinaus.',
          'Resturlaub überschritten (3,0 Tage verfügbar, 5,0 Tage beantragt).',
          'Eingetragener Vertreter ist im Zeitraum bereits abwesend.',
        ],
      });
    }
    if (pfad === `/antraege/${ANTRAG_ACTIVE_ID}/kontext`) {
      return json({
        antrag_id: ANTRAG_ACTIVE_ID,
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
        kollisionen: [],
        warnungen: [],
      });
    }
    if (pfad.endsWith('/approve') && req.method() === 'PATCH') {
      const id = pfad.split('/').slice(-2, -1)[0];
      approveCalls.push(id);
      antraegeState = antraegeState.map((a) =>
        a.id === id ? { ...a, status: 'genehmigt', genehmigt_am: '2026-06-17T12:00:00Z' } : a,
      );
      const updated = antraegeState.find((a) => a.id === id);
      return json(updated);
    }
    return json([]);
  });

  return { approveCalls };
}
