/**
 * Mock-API und Helfer für fix-93-stempel-422-resync.spec.ts.
 *
 * Die Mock-API bildet das Stempelfolge-Gate aus
 * backend/app/services/clockin_service.py nach (_ERLAUBTE_FOLGETYPEN,
 * _STEMPELFOLGE_FEHLER): gleiche Meldungen, gleicher 422-Körper. Alle
 * Einträge sind von heute, das Tagesfenster der History ändert an der
 * Auswahl nichts.
 */
import { expect, type Page } from '@playwright/test';
import { api as cockpitApi } from './ms11-fixtures';

const TENANT = '11111111-1111-1111-1111-111111111111';

export const MA_USER = {
  id: '22345678-1234-1234-1234-123456789014',
  email: 'lukas@demo.local',
  vorname: 'Lukas',
  nachname: 'Becker',
  rolle: 'mitarbeiter',
  erfassungsmodus: 'kommen_gehen',
  tenant_id: TENANT,
  erfasst_eigene_zeit: true,
};

/** Das Cockpit ist Backoffice-Rollen vorbehalten; sein Panel liest denselben Store. */
export const DISPONENT_USER = {
  id: '42345678-1234-1234-1234-123456789016',
  email: 'rita@demo.local',
  vorname: 'Rita',
  nachname: 'Sachbearbeitung',
  rolle: 'disponent',
  tenant_id: TENANT,
  erfasst_eigene_zeit: true,
};

export type Typ = 'kommen' | 'gehen' | 'pause_start' | 'pause_ende' | 'dienstgang';

interface Eintrag {
  id: string;
  typ: Typ;
  timestamp: string;
}

interface Server {
  eintraege: Eintrag[];
  basisZeit: number;
}

interface Anfrage {
  method: string;
  pfad: string;
  status: number;
  limit: string | null;
}

/** clockin_service._ERLAUBTE_FOLGETYPEN: erlaubte Folgestempel je letztem Stempel. */
const ERLAUBTE_FOLGE: Record<string, Typ[]> = {
  none: ['kommen', 'dienstgang'],
  gehen: ['kommen', 'dienstgang'],
  kommen: ['pause_start', 'dienstgang', 'gehen'],
  pause_ende: ['pause_start', 'dienstgang', 'gehen'],
  dienstgang: ['pause_start', 'dienstgang', 'gehen'],
  pause_start: ['pause_ende', 'gehen'],
};

/** clockin_service._STEMPELFOLGE_FEHLER: [in Pause, sonst, Regel]. */
const FEHLER: Record<Typ, [string, string, string]> = {
  kommen: [
    'Sie befinden sich in einer Pause — bitte zuerst die Pause beenden.',
    'Bereits eingestempelt — bitte zuerst Pause starten oder ausstempeln.',
    'Stempelfolge_Bereits_Eingestempelt',
  ],
  pause_start: [
    'Pause läuft bereits.',
    'Pause kann nur während einer aktiven Arbeitszeit gestartet werden.',
    'Stempelfolge_Pause_Nicht_Moeglich',
  ],
  pause_ende: [
    'Keine aktive Pause zum Beenden.',
    'Keine aktive Pause zum Beenden.',
    'Stempelfolge_Keine_Aktive_Pause',
  ],
  dienstgang: [
    'Sie befinden sich in einer Pause — bitte zuerst die Pause beenden.',
    'Dienstgang während aktiver Pause nicht möglich.',
    'Stempelfolge_Pause_Aktiv',
  ],
  gehen: [
    'Bereits ausgestempelt bzw. noch nicht eingestempelt.',
    'Bereits ausgestempelt bzw. noch nicht eingestempelt.',
    'Stempelfolge_Bereits_Ausgestempelt',
  ],
};

export const MELDUNG = {
  bereitsEingestempelt: FEHLER.kommen[1],
  inPause: FEHLER.kommen[0],
  pauseLaueft: FEHLER.pause_start[0],
  bereitsAusgestempelt: FEHLER.gehen[0],
  keineAktivePause: FEHLER.pause_ende[0],
};

function gate(letzter: Typ | undefined, typ: Typ): { message: string; regel: string } | null {
  if ((ERLAUBTE_FOLGE[letzter ?? 'none'] ?? []).includes(typ)) return null;
  const [inPause, sonst, regel] = FEHLER[typ];
  return { message: letzter === 'pause_start' ? inPause : sonst, regel };
}

/** Ein Stempel, der serverseitig ankommt (zweites Gerät oder der angenommene der Seite). */
export function stempeln(server: Server, typ: Typ): Eintrag {
  // Streng steigende Zeitstempel: gleiche Millisekunden kippen die Reihenfolge im Client.
  const eintrag = {
    id: `e${server.eintraege.length + 1}`,
    typ,
    timestamp: new Date(server.basisZeit + server.eintraege.length * 1000).toISOString(),
  };
  server.eintraege.unshift(eintrag);
  return eintrag;
}

function statusAntwort(server: Server) {
  const letzter = server.eintraege[0];
  return {
    erfasst_eigene_zeit: true,
    darf_stempeln: true,
    ist_readonly: false,
    status: !letzter || letzter.typ === 'gehen' ? 'ruht' : letzter.typ === 'pause_start' ? 'pause' : 'laeuft',
    letzter_eintrag_typ: letzter?.typ ?? null,
    letzter_eintrag_am: letzter?.timestamp ?? null,
    heute_eintraege: server.eintraege.length,
    offener_vortag_eintrag_id: null,
    offener_vortag_am: null,
    rundung_einstellung: 'keine',
    ruhezeit_aktiv: false,
    letztes_schichtende_am: null,
    ruhezeit_frei_ab: null,
    arbzg_zeitzone: 'Europe/Berlin',
  };
}

