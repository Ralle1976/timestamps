/**
 * Mock-API und Helfer für fix-125-urlaubskonto-format.spec.ts; die Bausteine
 * (Zeilen, Matrix, Nebenantworten) nutzt auch #230, siehe
 * urlaubskonto-namensspalte-issue230-fixtures.ts.
 *
 * Die Daten decken die Fälle aus #125 ab: eigenes Konto mit negativem Rest,
 * dazu in der Kontenliste ein Aktiver mit positivem Rest, ein Ehemaliger
 * (mitarbeiter_aktiv false, Rest negativ) und ein Konto ohne Stammsatz.
 * Die Matrix-Antwort folgt dem angefragten Zeitraum, damit der Test nicht vom
 * Wochentag abhängt.
 */
import { expect, type Page } from '@playwright/test';

const TENANT = '11111111-1111-1111-1111-111111111111';
const ADMIN_ID = '22345678-1234-1234-1234-123456789001';
const AKTIV_ID = '22345678-1234-1234-1234-123456789002';
const EHEMALIG_ID = '22345678-1234-1234-1234-123456789003';
const OHNE_STAMMSATZ_ID = '22345678-1234-1234-1234-123456789004';

export const ADMIN = {
  id: ADMIN_ID,
  email: 'admin@demo.local',
  vorname: 'Alex',
  nachname: 'Admin',
  rolle: 'admin',
  tenant_id: TENANT,
};

export function konto(
  user_id: string,
  name: string | null,
  personalnummer: string | null,
  mitarbeiter_aktiv: boolean | null
) {
  return {
    id: `k-${user_id.slice(-3)}`,
    tenant_id: TENANT,
    user_id,
    mitarbeiter_name: name,
    personalnummer,
    mitarbeiter_aktiv,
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
}

export function stand(anspruch: number, uebertrag: number, verbraucht: number, bewegungen = 0) {
  return {
    jahr: 2026,
    jahresanspruch_tage: anspruch,
    anspruch_anteilig_tage: anspruch,
    uebertrag_tage: uebertrag,
    bewegungen_tage: bewegungen,
    uebertrag_verfallen: false,
    verfallen_am: '2027-03-31',
    verbraucht_tage: verbraucht,
    verbleibend_tage: anspruch + uebertrag + bewegungen - verbraucht,
    gesamtkontingent_tage: anspruch + uebertrag,
  };
}

export const ZEILEN = [
  { konto: konto(ADMIN_ID, 'Alex Admin', '100', true), stand: stand(30, 0, 30.5) },
  { konto: konto(AKTIV_ID, 'Anna Aktiv', '101', true), stand: stand(25, 3, 15.5, 2) },
  {
    konto: { ...konto(EHEMALIG_ID, 'Erik Ehemalig', '102', false), austrittsdatum: '2026-09-30' },
    stand: stand(20, 2.5, 26),
  },
  { konto: konto(OHNE_STAMMSATZ_ID, null, null, null), stand: stand(10, 0, 8) },
];

export const KOLLISIONEN = [
  {
    user_id: AKTIV_ID,
    name: 'Anna Aktiv',
    typ: 'urlaub',
    von_datum: '2027-01-04',
    bis_datum: '2027-01-08',
    ist_vertreter: false,
  },
  {
    user_id: '22345678-1234-1234-1234-123456789005',
    name: 'Vera Vertreterin',
    typ: 'fza',
    von_datum: '2027-01-06',
    bis_datum: '2027-01-06',
    ist_vertreter: true,
  },
];

export const NEBEN_ANTWORTEN: Record<string, unknown> = {
  '/auth/demo-status': { demo_mode: false, sandbox_active: false },
  '/branding': { theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' },
  '/branchen/einstellungen': {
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
  },
  '/branchen/presets': { module: [], presets: [] },
  '/hinweise/zaehler': { warnung: 0, kritisch: 0 },
  '/hinweise': { hinweise: [], zaehler: { warnung: 0, kritisch: 0 } },
  '/notifications/live-alerts': { worked_today_min: 0, alerts: [] },
  '/audit-history': { total: 0, items: [] },
  '/settings/arbzg': { arbzg_zeitzone: 'Europe/Berlin' },
  '/settings/clock-drift': { clock_drift_warn_sec: 120, clock_drift_block_sec: 600 },
};

function isoTag(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

/** Matrix für den angefragten Zeitraum: Eintrag am 1. und 2. Tag, Kollision am 1. Tag. */
export function matrix(url: URL) {
  const von = url.searchParams.get('von') ?? '';
  const bis = url.searchParams.get('bis') ?? von;
  const tage: string[] = [];
  for (let d = new Date(`${von}T00:00:00`); isoTag(d) <= bis && tage.length < 62; d.setDate(d.getDate() + 1)) {
    tage.push(isoTag(d));
  }
  return {
    von,
    bis,
    tage,
    kolonnen: [{ id: 'k1', name: 'Kolonne Nord' }],
    betriebsferien: [],
    feiertage: [],
    kollisionen: tage.length
      ? [
          {
            datum: tage[0],
            kolonne_name: 'Kolonne Nord',
            anzahl: 2,
            mitarbeiter_ids: [AKTIV_ID, EHEMALIG_ID],
            mitarbeiter_namen: ['Anna Aktiv', 'Ben Bande'],
            ist_vertreter_konflikt: false,
          },
        ]
      : [],
    zeilen: [
      {
        user_id: AKTIV_ID,
        name: 'Anna Aktiv',
        personalnummer: '101',
        kolonne_id: 'k1',
        kolonne_name: 'Kolonne Nord',
        urlaub_rest_tage: 12.5,
        eintraege:
          tage.length > 1
            ? [
                {
                  id: 'm1',
                  typ: 'urlaub',
                  kuerzel: 'U',
                  gruppe: 'urlaub',
                  label: 'Urlaub',
                  lohn_wertung: 'Bezahlt · mindert Urlaubskonto',
                  bezahlt: true,
                  status: 'genehmigt',
                  von_datum: tage[0],
                  bis_datum: tage[1],
                  grund: null,
                },
              ]
            : [],
      },
    ],
  };
}

export interface Server {
  /** Zeitraum der letzten Matrix-Anfrage (von/bis im Body der Antwort). */
  matrix: { von: string; bis: string };
}

/** Öffnet /urlaubskonto als Admin mit Mock-API; der Admin hat ein eigenes Konto. */
export async function seiteOeffnen(page: Page): Promise<Server> {
  const server: Server = { matrix: { von: '', bis: '' } };

  await page.addInitScript((user) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-proof-refresh');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
    );
  }, ADMIN);

  await page.route('**/api/v1/**', (route) => {
    const url = new URL(route.request().url());
    const pfad = url.pathname.replace('/api/v1', '');
    const json = (daten: unknown) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(daten) });
    if (pfad === '/urlaubskonten/me') return json(ZEILEN[0]);
    if (pfad === '/urlaubskonten/kollisionen') return json(KOLLISIONEN);
    if (pfad === '/urlaubskonten/matrix') {
      server.matrix = { von: url.searchParams.get('von') ?? '', bis: url.searchParams.get('bis') ?? '' };
      return json(matrix(url));
    }
    if (pfad === '/urlaubskonten') return json(ZEILEN);
    if (pfad === '/auth/me') return json(ADMIN);
    return json(pfad in NEBEN_ANTWORTEN ? NEBEN_ANTWORTEN[pfad] : []);
  });

  await page.goto('/urlaubskonto');
  await expect(page.getByRole('heading', { name: 'Mein Urlaubsstand 2026' })).toBeVisible();
  return server;
}

