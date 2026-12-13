/**
 * Visual-Proof für MS 9 (Planung, Ressourcen, Meine Termine).
 *
 * Läuft gegen den gebauten Vite-Bundle (`npm run build`, `vite preview`)
 * und beantwortet alle API-Aufrufe mit festen Beispieldaten. Damit sind die
 * Screenshots reproduzierbar, ohne PostgreSQL/Backend auf dem Rechner.
 *
 * Aufruf: node scripts/visual-proof.mjs [baseUrl]
 * Ergebnis: ../docs/features/screenshots/ms9-*.png
 */
import { chromium } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const hier = dirname(fileURLToPath(import.meta.url));
const ziel = resolve(hier, '../../docs/features/screenshots');
const base = process.argv[2] ?? 'http://127.0.0.1:4173';

mkdirSync(ziel, { recursive: true });

const mitarbeiter = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'anna@example.test',
  vorname: 'Anna',
  nachname: 'Albrecht',
  rolle: 'admin',
  tenant_id: '99999999-9999-9999-9999-999999999999',
  kolonne_id: '22222222-2222-2222-2222-222222222222',
};

const ressourcen = [
  {
    id: 'r-anna',
    typ: 'mitarbeiter',
    name: 'Anna Albrecht',
    mitarbeiter_id: '11111111-1111-1111-1111-111111111111',
    kennzeichen: null,
    kolonne_id: '22222222-2222-2222-2222-222222222222',
    benoetigte_qualifikation: null,
    arbeitstage: ['mo', 'di', 'mi', 'do', 'fr'],
    tages_soll_stunden: '8.00',
    ist_aktiv: true,
    qualifikationen: [
      { qualifikation_id: 'q-kran', code: 'KMW', bezeichnung: 'Kranmaschinen-Wartungsschein', ausgestellt_am: '2024-05-02', gueltig_bis: '2027-05-01' },
    ],
  },
  {
    id: 'r-ben',
    typ: 'mitarbeiter',
    name: 'Ben Berger',
    mitarbeiter_id: '33333333-3333-3333-3333-333333333333',
    kennzeichen: null,
    kolonne_id: '22222222-2222-2222-2222-222222222222',
    benoetigte_qualifikation: null,
    arbeitstage: ['mo', 'di', 'mi', 'do', 'fr'],
    tages_soll_stunden: '8.00',
    ist_aktiv: true,
    qualifikationen: [
      { qualifikation_id: 'q-bagger', code: 'BGL', bezeichnung: 'Baggerführerschein', ausgestellt_am: '2023-09-01', gueltig_bis: '2026-08-31' },
    ],
  },
  {
    id: 'r-kran',
    typ: 'maschine',
    name: 'Turmdrehkran 1',
    mitarbeiter_id: null,
    kennzeichen: 'KR-2024-01',
    kolonne_id: '22222222-2222-2222-2222-222222222222',
    benoetigte_qualifikation: { id: 'q-kran', code: 'KMW', bezeichnung: 'Kranmaschinen-Wartungsschein' },
    arbeitstage: null,
    tages_soll_stunden: '8.00',
    ist_aktiv: true,
    qualifikationen: [],
  },
  {
    id: 'r-bagger',
    typ: 'maschine',
    name: 'Minibagger 3t',
    mitarbeiter_id: null,
    kennzeichen: 'BA-2022-07',
    kolonne_id: null,
    benoetigte_qualifikation: { id: 'q-bagger', code: 'BGL', bezeichnung: 'Baggerführerschein' },
    arbeitstage: null,
    tages_soll_stunden: '8.00',
    ist_aktiv: true,
    qualifikationen: [],
  },
];

const jetzt = new Date();
const montag = new Date(jetzt);
montag.setDate(jetzt.getDate() - ((jetzt.getDay() + 6) % 7));
montag.setHours(0, 0, 0, 0);

function am(tagVersatz, stunde, minute = 0) {
  const datum = new Date(montag);
  datum.setDate(montag.getDate() + tagVersatz);
  datum.setHours(stunde, minute, 0, 0);
  return datum.toISOString();
}