const BRANCHEN_FLAGS = {
  preset: 'bau_handwerk',
  preset_name: 'Bau & Handwerk',
  flags: {
    kolonnen: true,
    maschinen: true,
    gaeb: true,
    schichtplan: true,
    stempeluhr: true,
    stundenzettel: true,
    kiosk: true,
    zertifikate: true,
    auftragsbuchung: true,
  },
  ueberschrieben: {},
  auswahl_offen: false,
  preset_gewaehlt_am: '2026-12-01T09:00:00+01:00',
};

/** Antwort der Mock-API für Pfade ohne Stempel-Bezug (wie wave3-fixes-59-65.spec.ts). */
const NEBEN_ANTWORTEN: Record<string, unknown> = {
  '/auth/demo-status': { demo_mode: false, sandbox_active: false },
  '/branding': { theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' },
  '/branchen/einstellungen': BRANCHEN_FLAGS,
  '/branchen/presets': { module: [], presets: [] },
  '/hinweise/zaehler': { warnung: 0, kritisch: 0 },
  '/hinweise': { hinweise: [], zaehler: { warnung: 0, kritisch: 0 } },
  '/notifications/live-alerts': { worked_today_min: 0, alerts: [] },
  '/audit-history': { total: 0, items: [] },
  '/settings/arbzg': { arbzg_zeitzone: 'Europe/Berlin' },
  '/settings/clock-drift': { clock_drift_warn_sec: 120, clock_drift_block_sec: 600 },
};

/**
 * Öffnet `ziel` mit eingeloggtem `user` und einer Mock-API um `anfang`.
 * Alle API-Aufrufe landen im Protokoll; /cockpit bekommt den Rest aus den MS11-Fixtures.
 */
export async function seiteOeffnen(
  page: Page,
  user: Record<string, unknown>,
  anfang: Typ[],
  ziel: '/dashboard' | '/time-tracking' | '/cockpit'
): Promise<{ server: Server; protokoll: Anfrage[] }> {
  const server: Server = { eintraege: [], basisZeit: Date.now() };
  anfang.forEach((typ) => stempeln(server, typ));
  const protokoll: Anfrage[] = [];

  await page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 })
    );
  }, user);
  if (ziel === '/cockpit') await cockpitApi(page);

  await page.route('**/api/v1/**', (route) => {
    const anfrage = route.request();
    const url = new URL(anfrage.url());
    const pfad = url.pathname.replace('/api/v1', '');
    const json = (daten: unknown, status = 200) => {
      protokoll.push({ method: anfrage.method(), pfad, status, limit: url.searchParams.get('limit') });
      return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(daten) });
    };

    if (pfad === '/zeiterfassung/clockin') {
      const { typ } = anfrage.postDataJSON() as { typ: Typ };
      const abgelehnt = gate(server.eintraege[0]?.typ, typ);
      if (abgelehnt) return json({ detail: abgelehnt }, 422);
      return json({ ...stempeln(server, typ), clock_drift_warnung: null });
    }
    if (pfad === '/zeiterfassung/history') {
      return json(server.eintraege.slice(0, Number(url.searchParams.get('limit') ?? 50)));
    }
    if (pfad === '/zeiterfassung/meine/status') return json(statusAntwort(server));
    if (pfad === '/auth/me') return json(user);
    if (pfad === '/zeiterfassung/server-zeit') {
      return json({ server_utc: new Date().toISOString(), zeitzone: 'Europe/Berlin', utc_offset_minuten: 60, zeitquelle_modus: 'system_ntp' });
    }
    if (ziel === '/cockpit') return route.fallback();
    return json(pfad in NEBEN_ANTWORTEN ? NEBEN_ANTWORTEN[pfad] : []);
  });

  await page.goto(ziel);
  return { server, protokoll };
}

/** Marker im <html>-Element: überlebt SPA-Wechsel, ein Neuladen verliert ihn. */
export async function markieren(page: Page): Promise<void> {
  await page.evaluate(() => document.documentElement.setAttribute('data-qa93', 'geladen'));
}

export async function ohneNeuladen(page: Page, schritt: string): Promise<void> {
  const marker = await page.evaluate(() => document.documentElement.getAttribute('data-qa93'));
  expect(marker, `${schritt}: die Seite wurde neu geladen`).toBe('geladen');
}

/** Stand der Stempelkarte: Status-Chip und die gerade bedienbaren Knöpfe (in DOM-Reihenfolge). */
export async function karte(page: Page): Promise<{ badge: string; aktiv: string[] }> {
  const badge = (await page.getByTestId('stamp-status-badge').innerText()).trim();
  const aktiv = await page
    .locator('[data-testid^="stamp-btn-"]:enabled')
    .evaluateAll((knoepfe) =>
      knoepfe.map((k) => k.getAttribute('data-testid')?.replace('stamp-btn-', '') ?? '')
    );
  return { badge, aktiv };
}

export async function toast(page: Page, text: string): Promise<void> {
  await expect(page.locator('[role="status"]').filter({ hasText: text }), `Toast: ${text}`).toBeVisible();
}