/** dd.MM.yyyy aus einem ISO-Tag, als Zeichenkette (ohne Zeitzonen-Einfluss). */
export function deDatum(iso: string): string {
  return `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}`;
}

export function plusEinTag(iso: string): string {
  const d = new Date(`${iso}T00:00:00`);
  d.setDate(d.getDate() + 1);
  return isoTag(d);
}

export interface Kartenmass {
  key: string;
  x: number;
  y: number;
  breite: number;
  zahl: string;
  /** Rechte Kante der Einheit „Tage“ gegenüber der Innenkante der Karte; > 0 heißt Überstand. */
  ueberstand: number;
  /** Zahl und Einheit stehen in derselben Zeile. */
  gleicheZeile: boolean;
  labelZeilen: number;
}

/** Geometrie der sechs Standeskarten für den Layout-Nachweis. */
export async function kartenMessen(page: Page): Promise<Kartenmass[]> {
  return page
    .locator('[aria-labelledby="stand-heading"] .grid > div')
    .evaluateAll((karten) =>
      karten.map((karte) => {
        const box = karte.getBoundingClientRect();
        const label = karte.querySelector('p');
        const zahl = karte.querySelector('p:nth-of-type(2) span');
        const einheit = karte.querySelector('p:nth-of-type(2) span:nth-child(2)');
        if (!label || !zahl || !einheit) throw new Error('Karte ohne Label, Zahl oder Einheit');
        const z = zahl.getBoundingClientRect();
        const e = einheit.getBoundingClientRect();
        const range = document.createRange();
        range.selectNodeContents(label);
        const zeilen = new Set([...range.getClientRects()].map((r) => Math.round(r.top))).size;
        return {
          key: label.textContent ?? '',
          x: Math.round(box.left),
          y: Math.round(box.top),
          breite: Math.round(box.width),
          zahl: zahl.textContent ?? '',
          ueberstand: Math.round(e.right - (box.right - parseFloat(getComputedStyle(karte).paddingRight))),
          gleicheZeile: Math.abs((z.top + z.bottom) / 2 - (e.top + e.bottom) / 2) < 8,
          labelZeilen: zeilen,
        };
      })
    );
}