const auftrag = {
  id: 'a-1',
  name: 'Baustelle Musterstraße 12',
  adresse: 'Musterstraße 12, 10115 Berlin',
  nummer: 'AU-2026-014',
};

function termin(id, titel, tag, von, bis, status, ressourcenIds, extra = {}) {
  return {
    id,
    titel,
    start: am(tag, von, 0),
    ende: am(tag, bis, 0),
    status,
    auftrag_id: auftrag.id,
    auftrag_name: auftrag.name,
    auftrag_adresse: auftrag.adresse,
    kolonne_id: '22222222-2222-2222-2222-222222222222',
    kolonne_name: 'Kolonne Nord',
    serie_id: null,
    serie_start: null,
    ausnahme_grund: null,
    notiz: extra.notiz ?? null,
    ressourcen: ressourcen.filter((ressource) => ressourcenIds.includes(ressource.id)),
  };
}

const termine = [
  termin('t-1', 'Kranmontage Ost', 0, 7, 16, 'freigegeben', ['r-anna', 'r-kran'], {
    notiz: 'Bitte Absperrung Ost mitbringen.',
  }),
  termin('t-2', 'Aushub Grube 2', 1, 8, 12, 'bestaetigt', ['r-ben', 'r-bagger']),
  termin('t-3', 'Dachsanierung Nord', 2, 6, 14, 'entwurf', ['r-anna']),
  termin('t-4', 'Materialannahme', 3, 9, 11, 'vorgemerkt', ['r-ben']),
  termin('t-5', 'Kranprüfung', 4, 10, 15, 'freigegeben', ['r-anna', 'r-kran']),
];

const konflikte = [
  {
    typ: 'bediener_fehlt',
    grad: 'blockiert',
    meldung: 'Kein qualifizierter Bediener für Minibagger 3t am Dienstag (erforderlich: BGL)',
    ressource_id: 'r-bagger',
    ressource_name: 'Minibagger 3t',
    eintrag_id: 't-2',
    titel: 'Aushub Grube 2',
    von: null,
    bis: null,
    datum: am(1, 0).slice(0, 10),
  },
  {
    typ: 'freier_tag',
    grad: 'warnung',
    meldung: 'Anna Albrecht: Feiertag am Freitag (Betriebsferientag)',
    ressource_id: 'r-anna',
    ressource_name: 'Anna Albrecht',
    eintrag_id: 't-5',
    titel: 'Kranprüfung',
    von: null,
    bis: null,
    datum: am(4, 0).slice(0, 10),
  },
];

function tagDatum(index) {
  // calendar label independent of the Node process timezone
  const datum = new Date(Date.UTC(montag.getFullYear(), montag.getMonth(), montag.getDate() + index));
  return datum.toISOString().slice(0, 10);
}

function kapazitaet() {
  const tage = Array.from({ length: 7 }, (_, index) => {
    const istArbeitstag = index < 5;
    const netto = istArbeitstag ? '24.00' : '0.00';
    const geplant = ['16.00', '12.00', '14.00', '8.00', '10.00', '0.00', '0.00'][index];
    const auslastung = istArbeitstag ? ['66.7', '50.0', '58.3', '33.3', '41.7'][index] ?? '0.0' : null;
    return {
      datum: tagDatum(index),
      ist_arbeitstag: istArbeitstag,
      ist_feiertag: false,
      feiertag: null,
      brutto_stunden: netto,
      abwesenheit_stunden: index === 3 ? '8.00' : '0.00',
      netto_stunden: netto,
      geplant_stunden: geplant,
      auslastung_prozent: auslastung,
      ampel: auslastung === null ? 'grau' : Number(auslastung) > 100 ? 'rot' : Number(auslastung) >= 85 ? 'gelb' : 'gruen',
    };
  });
  return {
    von: tage[0].datum,
    bis: tage[6].datum,
    datenbasis: 'vollstaendig',
    hinweise: ['What-if: 4 statt 3 Mitarbeiter'],
    summe: {
      brutto_stunden: '120.00',
      abwesenheit_stunden: '8.00',
      netto_stunden: '112.00',
      geplant_stunden: '60.00',
      auslastung_prozent: '53.6',
      ampel: 'gruen',
    },
    tage,
  };
}

