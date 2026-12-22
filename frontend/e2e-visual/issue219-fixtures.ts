/**
 * Mock-API für issue219-symbol-abstand.spec.ts (GitHub Issue #219).
 *
 * Admin-Konto für die beiden Seiten mit eigenem Katalog: /abwesenheiten (eine
 * aktive und eine inaktive Art, ein Ferieneintrag; Umschalten, Anlegen und
 * Löschen ändern den Stand) und /monatsabschluss (im laufenden Monat gibt es
 * offene Blocker, in jedem anderen ist die Periode bereit für den Export).
 */
import { type Page } from '@playwright/test';

const TENANT = '11111111-1111-1111-1111-111111111111';

const ADMIN_USER = {
  id: '22345678-1234-1234-1234-123456789014',
  email: 'admin@demo.local',
  vorname: 'Anton',
  nachname: 'Admin',
  rolle: 'admin',
  tenant_id: TENANT,
};

const LEERE_MATRIX = {
  von: '2026-12-14',
  bis: '2026-12-27',
  tage: [],
  kolonnen: [],
  betriebsferien: [],
  feiertage: [],
  kollisionen: [],
  zeilen: [],
};

function art(code: string, bezeichnung: string, kategorie: string, aktiv: boolean) {
  return {
    id: `a-${code}`,
    tenant_id: TENANT,
    code,
    bezeichnung,
    kategorie,
    genehmigung_noetig: true,
    aktiv,
    max_tage_jahr: null as number | null,
    bezahlt: true,
    farbe: null,
    hinweis: null,
  };
}

function cockpit(jahr: number, monat: number, blocker: number) {
  return {
    jahr,
    monat,
    zeilen: [
      {
        user_id: ADMIN_USER.id,
        name: 'Max Mustermann',
        personalnummer: '101',
        stufe: 'vorgesetzt',
        periode_status: 'REVIEW_LOCKED',
        ist_festgehalt: false,
        employment_type: 'FULL_TIME',
        arbzg_bestaetigt: false,
        r8_blocker_count: blocker,
        r8_blocker_codes: blocker > 0 ? ['AUTO_PAUSE_OFFEN', 'MINDESTLOHN_UNTERLAUFEN'] : [],
      },
    ],
    retro_deltas: [],
    festgehalt_schutz_anzahl: 0,
  };
}

export async function setupIssue219AdminMocks(page: Page) {
  const katalog = [
    art('urlaub', 'Urlaub', 'urlaub', true),
    art('fortbildung', 'Fortbildung', 'bildung', false),
  ];
  const ferien = [
    {
      id: 'f1',
      tenant_id: TENANT,
      von_datum: '2026-12-24',
      bis_datum: '2026-12-26',
      bezeichnung: 'Betriebsruhe Winter',
      jahr: 2026,
      created_at: '2026-12-01T09:00:00+01:00',
    },
  ];
  // Die Seite startet im laufenden Monat; der Test wechselt auf einen anderen.
  const sperrMonat = new Date().getMonth() + 1;

  await page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }),
    );
    localStorage.setItem('timestamps_color_mode', 'light');
  }, ADMIN_USER);

  await page.route('**/api/v1/**', async (route) => {
    const anfrage = route.request();
    const url = new URL(anfrage.url());
    const methode = anfrage.method();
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

    if (pfad === '/urlaubskonten/matrix') return json(LEERE_MATRIX);

    if (pfad === '/abwesenheiten' && methode === 'GET') {
      return json({ katalog, betriebsferien: ferien });
    }
    if (pfad.startsWith('/abwesenheiten/katalog/') && methode === 'PATCH') {
      const treffer = katalog.find((a) => a.code === pfad.split('/').at(-1));
      if (!treffer) return json({ detail: 'Abwesenheitsart nicht gefunden' }, 404);
      const { aktiv } = anfrage.postDataJSON() as { aktiv: boolean };
      treffer.aktiv = aktiv;
      return json(treffer);
    }
    if (pfad === '/abwesenheiten/betriebsferien' && methode === 'POST') {
      const daten = anfrage.postDataJSON() as {
        von_datum: string;
        bis_datum: string;
        bezeichnung?: string;
      };
      const neu = {
        id: `f${ferien.length + 1}`,
        tenant_id: TENANT,
        ...daten,
        bezeichnung: daten.bezeichnung ?? 'Betriebsferien',
        jahr: Number(daten.von_datum.slice(0, 4)),
        created_at: '2026-12-18T09:00:00+01:00',
      };
      ferien.push(neu);
      return json(neu, 201);
    }
    if (pfad.startsWith('/abwesenheiten/betriebsferien/') && methode === 'DELETE') {
      const stelle = ferien.findIndex((f) => f.id === pfad.split('/').at(-1));
      if (stelle === -1) return json({ detail: 'Betriebsferien nicht gefunden' }, 404);
      ferien.splice(stelle, 1);
      return route.fulfill({ status: 204 });
    }

    if (pfad === '/monatsabschluesse/status') {
      return json({ jahr: Number(url.searchParams.get('jahr')), monate: [] });
    }
    if (pfad === '/monatsabschluesse/periode-cockpit') {
      const jahr = Number(url.searchParams.get('jahr'));
      const monat = Number(url.searchParams.get('monat'));
      return json(cockpit(jahr, monat, monat === sperrMonat ? 2 : 0));
    }
    return json([]);
  });

  return { sperrMonat };
}
