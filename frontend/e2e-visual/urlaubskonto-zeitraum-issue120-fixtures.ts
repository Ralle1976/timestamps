/**
 * Mock-API für urlaubskonto-zeitraum-issue120.spec.ts (GitHub Issue #120).
 *
 * Bildet die Zeitraum-Regel der Kollisionsprüfung aus
 * backend/app/services/urlaubskonto_service.py nach: bis vor von → 400 mit
 * {"detail": "bis liegt vor von"} (dieselbe Antwort wie /matrix). Ein gültiger
 * Zeitraum bekommt die Abwesenheiten, die ihn schneiden.
 */
import { type Page } from '@playwright/test';

const TENANT = '11111111-1111-1111-1111-111111111111';
const MA_ID = '22345678-1234-1234-1234-123456789014';

const MA_USER = {
  id: MA_ID,
  email: 'mitarbeiter@demo.local',
  vorname: 'Max',
  nachname: 'Mustermann',
  rolle: 'mitarbeiter',
  tenant_id: TENANT,
};

const KONTO = {
  id: 'k1',
  tenant_id: TENANT,
  user_id: MA_ID,
  mitarbeiter_name: 'Max Mustermann',
  personalnummer: '101',
  vertreter_id: '42345678-1234-1234-1234-123456789016',
  jahr: 2026,
  jahresanspruch_tage: 30,
  uebertrag_tage: 5,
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
  uebertrag_tage: 5,
  uebertrag_verfallen: false,
  verfallen_am: '2027-03-31',
  verbraucht_tage: 12,
  verbleibend_tage: 23,
  gesamtkontingent_tage: 35,
};

/** Die Vertreterin fehlt vom 16. bis 18.12., ein Kollege vom 15. bis 16.12. */
const ABWESENHEITEN = [
  {
    user_id: '42345678-1234-1234-1234-123456789016',
    name: 'Erika Beispiel',
    typ: 'urlaub',
    von_datum: '2026-12-16',
    bis_datum: '2026-12-18',
    ist_vertreter: true,
  },
  {
    user_id: '32345678-1234-1234-1234-123456789015',
    name: 'Lukas Kolonne',
    typ: 'krank',
    von_datum: '2026-12-15',
    bis_datum: '2026-12-16',
    ist_vertreter: false,
  },
];

export interface ServerAbweisung {
  status: number;
  detail: string;
}

export async function setupUrlaubskontoMocks(page: Page) {
  const kollisionCalls: Array<{ von: string; bis: string }> = [];
  // Einmalig wirksam: Abweisung (der Server lehnt einen gültigen Zeitraum ab) und Anhalten
  // (die Antwort wartet auf `freigeben`) – zusammen bilden sie eine überholte Antwort.
  const server = {
    abweisung: null as ServerAbweisung | null,
    halten: false,
    freigeben: () => {
      // solange keine Antwort angehalten ist, gibt es nichts freizugeben
    },
  };

  await page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }),
    );
    localStorage.setItem('timestamps_color_mode', 'light');
  }, MA_USER);

  await page.route('**/api/v1/**', async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const pfad = url.pathname.replace('/api/v1', '');
    const json = (data: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(data) });

    if (pfad === '/auth/demo-status') {
      return json({ demo_mode: false, sandbox_active: false });
    }
    if (pfad === '/auth/me') return json(MA_USER);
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

    if (pfad === '/urlaubskonten/me') return json({ konto: KONTO, stand: STAND });
    if (pfad === '/urlaubskonten/matrix') {
      return json({
        von: '2026-12-14',
        bis: '2026-12-27',
        tage: [],
        kolonnen: [],
        betriebsferien: [],
        feiertage: [],
        kollisionen: [],
        zeilen: [],
      });
    }
    if (pfad === '/urlaubskonten/kollisionen') {
      const von = url.searchParams.get('von') ?? '';
      const bis = url.searchParams.get('bis') ?? '';
      kollisionCalls.push({ von, bis });
      if (bis < von) return json({ detail: 'bis liegt vor von' }, 400);
      const abweisung = server.abweisung;
      const halten = server.halten;
      server.abweisung = null;
      server.halten = false;
      if (halten) await new Promise<void>((aufloesen) => {
        server.freigeben = aufloesen;
      });
      if (abweisung) return json({ detail: abweisung.detail }, abweisung.status);
      return json(ABWESENHEITEN.filter((a) => a.von_datum <= bis && a.bis_datum >= von));
    }
    return json([]);
  });

  return { kollisionCalls, server };
}
