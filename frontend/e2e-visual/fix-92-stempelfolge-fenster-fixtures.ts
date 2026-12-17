/**
 * Mock-API und Helfer für fix-92-stempelfolge-fenster.spec.ts.
 *
 * Die Mock-API bildet das Stempelfolge-Gate aus backend/app/services/clockin_service.py
 * nach (stempelfolge_beginn, _ERLAUBTE_FOLGETYPEN, Regel-Kennungen) und den Status aus
 * routers/zeiterfassung_meine.py: beides liest den jüngsten Stempel seit gestern
 * 00:00 Europe/Berlin, der Hinweis den jüngsten Stempel vor heute - egal wie alt.
 * Die Einträge liegen zum Teil Wochen zurück, deshalb filtert die History nach
 * von_datum/bis_datum (Kalendertage in Berlin) wie das Backend.
 */
import { expect, type Page } from '@playwright/test';
import { KPI, api as cockpitApi } from './ms11-fixtures';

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

export type Ziel = '/dashboard' | '/cockpit';

interface Eintrag {
  id: string;
  typ: Typ;
  timestamp: string;
}

interface Server {
  eintraege: Eintrag[];
  /** Feste Uhr der Seite (Millisekunden): neue Stempel zählen von hier. */
  uhr: number;
}

interface Anfrage {
  method: string;
  pfad: string;
  status: number;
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

/** clockin_service._STEMPELFOLGE_FEHLER: Regel-Kennung je abgelehntem Stempel. */
const FEHLER_REGEL: Record<Typ, string> = {
  kommen: 'Stempelfolge_Bereits_Eingestempelt',
  pause_start: 'Stempelfolge_Pause_Nicht_Moeglich',
  pause_ende: 'Stempelfolge_Keine_Aktive_Pause',
  dienstgang: 'Stempelfolge_Pause_Aktiv',
  gehen: 'Stempelfolge_Bereits_Ausgestempelt',
};

/** zeiterfassung_meine._OFFENE_TYPEN: Stempel, die eine Arbeitszeit oder Pause öffnen. */
const OFFENE_TYPEN: readonly Typ[] = ['kommen', 'pause_start', 'pause_ende', 'dienstgang'];

const BERLIN = 'Europe/Berlin';
const TAG = new Intl.DateTimeFormat('en-CA', {
  timeZone: BERLIN,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
});
const STUNDE = new Intl.DateTimeFormat('en-GB', {
  timeZone: BERLIN,
  hour: '2-digit',
  hourCycle: 'h23',
});

/** 00:00 Europe/Berlin eines Kalendertags. */
function mitternacht(jahr: number, monat: number, tag: number): number {
  const utc = Date.UTC(jahr, monat - 1, tag);
  // Zu dieser UTC-Stunde zeigt Berlin 01:00 oder 02:00 (Sommerzeit).
  return utc - Number(STUNDE.format(new Date(utc))) * 3_600_000;
}

/** [Jahr, Monat, Tag] des Kalendertags in Berlin. */
function kalenderTag(zeit: number): [number, number, number] {
  return TAG.format(new Date(zeit)).split('-').map(Number) as [number, number, number];
}

/** Inklusives Zeitfenster eines Kalendertags ('YYYY-MM-DD'), wie tageszeitraum im Backend. */
function tagesfenster(datum: string): [number, number] {
  const [jahr, monat, tag] = datum.split('-').map(Number);
  return [mitternacht(jahr, monat, tag), mitternacht(jahr, monat, tag + 1) - 1];
}

/** clockin_service.stempelfolge_beginn: gestern 00:00 Europe/Berlin. */
function fensterBeginn(server: Server): number {
  const [jahr, monat, tag] = kalenderTag(server.uhr);
  return mitternacht(jahr, monat, tag - 1);
}

const zeit = (eintrag: Eintrag): number => Date.parse(eintrag.timestamp);

/** Stempel, der serverseitig ankommt: Anfangsbestand, Zeitkorrektur oder angenommener Stempel der Seite. */
export function stempeln(server: Server, typ: Typ, timestamp?: string): Eintrag {
  const eintrag = {
    id: `e${server.eintraege.length + 1}`,
    typ,
    // Streng steigende Zeitstempel: gleiche Millisekunden kippen die Reihenfolge im Client.
    timestamp: timestamp ?? new Date(server.uhr + server.eintraege.length * 1000).toISOString(),
  };
  server.eintraege = [...server.eintraege, eintrag].sort((a, b) => zeit(b) - zeit(a));
  return eintrag;
}

function statusAntwort(server: Server) {
  const heute = mitternacht(...kalenderTag(server.uhr));
  const letzter = server.eintraege.find((e) => zeit(e) >= fensterBeginn(server));
  const vorHeute = server.eintraege.find((e) => zeit(e) < heute);
  const offen = vorHeute && OFFENE_TYPEN.includes(vorHeute.typ) ? vorHeute : null;
  return {
    erfasst_eigene_zeit: true,
    darf_stempeln: true,
    ist_readonly: false,
    status: !letzter || letzter.typ === 'gehen' ? 'ruht' : letzter.typ === 'pause_start' ? 'pause' : 'laeuft',
    letzter_eintrag_typ: letzter?.typ ?? null,
    letzter_eintrag_am: letzter?.timestamp ?? null,
    heute_eintraege: server.eintraege.filter((e) => zeit(e) >= heute).length,
    offener_vortag_eintrag_id: offen?.id ?? null,
    offener_vortag_am: offen?.timestamp ?? null,
    rundung_einstellung: 'keine',
    // Die 11-Stunden-Ruhezeit ändert an #92 nichts; hier ist sie immer abgelaufen.
    ruhezeit_aktiv: false,
    letztes_schichtende_am: null,
    ruhezeit_frei_ab: null,
    arbzg_zeitzone: BERLIN,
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
 * Öffnet `ziel` mit eingeloggtem `user`, einer Mock-API um `anfang` und einer
 * festen Uhr `jetzt`. Alle API-Aufrufe landen im Protokoll; /cockpit bekommt
 * den Rest aus den MS11-Fixtures.
 */
export async function seiteOeffnen(
  page: Page,
  user: Record<string, unknown>,
  anfang: [Typ, string][],
  ziel: Ziel,
  jetzt: string
): Promise<{ server: Server; protokoll: Anfrage[] }> {
  const server: Server = { eintraege: [], uhr: Date.parse(jetzt) };
  anfang.forEach(([typ, timestamp]) => stempeln(server, typ, timestamp));
  const protokoll: Anfrage[] = [];

  await page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 })
    );
  }, user);
  // Der "Stand" der KPI-Kacheln geht mit der festen Uhr, sonst nennt er ein
  // anderes Datum als die Kopfzeile.
  if (ziel === '/cockpit') await cockpitApi(page, { kpi: { ...KPI, stand: jetzt } });
  await page.clock.setFixedTime(new Date(jetzt));

  await page.route('**/api/v1/**', (route) => {
    const anfrage = route.request();
    const url = new URL(anfrage.url());
    const pfad = url.pathname.replace('/api/v1', '');
    const json = (daten: unknown, status = 200) => {
      protokoll.push({ method: anfrage.method(), pfad, status });
      return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(daten) });
    };

    if (pfad === '/zeiterfassung/clockin') {
      const { typ } = anfrage.postDataJSON() as { typ: Typ };
      const letzter = server.eintraege.find((e) => zeit(e) >= fensterBeginn(server));
      if (!(ERLAUBTE_FOLGE[letzter?.typ ?? 'none'] ?? []).includes(typ)) {
        return json({ detail: { message: 'Abgelehnt', regel: FEHLER_REGEL[typ] } }, 422);
      }
      return json({ ...stempeln(server, typ), clock_drift_warnung: null });
    }
    if (pfad === '/zeiterfassung/history') {
      const von = url.searchParams.get('von_datum');
      const bis = url.searchParams.get('bis_datum');
      return json(
        server.eintraege
          .filter((e) => (!von || zeit(e) >= tagesfenster(von)[0]) && (!bis || zeit(e) <= tagesfenster(bis)[1]))
          .slice(0, Number(url.searchParams.get('limit') ?? 50))
      );
    }
    if (pfad === '/zeiterfassung/meine/status') return json(statusAntwort(server));
    if (pfad === '/auth/me') return json(user);
    if (pfad === '/zeiterfassung/server-zeit') {
      return json({ server_utc: jetzt, zeitzone: BERLIN, utc_offset_minuten: 60, zeitquelle_modus: 'system_ntp' });
    }
    if (ziel === '/cockpit') return route.fallback();
    return json(pfad in NEBEN_ANTWORTEN ? NEBEN_ANTWORTEN[pfad] : []);
  });

  await page.goto(ziel);
  return { server, protokoll };
}

/** Marker im <html>-Element: überlebt SPA-Wechsel, ein Neuladen verliert ihn. */
export async function markieren(page: Page): Promise<void> {
  await page.evaluate(() => document.documentElement.setAttribute('data-qa92', 'geladen'));
}

export async function ohneNeuladen(page: Page, schritt: string): Promise<void> {
  const marker = await page.evaluate(() => document.documentElement.getAttribute('data-qa92'));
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

/**
 * Ein Toast (react-hot-toast). Die Rolle "status" teilen sich die Toasts mit
 * dauerhaften Live-Regionen der Seite, deshalb über die Toast-Liste selektiert -
 * dieselbe Basis für "da" und "wieder weg".
 */
const TOASTS = '[data-rht-toaster] [role="status"]';

export async function toast(page: Page, text: string): Promise<void> {
  await expect(page.locator(TOASTS).filter({ hasText: text }), `Toast: ${text}`).toBeVisible();
}