const antworten = {
  '/api/v1/auth/me': mitarbeiter,
  '/api/v1/auth/demo-status': { demo_mode: false, reset_interval: 'stündlich' },
  '/api/v1/auftraege': [auftrag],
  '/api/v1/kolonnen': [],
  '/api/v1/planung/ressourcen': ressourcen,
  '/api/v1/planung/qualifikationen': [
    { id: 'q-kran', code: 'KMW', bezeichnung: 'Kranmaschinen-Wartungsschein', beschreibung: null, ist_aktiv: true },
    { id: 'q-bagger', code: 'BGL', bezeichnung: 'Baggerführerschein', beschreibung: null, ist_aktiv: true },
  ],
  '/api/v1/planung/eintraege': termine,
  '/api/v1/planung/konflikte': konflikte,
  '/api/v1/planung/kapazitaet': kapazitaet(),
  '/api/v1/planung/meine-termine': termine.filter((eintrag) => ['freigegeben', 'bestaetigt'].includes(eintrag.status)),
  '/api/v1/planung/horizont': {
    sichtbarkeits_horizont_tage: 28,
    sichtbar_bis: new Date(jetzt.getTime() + 28 * 86400000).toISOString(),
  },
  '/api/v1/planung/einstellungen': { horizont_tage: 28, kolonne_id: null, geerbt: false },
  '/api/v1/planung/serien': [],
  '/api/v1/zeiterfassung/history': [],
};

// Detailansichten je Ressource (sonst rendert die Seite ohne Stammdaten)
for (const ressource of ressourcen) {
  antworten[`/api/v1/planung/ressourcen/${ressource.id}`] = {
    ...ressource,
    stundensaetze: ressource.typ === 'maschine'
      ? [{ id: `satz-${ressource.id}`, satz_eur: '38.50', gueltig_von: '2026-01-01', gueltig_bis: null }]
      : [],
    sperrzeiten: ressource.typ === 'maschine'
      ? [{ id: `sperre-${ressource.id}`, typ: 'tuev_uvv', von: '2026-12-14', bis: '2026-12-14', bezeichnung: 'UVV-Prüfung' }]
      : [],
  };
}

const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 1440, height: 1080 },
  locale: 'de-DE',
  timezoneId: 'Europe/Berlin',
});
await context.addInitScript((user) => {
  localStorage.setItem('timestamps_access_token', 'visual-proof-token');
  localStorage.setItem('timestamps_refresh_token', 'visual-proof-refresh');
  localStorage.setItem(
    'auth-storage',
    JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
  );
}, mitarbeiter);

await context.route('**/api/v1/**', async (route) => {
  const pfad = new URL(route.request().url()).pathname;
  if (pfad in antworten) {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(antworten[pfad]) });
    return;
  }
  await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({}) });
});

const page = await context.newPage();
page.on('pageerror', (fehler) => console.error('pageerror:', fehler.stack ?? fehler.message));
page.on('console', (nachricht) => {
  if (nachricht.type() === 'error') console.error('console:', nachricht.text());
});

async function schuss(name, pfad, bereit) {
  await page.goto(`${base}${pfad}`, { waitUntil: 'domcontentloaded' });
  try {
    await page.getByRole('heading', { name: bereit }).first().waitFor({ timeout: 15000 });
  } catch (fehler) {
    await page.screenshot({ path: resolve(ziel, `debug-${name}`), fullPage: true });
    throw fehler;
  }
  await page.waitForTimeout(1200);
  await page.screenshot({ path: resolve(ziel, name), fullPage: true });
  console.log(`screenshot: ${name}`);
}

await schuss('ms9-feinplanung.png', '/planer', 'Planer (SOLL)');
await page.getByRole('button', { name: 'Grobplanung' }).click();
await page.getByText('Netto-Kapazität').first().waitFor({ timeout: 15000 });
await page.screenshot({ path: resolve(ziel, 'ms9-grobplanung.png'), fullPage: true });
console.log('screenshot: ms9-grobplanung.png');

await schuss('ms9-ressourcen.png', '/planer/ressourcen', 'Ressourcen');
await schuss('ms9-meine-termine.png', '/meine-termine', 'Meine Termine');

await browser.close();
