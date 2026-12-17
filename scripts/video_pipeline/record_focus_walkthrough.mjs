#!/usr/bin/env node
/**
 * Playwright 1080p Walkthrough & Focus-Bounding-Box Recorder.
 *
 * Startet einen lokalen statischen Server fuer den Production-Build (`frontend/dist`),
 * mockt alle API-Endpunkte mit realistischen deutschen Demo-Daten, fuehrt die Schritte aus
 * `scenarios_manifest.json` synchron zur TTS-Timeline (`audio_timing.json`) aus, zeichnet
 * ein Live-SVG-Pfeil- & Spotlight-Overlay sowie exakte `locator.boundingBox()`-Koordinaten
 * auf und exportiert `master_1080p.webm` + `timeline.json`.
 */
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { dirname, extname, join, normalize, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { getScenario, REPO_ROOT } from './scenarios_manifest.mjs';

const PIPELINE_DIR = dirname(fileURLToPath(import.meta.url));
const FRONTEND_DIR = resolve(REPO_ROOT, 'timestamps', 'frontend');
const DIST_DIR = resolve(FRONTEND_DIR, 'dist');

const requireFromFrontend = createRequire(resolve(FRONTEND_DIR, 'package.json'));
const { chromium } = requireFromFrontend('@playwright/test');

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.webm': 'video/webm',
  '.glb': 'model/gltf-binary',
  '.woff2': 'font/woff2',
  '.webmanifest': 'application/manifest+json',
};

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i += 1) {
    const token = argv[i];
    if (token.startsWith('--')) {
      const key = token.slice(2);
      const val = argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : 'true';
      args[key] = val;
    }
  }
  return args;
}

function getBerlinTodayIso() {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Europe/Berlin',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date());
  const byType = Object.fromEntries(parts.map((p) => [p.type, p.value]));
  return `${byType.year}-${byType.month}-${byType.day}`;
}

function getWeekDates(anchorIso) {
  const [y, m, d] = anchorIso.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  const isoDow = (dt.getUTCDay() + 6) % 7; // 0 = Mon
  const mon = new Date(dt.getTime() - isoDow * 86_400_000);
  const out = [];
  for (let i = 0; i < 7; i += 1) {
    const cur = new Date(mon.getTime() + i * 86_400_000);
    out.push(cur.toISOString().slice(0, 10));
  }
  return out;
}

function resolvePlaceholders(value, days) {
  if (typeof value !== 'string') return value;
  let result = value;
  for (let i = 0; i < days.length; i += 1) {
    result = result.replaceAll(`__DAY${i}__`, days[i]);
  }
  return result;
}

function startStaticServer(distDir) {
  if (!existsSync(resolve(distDir, 'index.html'))) {
    throw new Error(`Frontend dist/ fehlt unter ${distDir}. Bitte zuerst 'npm run build' ausfuehren.`);
  }
  return new Promise((resolvePromise, reject) => {
    const server = createServer((req, res) => {
      const reqPath = (req.url || '/').split('?')[0];
      const safeRel = normalize(decodeURIComponent(reqPath)).replace(/^(\.\.[/\\])+/, '').replace(/^[/\\]+/, '');
      let target = join(distDir, safeRel || 'index.html');
      if (!existsSync(target) || statSync(target).isDirectory()) {
        target = join(distDir, 'index.html');
      }
      const ext = extname(target).toLowerCase();
      res.writeHead(200, { 'Content-Type': MIME_TYPES[ext] || 'application/octet-stream' });
      res.end(readFileSync(target));
    });
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolvePromise({ server, baseUrl: `http://127.0.0.1:${addr.port}` });
    });
  });
}

function buildInitialMockState(days, role) {
  const user =
    role === 'mitarbeiter'
      ? {
          id: 'ma-1',
          email: 'lukas@timestamps.local',
          vorname: 'Lukas',
          nachname: 'Becker',
          rolle: 'mitarbeiter',
          erfassungsmodus: 'kommen_gehen',
          tenant_id: '22222222-2222-2222-2222-222222222222',
          is_active: true,
          erfasst_eigene_zeit: true,
        }
      : {
          id: '11111111-1111-1111-1111-111111111111',
          email: 'admin@timestamps.local',
          vorname: 'Sabine',
          nachname: 'Mustermann',
          rolle: 'admin',
          tenant_id: '22222222-2222-2222-2222-222222222222',
          is_active: true,
          erfasst_eigene_zeit: false,
        };

  const board = {
    von: days[0],
    bis: days[6],
    feiertage: {},
    zeilen: [
      {
        zeile_id: 'ma-1',
        ressource_typ: 'mitarbeiter',
        mitarbeiter_id: 'ma-1',
        kennzeichen: null,
        kategorie: null,
        soll_stunden: 40,
        plan_stunden: 16,
        name: 'Max Mustermann',
        abteilung: 'Montage',
        kolonne_id: 'kol-1',
        kolonne_name: 'Kolonne Nord',
        qualifikation_id: 'qual-1',
        qualifikation_name: 'Vorarbeiter',
        abwesenheiten: [
          {
            von_datum: days[3],
            bis_datum: days[3],
            typ: 'urlaub',
            typ_label: 'Urlaub',
            genehmigt: true,
          },
        ],
        einsaetze: [
          {
            id: 'ein-1',
            datum: days[0],
            slot: 'tag',
            start_zeit: '07:00:00',
            end_zeit: '15:30:00',
            status: 'bestaetigt',
            notiz: null,
            mitarbeiter_id: 'ma-1',
            ressource_id: null,
            ressource_name: null,
            auftrag_id: 'auf-1',
            kolonne_id: 'kol-1',
            maschine_id: null,
            auftrag_name: 'Kita Sonnenblume',
            maschine_name: null,
          },
        ],
        konflikte: [],
      },
      {
        zeile_id: 'ma-2',
        ressource_typ: 'mitarbeiter',
        mitarbeiter_id: 'ma-2',
        kennzeichen: null,
        kategorie: null,
        soll_stunden: 40,
        plan_stunden: 24,
        name: 'Lena Becker',
        abteilung: 'Montage',
        kolonne_id: 'kol-1',
        kolonne_name: 'Kolonne Nord',
        qualifikation_id: 'qual-2',
        qualifikation_name: 'Gesellin',
        abwesenheiten: [],
        einsaetze: [
          {
            id: 'ein-2',
            datum: days[0],
            slot: 'tag',
            start_zeit: '07:00:00',
            end_zeit: '15:30:00',
            status: 'bestaetigt',
            notiz: null,
            mitarbeiter_id: 'ma-2',
            ressource_id: null,
            ressource_name: null,
            auftrag_id: 'auf-2',
            kolonne_id: 'kol-1',
            maschine_id: null,
            auftrag_name: 'Wohnpark Lindenallee',
            maschine_name: null,
          },
        ],
        konflikte: [],
      },
      {
        zeile_id: 'ma-3',
        ressource_typ: 'mitarbeiter',
        mitarbeiter_id: 'ma-3',
        kennzeichen: null,
        kategorie: null,
        soll_stunden: 40,
        plan_stunden: 16,
        name: 'Tobias Richter',
        abteilung: 'Tiefbau',
        kolonne_id: null,
        kolonne_name: null,
        qualifikation_id: 'qual-2',
        qualifikation_name: 'Facharbeiter',
        abwesenheiten: [
          {
            von_datum: days[4],
            bis_datum: days[4],
            typ: 'krank',
            typ_label: 'Krankheit',
            genehmigt: true,
          },
        ],
        einsaetze: [],
        konflikte: [],
      },
    ],
    ressourcen_zeilen: [
      {
        zeile_id: 'veh-1',
        ressource_typ: 'fahrzeug',
        mitarbeiter_id: null,
        kennzeichen: 'B-ZR 204',
        kategorie: 'Kastenwagen',
        name: 'Sprinter Nord',
        abteilung: null,
        kolonne_id: null,
        kolonne_name: null,
        qualifikation_id: null,
        qualifikation_name: null,
        abwesenheiten: [],
        einsaetze: [],
        konflikte: [],
      },
      {
        zeile_id: 'mac-1',
        ressource_typ: 'maschine',
        mitarbeiter_id: null,
        kennzeichen: 'INV-4471',
        kategorie: 'Erdbewegung',
        name: 'Minibagger KX-08',
        abteilung: null,
        kolonne_id: null,
        kolonne_name: null,
        qualifikation_id: null,
        qualifikation_name: null,
        abwesenheiten: [],
        einsaetze: [],
        konflikte: [],
      },
    ],
    auftrags_dock: [
      {
        id: 'auf-1',
        nummer: 'A-2026-01',
        name: 'Kita Sonnenblume',
        kunde: 'Stadtbau GmbH',
        ort: 'Musterstadt',
        status: 'aktiv',
        intern: false,
        start_datum: days[0],
        ende_datum: days[6],
        soll_stunden: 120,
        ist_stunden: 42,
        plan_stunden: 24,
        rest_stunden: 54,
        qualifikationen: ['Vorarbeiter'],
        geraete: ['Minibagger KX-08'],
        mitarbeiter_zaehler: 2,
      },
      {
        id: 'auf-2',
        nummer: 'A-2026-02',
        name: 'Wohnpark Lindenallee',
        kunde: 'Wohnbau AG',
        ort: 'Neustadt',
        status: 'aktiv',
        intern: false,
        start_datum: days[0],
        ende_datum: days[6],
        soll_stunden: 160,
        ist_stunden: 64,
        plan_stunden: 40,
        rest_stunden: 56,
        qualifikationen: ['Gesellin'],
        geraete: [],
        mitarbeiter_zaehler: 3,
      },
      {
        id: 'auf-3',
        nummer: 'A-2026-03',
        name: 'Rathaus-Sanierung',
        kunde: 'Gemeinde',
        ort: 'Altdorf',
        status: 'aktiv',
        intern: false,
        start_datum: days[0],
        ende_datum: days[6],
        soll_stunden: 90,
        ist_stunden: 16,
        plan_stunden: 16,
        rest_stunden: 58,
        qualifikationen: [],
        geraete: [],
        mitarbeiter_zaehler: 1,
      },
    ],
    optionen: {
      abteilungen: ['Montage', 'Tiefbau'],
      kolonnen: [{ id: 'kol-1', name: 'Kolonne Nord', mitglieder_zaehler: 2 }],
      auftraege: [
        { id: 'auf-1', name: 'Kita Sonnenblume', nummer: 'A-2026-01', status: 'aktiv' },
        { id: 'auf-2', name: 'Wohnpark Lindenallee', nummer: 'A-2026-02', status: 'aktiv' },
        { id: 'auf-3', name: 'Rathaus-Sanierung', nummer: 'A-2026-03', status: 'aktiv' },
      ],
      maschinen: [{ id: 'mac-1', name: 'Minibagger KX-08' }],
      qualifikationen: [
        { id: 'qual-1', name: 'Vorarbeiter' },
        { id: 'qual-2', name: 'Gesellin' },
      ],
    },
  };

  return { user, board, stampStatus: 'checked_out', nextId: 100 };
}

function datesInRange(von, bis, weekdays) {
  const out = [];
  const [y1, m1, d1] = von.split('-').map(Number);
  const [y2, m2, d2] = bis.split('-').map(Number);
  let cur = Date.UTC(y1, m1 - 1, d1);
  const end = Date.UTC(y2, m2 - 1, d2);
  while (cur <= end) {
    const dt = new Date(cur);
    const iso = dt.toISOString().slice(0, 10);
    const wd = (dt.getUTCDay() + 6) % 7;
    if (!Array.isArray(weekdays) || weekdays.length === 0 || weekdays.includes(wd)) {
      out.push(iso);
    }
    cur += 86_400_000;
  }
  return out;
}

async function setupMockApi(page, state, days) {
  await page.addInitScript((user) => {
    localStorage.setItem('timestamps_access_token', 'video-walkthrough-token');
    localStorage.setItem('timestamps_refresh_token', 'video-walkthrough-refresh');
    localStorage.setItem('timestamps.planer.mobil_hinweis_aus', '1');
    localStorage.setItem('timestamps.planer.leitfaden', 'zu');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
    );
  }, state.user);

  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({}) })
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(state.user) })
  );
  await page.route('**/api/v1/auth/demo-status', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ demo_mode: false }),
    })
  );
  await page.route('**/api/v1/branding', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ theme_preset: 'buero_smaragd', preset: 'buero_smaragd', ui_variant: 'saas_modern' }),
    })
  );
  await page.route('**/api/v1/branchen/einstellungen', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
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
        preset_gewaehlt_am: '2026-12-01T00:00:00Z',
      }),
    })
  );
  await page.route('**/api/v1/hinweise/zaehler*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ offen: 0, anzahl: 0 }) })
  );
  await page.route('**/api/v1/hinweise*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/notifications/live-alerts*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/gps/policy*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ gps_modus: 'optional' }) })
  );
  await page.route('**/api/v1/zeiterfassung/server-zeit', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        utc_iso: `${days[0]}T09:00:00Z`,
        berlin_iso: `${days[0]}T10:00:00+01:00`,
        quelle: 'system_ntp',
      }),
    })
  );
  await page.route('**/api/v1/zeiterfassung/meine-zeit-status*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        status: state.stampStatus,
        ruhezeit_aktiv: false,
        offener_vortag_am: null,
      }),
    })
  );
  await page.route('**/api/v1/zeiterfassung/history*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/zeiterfassung/stamp*', async (route) => {
    const body = route.request().postDataJSON?.() || {};
    if (body.typ === 'kommen') state.stampStatus = 'checked_in';
    else if (body.typ === 'pause_start') state.stampStatus = 'on_break';
    else if (body.typ === 'pause_ende') state.stampStatus = 'checked_in';
    else if (body.typ === 'gehen') state.stampStatus = 'checked_out';
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ id: `st-${++state.nextId}`, typ: body.typ || 'kommen', zeit: new Date().toISOString() }),
    });
  });

  await page.route('**/api/v1/planungstafel/board*', (route) => {
    const url = new URL(route.request().url());
    const von = url.searchParams.get('von') || state.board.von;
    const bis = url.searchParams.get('bis') || state.board.bis;
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ ...state.board, von, bis }),
    });
  });

  await page.route('**/api/v1/planungstafel/zuweisung', async (route) => {
    const payload = route.request().postDataJSON?.() || {};
    const tage = datesInRange(payload.von || days[0], payload.bis || days[0], payload.wochentage || []);
    const auftrag = state.board.auftrags_dock.find((a) => a.id === payload.auftrag_id);
    let erstellt = 0;

    for (const ziel of payload.ziele || []) {
      const targetRows = [];
      if (ziel.mitarbeiter_id) {
        const row = state.board.zeilen.find((z) => z.mitarbeiter_id === ziel.mitarbeiter_id);
        if (row) targetRows.push(row);
      } else if (ziel.kolonne_id) {
        targetRows.push(...state.board.zeilen.filter((z) => z.kolonne_id === ziel.kolonne_id));
      } else if (ziel.ressource_id) {
        const row = state.board.ressourcen_zeilen.find((z) => z.zeile_id === ziel.ressource_id);
        if (row) targetRows.push(row);
      }
      for (const row of targetRows) {
        for (const datum of tage) {
          const id = `ein-${++state.nextId}`;
          row.einsaetze.push({
            id,
            datum,
            slot: payload.slot || 'tag',
            start_zeit: '07:00:00',
            end_zeit: '15:30:00',
            status: 'bestaetigt',
            notiz: payload.notiz || null,
            mitarbeiter_id: row.mitarbeiter_id,
            ressource_id: row.mitarbeiter_id ? null : row.zeile_id,
            ressource_name: row.mitarbeiter_id ? null : row.name,
            auftrag_id: payload.auftrag_id || null,
            kolonne_id: row.kolonne_id,
            maschine_id: null,
            auftrag_name: auftrag?.name || 'Auftrag',
            maschine_name: null,
          });
          erstellt += 1;
        }
      }
    }

    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ erstellt, uebersprungen: [], konflikte: [] }),
    });
  });

  await page.route('**/api/v1/planungstafel/einsaetze/bestaetigen', async (route) => {
    const payload = route.request().postDataJSON?.() || {};
    const ids = new Set(payload.ids || []);
    let count = 0;
    for (const row of [...state.board.zeilen, ...state.board.ressourcen_zeilen]) {
      for (const e of row.einsaetze) {
        if (ids.has(e.id) && e.status === 'geplant') {
          e.status = 'bestaetigt';
          count += 1;
        }
      }
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ bestaetigt: count }),
    });
  });

  await page.route('**/api/v1/planungstafel/ansichten*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/planung/ressourcen*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/planung/qualifikationen*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/branding', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ theme_preset: 'buero_smaragd', brand_accent_hex: null, brand_name_override: null, ui_variant: 'saas_modern' }) })
  );
  await page.route('**/api/v1/settings/branding', (route) => {
    if (route.request().method() === 'PUT') {
      const body = route.request().postDataJSON?.() || {};
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          theme_preset: body.theme_preset || 'buero_smaragd',
          brand_accent_hex: body.brand_accent_hex || null,
          brand_name_override: body.brand_name_override || null,
          ui_variant: body.ui_variant || 'saas_modern',
          effective_accent_hex: '#047857',
          effective_brand_name: 'TimeStamps',
          contrast_on_white: 5.48,
          presets: [],
          variants: [],
        }),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        theme_preset: 'buero_smaragd',
        brand_accent_hex: null,
        brand_name_override: null,
        ui_variant: 'saas_modern',
        effective_accent_hex: '#047857',
        effective_brand_name: 'TimeStamps',
        contrast_on_white: 5.48,
        presets: [],
        variants: [],
      }),
    });
  });
  await page.route('**/api/v1/settings/mail', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ quelle: 'mandant', smtp_host: 'mail.firma.de', smtp_port: 587, smtp_user: 'noreply@firma.de', smtp_from: 'noreply@firma.de', smtp_security: 'starttls', passwort_gesetzt: true, updated_at: null, unverschluesselt_erlaubt: false }) })
  );
  await page.route('**/api/v1/settings/mindestlohn', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ mindestlohn_eur: '13.90', wirksam_eur: '13.90', quelle: 'mandant' }) })
  );
  await page.route('**/api/v1/settings/horizont', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ horizont_tage: 28, sichtbarkeits_horizont_tage: 28, kolonne_id: null }) })
  );
  await page.route('**/api/v1/settings/mfa-policy', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ mfa_pflicht_aktiv: false, mfa_pflicht_alle_rollen: false, mfa_pflicht_rollen: [] }) })
  );
  await page.route('**/api/v1/auth/mfa/status', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ enabled: true, pflicht: false, pflicht_rollen: [] }) })
  );
  await page.route('**/api/v1/auth/passkeys', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/settings/aussendienst', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ aussendienst_pro_aktiv: true, presets: [] }) })
  );
  await page.route('**/api/v1/settings/gps', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ gps_addon_aktiv: true, gps_modus: 'optional', gps_default_radius_green_m: 100, gps_default_radius_yellow_m: 300, gps_max_accuracy_m: 150, gps_retention_days: 90, gps_sichtbar_admin: true, gps_sichtbar_zentral_hr: true, gps_sichtbar_abteilungsleiter: true, gps_sichtbar_mitarbeiter_eigene: true }) })
  );
  await page.route('**/api/v1/settings/arbzg', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ arbzg_zeitzone: 'Europe/Berlin' }) })
  );
  await page.route('**/api/v1/settings/clock-drift', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ clock_drift_warn_sec: 120, clock_drift_block_sec: 600 }) })
  );
  await page.route('**/api/v1/settings/zeitquelle', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ zeitquelle_modus: 'system', ntp_hosts: ['pool.ntp.org'] }) })
  );
  await page.route('**/api/v1/vma/aktualitaet*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'bestaetigt', bezugsdatum: days[0], bezugsjahr: 2026, bestaetigt: true, geladen: true, veraltet: false, warnung: '', hinweis: 'BMF-Stand 2026 bestätigt', stand_jahr: 2026, bmf_schreiben_datum: '2025-12-05', stand_datum: '2026-01-01', gueltig_ab: '2026-01-01', quelle_url: null, quelle_hinweis: 'Standard', quelle_typ: 'fixture', kennung: '2026-01', pruefsumme: 'abc123', bestaetigt_am: '2026-01-02T10:00:00Z', bestaetigt_von: 'Admin', jahre: [], abschnitte: [], fallback: false }) })
  );
  await page.route('**/api/v1/aussendienst/vma-pauschalen*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ bmf_aktualitaet: { status: 'bestaetigt', bezugsdatum: days[0], bezugsjahr: 2026, bestaetigt: true, geladen: true, veraltet: false, warnung: '', hinweis: 'BMF-Stand 2026 bestätigt', stand_jahr: 2026, bmf_schreiben_datum: '2025-12-05', stand_datum: '2026-01-01', gueltig_ab: '2026-01-01', quelle_url: null, quelle_hinweis: 'Standard', quelle_typ: 'fixture', kennung: '2026-01', pruefsumme: 'abc123', bestaetigt_am: '2026-01-02T10:00:00Z', bestaetigt_von: 'Admin', jahre: [], abschnitte: [], fallback: false }, version: { kennung: '2026-01', gueltig_ab: '2026-01-01', stand_datum: '2026-01-01', quelle_hinweis: 'Standard', quelle_url: null, quelle_typ: 'fixture', pruefsumme: 'abc123', importiert_am: null, ist_standard: true }, pauschalen: [], versionen: [], bestaetigungen: [], quelle_konfiguriert: false }) })
  );
  await page.route('**/api/v1/schichtplan/plan*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        von: days[0],
        bis: days[6],
        beginntag_prinzip: 'montag',
        status: 'ok',
        blocker: [],
        definitionen: [
          { id: 'sd-1', code: 'F', name: 'Frühschicht', schichtart: 'frueh', start_zeit: '06:00', ende_zeit: '14:30', uebergabe_min: 10, kurzpausen_bezahlt_min: 0, kurzpausen_unbezahlt_min: 30, mindestbesetzung: 2, pflicht_qualifikation: null, ist_wechselschicht: true, ist_aktiv: true },
          { id: 'sd-2', code: 'S', name: 'Spätschicht', schichtart: 'spaet', start_zeit: '14:00', ende_zeit: '22:30', uebergabe_min: 10, kurzpausen_bezahlt_min: 0, kurzpausen_unbezahlt_min: 30, mindestbesetzung: 2, pflicht_qualifikation: null, ist_wechselschicht: true, ist_aktiv: true },
        ],
        zuordnungen: [],
        tage: days.map((d) => ({ datum: d, zellen: [{ datum: d, gruppe: 'Kolonne Nord', code: 'F', quelle: 'zyklus' }, { datum: d, gruppe: 'Kolonne Süd', code: 'S', quelle: 'zyklus' }] })),
      }),
    })
  );
  await page.route('**/api/v1/schichtplan/definitionen*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/schichtplan/zyklen*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/schichtplan/gruppen*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/mitarbeiter*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        { id: 'ma-1', name: 'Max Mustermann', personalnummer: '1001', kolonne_id: 'kol-1', rolle: 'mitarbeiter', is_active: true },
        { id: 'ma-2', name: 'Lena Becker', personalnummer: '1002', kolonne_id: 'kol-1', rolle: 'mitarbeiter', is_active: true },
      ]),
    })
  );
  await page.route('**/api/v1/analytics/uebersicht*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        zeitraum: { typ: 'monat', label: 'Dezember 2026', von: days[0], bis: days[6] },
        summen: { ist_stunden: 112.5, soll_stunden: 120, saldo_stunden: -7.5, mitarbeiter_anzahl: 2 },
        mitarbeiter: [],
      }),
    })
  );
  await page.route('**/api/v1/analytics/zeitkarte*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        zeitraum: { typ: 'monat', label: 'Dezember 2026', von: days[0], bis: days[6] },
        mitarbeiter: { user_id: 'ma-1', name: 'Max Mustermann', personalnummer: '1001' },
        auswaehlbare_mitarbeiter: [{ user_id: 'ma-1', name: 'Max Mustermann', personalnummer: '1001' }],
        zusammenfassung: { soll_stunden: 40, ist_stunden: 38.5, saldo_stunden: -1.5, pause_minuten: 150, urlaub_tage: 0, krank_tage: 0 },
        tage: [],
      }),
    })
  );
  await page.route('**/api/v1/analytics/arbeitsnachweis*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        zeitraum: { von: days[0], bis: days[6] },
        auftraege: [],
        efzg_hinweise: [],
        summe: {
          mitarbeiter: 2,
          soll_stunden: 120,
          ist_stunden: 112.5,
          saldo_stunden: -7.5,
          krank_stunden: 0,
          arbzg_verstoesse: 0,
        },
      }),
    })
  );
  await page.route('**/api/v1/analytics/leistungsnachweis*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        zeitraum: { von: days[0], bis: days[6] },
        bereich: 'laufend',
        modus: 'detail',
        finanzen_sichtbar: true,
        bmf_aktualitaet: {
          status: 'bestaetigt',
          bezugsdatum: days[0],
          bezugsjahr: 2026,
          bestaetigt: true,
          geladen: true,
          veraltet: false,
          warnung: '',
          hinweis: 'BMF-Stand 2026 bestätigt',
          stand_jahr: 2026,
          bmf_schreiben_datum: '2025-12-01',
          stand_datum: '2026-01-01',
          gueltig_ab: '2026-01-01',
          quelle_url: null,
          quelle_hinweis: null,
          quelle_typ: 'fixture',
          kennung: 'bmf-2026',
          pruefsumme: 'ok',
          bestaetigt_am: '2026-01-15T10:00:00Z',
          bestaetigt_von: 'Sabine Mustermann',
          jahre: [{ status: 'bestaetigt', bezugsdatum: days[0], bezugsjahr: 2026, bestaetigt: true, geladen: true, veraltet: false, warnung: '', hinweis: 'BMF-Stand 2026 bestätigt', stand_jahr: 2026, bmf_schreiben_datum: '2025-12-01', stand_datum: '2026-01-01', gueltig_ab: '2026-01-01', quelle_url: null, quelle_hinweis: null, quelle_typ: 'fixture', kennung: 'bmf-2026', pruefsumme: 'ok', bestaetigt_am: '2026-01-15T10:00:00Z', bestaetigt_von: 'Sabine Mustermann' }],
          abschnitte: [],
          fallback: false,
        },
        auswaehlbare_mitarbeiter: [{ user_id: 'ma-1', name: 'Max Mustermann', personalnummer: '1001' }],
        auftraege: [
          {
            auftrag_id: 'auf-1',
            nummer: 'A-2026-01',
            name: 'Kita Sonnenblume',
            kunde: 'Stadt Musterstadt',
            status: 'aktiv',
            typ: 'bauprojekt',
            kolonne_name: 'Kolonne Nord',
            budget_stunden: 120,
            ist_stunden: 68.5,
            produktiv_stunden: 62.0,
            unproduktiv_stunden: 6.5,
            produktivitaet_prozent: 90.5,
            rest_stunden: 51.5,
            auslastung_prozent: 57,
            soll_ist_status: 'im_plan',
            buchungen_anzahl: 14,
            regieberichte_gesamt: 3,
            regieberichte_signiert: 2,
            vma_eur: 140,
            uebernachtungen: 0,
            uebernachtung_eur: 0,
            kilometer: 180,
            leistungen: [{ bezeichnung: 'Rohbau / Schalung', ist_stunden: 62.0, produktiv_stunden: 62.0, buchungen: 12 }],
            mitarbeiter: [{ name: 'Max Mustermann', ist_stunden: 40.0, buchungen: 8 }],
          },
          {
            auftrag_id: 'auf-2',
            nummer: 'A-2026-02',
            name: 'Wohnpark Lindenallee',
            kunde: 'Bauherr GmbH',
            status: 'aktiv',
            typ: 'bauprojekt',
            kolonne_name: 'Kolonne Süd',
            budget_stunden: 90,
            ist_stunden: 44.0,
            produktiv_stunden: 40.5,
            unproduktiv_stunden: 3.5,
            produktivitaet_prozent: 92.0,
            rest_stunden: 46.0,
            auslastung_prozent: 49,
            soll_ist_status: 'im_plan',
            buchungen_anzahl: 9,
            regieberichte_gesamt: 2,
            regieberichte_signiert: 2,
            vma_eur: 56,
            uebernachtungen: 0,
            uebernachtung_eur: 0,
            kilometer: 95,
            leistungen: [{ bezeichnung: 'Dachstuhl & Abdichtung', ist_stunden: 40.5, produktiv_stunden: 40.5, buchungen: 8 }],
            mitarbeiter: [{ name: 'Lena Becker', ist_stunden: 44.0, buchungen: 9 }],
          },
        ],
        summe: {
          auftraege: 2,
          budget_stunden: 210,
          ist_stunden: 112.5,
          produktiv_stunden: 102.5,
          unproduktiv_stunden: 10.0,
          produktivitaet_prozent: 91.1,
          vma_eur: 196,
          uebernachtung_eur: 0,
          lohnkosten_eur: null,
        },
      }),
    })
  );
  await page.route('**/api/v1/analytics/leistungsnachweis/mitarbeiter*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        zeitraum: { von: days[0], bis: days[6] },
        auswaehlbare_mitarbeiter: [{ user_id: 'ma-1', name: 'Max Mustermann', personalnummer: '1001' }],
        mitarbeiter: [],
      }),
    })
  );
  await page.route('**/api/v1/monatsabschluesse/uebersicht*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        { user_id: 'ma-1', name: 'Max Mustermann', stufe: 'vorgesetzt', festgeschrieben: false, arbzg_bestaetigt: true },
        { user_id: 'ma-2', name: 'Lena Becker', stufe: 'lohn', festgeschrieben: true, arbzg_bestaetigt: true },
      ]),
    })
  );
  await page.route('**/api/v1/monatsabschluesse/periode-cockpit*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        jahr: 2026,
        monat: 12,
        festgehalt_schutz_anzahl: 0,
        retro_deltas: [],
        zeilen: [
          { user_id: 'ma-1', name: 'Max Mustermann', personalnummer: '1001', stufe: 'vorgesetzt', periode_status: 'REVIEW_LOCKED', ist_festgehalt: false, employment_type: 'vollzeit', arbzg_bestaetigt: true, r8_blocker_count: 0, r8_blocker_codes: [] },
          { user_id: 'ma-2', name: 'Lena Becker', personalnummer: '1002', stufe: 'lohn', periode_status: 'CLOSED_GOBD', ist_festgehalt: false, employment_type: 'vollzeit', arbzg_bestaetigt: true, r8_blocker_count: 0, r8_blocker_codes: [] },
        ],
      }),
    })
  );
  await page.route('**/api/v1/teams*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/kolonnen*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/help/scenarios*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/help/scenarios/*', (route) =>
    route.fulfill({ status: 404, contentType: 'application/json', body: JSON.stringify({ detail: 'offline_fallback' }) })
  );
}

/**
 * Injiziert das nicht-blockierende Live-Overlay fuer:
 * 1) 16x16 Sync-Beacon oben links (#FF00FF vor t=0, entfernt exakt bei t=0)
 * 2) Spotlight-Ring + animierten SVG-Pfeil (innerhalb des 720p-Kamerafensters)
 * 3) Gleitenden Mauszeiger + Klick-Ripple
 */
const REGIE_OVERLAY_SCRIPT = `(() => {
  const init = () => {
    if (document.getElementById('zr-regie-root')) return;
    const root = document.createElement('div');
    root.id = 'zr-regie-root';
    root.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:2147483640;';
    document.documentElement.appendChild(root);

    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.id = 'zr-regie-svg';
    svg.setAttribute('width', String(window.innerWidth));
    svg.setAttribute('height', String(window.innerHeight));
    svg.setAttribute('viewBox', '0 0 ' + window.innerWidth + ' ' + window.innerHeight);
    svg.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:2147483641;';
    root.appendChild(svg);

    const ring = document.createElement('div');
    ring.id = 'zr-regie-ring';
    ring.style.cssText = 'position:fixed;display:none;border:3px solid #EA580C;border-radius:12px;box-shadow:0 0 0 4px rgba(234,88,12,0.34),0 10px 28px rgba(0,0,0,0.22);pointer-events:none;z-index:2147483642;transition:all 0.22s ease;';
    root.appendChild(ring);

    const cursor = document.createElement('div');
    cursor.id = 'zr-regie-cursor';
    cursor.style.cssText = 'position:fixed;left:0;top:0;width:28px;height:28px;z-index:2147483646;pointer-events:none;transform:translate(-120px,-120px);filter:drop-shadow(0 2px 3px rgba(0,0,0,.55));';
    cursor.innerHTML = '<svg viewBox="0 0 24 24" width="28" height="28"><path d="M4 2l16 9.5-7.2 1.6L9 21z" fill="#111827" stroke="#ffffff" stroke-width="1.8" stroke-linejoin="round"/></svg>';
    root.appendChild(cursor);

    const style = document.createElement('style');
    style.textContent = '@keyframes zr-regie-ripple{from{transform:scale(.45);opacity:1}to{transform:scale(1.65);opacity:0}}';
    document.head.appendChild(style);

    window.addEventListener('mousemove', (e) => {
      cursor.style.transform = 'translate(' + (e.clientX - 3) + 'px,' + (e.clientY - 2) + 'px)';
    }, true);
    window.addEventListener('mousedown', (e) => {
      const ripple = document.createElement('div');
      ripple.style.cssText = 'position:fixed;left:' + (e.clientX - 24) + 'px;top:' + (e.clientY - 24) + 'px;width:48px;height:48px;border-radius:50%;border:3px solid #EA580C;z-index:2147483645;pointer-events:none;animation:zr-regie-ripple .48s ease-out forwards;';
      root.appendChild(ripple);
      setTimeout(() => ripple.remove(), 500);
    }, true);

    window.__zrRegieShowBeacon = () => {
      if (document.getElementById('zr-sync-beacon')) return;
      const b = document.createElement('div');
      b.id = 'zr-sync-beacon';
      b.style.cssText = 'position:fixed;left:0;top:0;width:24px;height:24px;background:#ff00ff;z-index:2147483647;pointer-events:none;';
      root.appendChild(b);
    };

    window.__zrRegieClearBeacon = () => {
      const el = document.getElementById('zr-sync-beacon');
      if (el) el.remove();
    };

    window.__zrRegieSetFocus = (payload) => {
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      svg.setAttribute('width', String(vw));
      svg.setAttribute('height', String(vh));
      svg.setAttribute('viewBox', '0 0 ' + vw + ' ' + vh);
      if (!payload || !payload.spot) {
        ring.style.display = 'none';
        svg.innerHTML = '';
        return;
      }
      const s = payload.spot;
      const rx = Math.max(4, s.x - 6);
      const ry = Math.max(4, s.y - 6);
      const rw = s.width + 12;
      const rh = s.height + 12;
      ring.style.display = 'block';
      ring.style.left = rx + 'px';
      ring.style.top = ry + 'px';
      ring.style.width = rw + 'px';
      ring.style.height = rh + 'px';

      const a = payload.arrow;
      const arrowMarkup = a
        ? '<defs>'
          + '<marker id="zr-regie-arrow-head" viewBox="0 0 12 12" refX="10" refY="6" markerWidth="10" markerHeight="10" orient="auto">'
          + '<path d="M 0 1 L 11.5 6 L 0 11 z" fill="#EA580C" stroke="#FFFFFF" stroke-width="0.9"/>'
          + '</marker>'
          + '</defs>'
          + '<path d="' + a.pathD + '" fill="none" stroke="rgba(255,255,255,0.95)" stroke-width="8" stroke-linecap="round"/>'
          + '<path d="' + a.pathD + '" fill="none" stroke="#EA580C" stroke-width="4.5" stroke-linecap="round" marker-end="url(#zr-regie-arrow-head)"/>'
          + '<circle cx="' + a.startX + '" cy="' + a.startY + '" r="6" fill="#EA580C" stroke="#FFFFFF" stroke-width="2.5"/>'
        : '';

      svg.innerHTML =
        '<defs><mask id="zr-spot-mask">'
        + '<rect x="0" y="0" width="' + vw + '" height="' + vh + '" fill="white"/>'
        + '<rect x="' + rx + '" y="' + ry + '" width="' + rw + '" height="' + rh + '" rx="12" fill="black"/>'
        + '</mask></defs>'
        + '<rect x="0" y="0" width="' + vw + '" height="' + vh + '" fill="rgba(15,23,42,0.34)" mask="url(#zr-spot-mask)"/>'
        + arrowMarkup;
    };
  };
  if (document.readyState === 'loading') window.addEventListener('DOMContentLoaded', init);
  else init();
})();`;

const VALID_16_9_WIDTHS = [896, 960, 1024, 1152, 1280, 1408, 1536, 1664, 1792, 1920];

function computeCameraCrop(bbox, scopeBox, arrowBox, step, masterW = 1920, masterH = 1080) {
  const padX = step.padX ?? 160;
  const padY = step.padY ?? 110;
  const minW = step.minCropWidth ?? 900;

  // Vereinige primaeres Ziel und Pfeilziel, damit der SVG-Pfeil nie abgeschnitten wird
  const minX = arrowBox ? Math.min(bbox.x, arrowBox.x) : bbox.x;
  const minY = arrowBox ? Math.min(bbox.y, arrowBox.y) : bbox.y;
  const maxX = arrowBox ? Math.max(bbox.x + bbox.width, arrowBox.x + arrowBox.width) : bbox.x + bbox.width;
  const maxY = arrowBox ? Math.max(bbox.y + bbox.height, arrowBox.y + arrowBox.height) : bbox.y + bbox.height;
  const focus = { x: minX, y: minY, width: maxX - minX, height: maxY - minY };
  const needW = Math.max(minW, focus.width + padX * 2);
  const needH = Math.max(Math.round((minW * 9) / 16), focus.height + padY * 2);

  let cropW = VALID_16_9_WIDTHS.find((w) => w >= needW && Math.round((w * 9) / 16) >= needH) ?? 1920;
  let cropH = Math.round((cropW * 9) / 16);

  // Wenn das Kontext-Element moderat groesser ist (z. B. Dialog oder Leiste), beziehe es ein
  if (scopeBox && scopeBox.width <= cropW * 1.15 && scopeBox.height <= cropH * 1.15) {
    const scopeW = scopeBox.width + 80;
    const scopeH = scopeBox.height + 80;
    const expandedW = VALID_16_9_WIDTHS.find((w) => w >= scopeW && Math.round((w * 9) / 16) >= scopeH);
    if (expandedW && expandedW <= 1664) {
      cropW = Math.max(cropW, expandedW);
      cropH = Math.round((cropW * 9) / 16);
    }
  }

  const cx = focus.x + focus.width / 2;
  const cy = focus.y + focus.height / 2;
  const cropX = Math.round(Math.max(0, Math.min(masterW - cropW, cx - cropW / 2)));
  const cropY = Math.round(Math.max(0, Math.min(masterH - cropH, cy - cropH / 2)));
  return { x: cropX, y: cropY, w: cropW, h: cropH };
}

function computeSvgArrow(targetBox, cropRect, placement = 'bottom') {
  const tx = targetBox.x + targetBox.width / 2;
  const ty = targetBox.y + targetBox.height / 2;
  const margin = 16;

  // Waehle eine Pfeilrichtung, deren Startpunkt garantiert sichtbar im Crop-Fenster liegt
  const candidates = {
    bottom: {
      sx: tx + 55,
      sy: targetBox.y + targetBox.height + 84,
      ex: tx + 8,
      ey: targetBox.y + targetBox.height + 10,
      cx: tx + 42,
      cy: targetBox.y + targetBox.height + 52,
    },
    top: {
      sx: tx - 55,
      sy: targetBox.y - 84,
      ex: tx - 8,
      ey: targetBox.y - 10,
      cx: tx - 42,
      cy: targetBox.y - 52,
    },
    right: {
      sx: targetBox.x + targetBox.width + 92,
      sy: ty + 38,
      ex: targetBox.x + targetBox.width + 10,
      ey: ty + 6,
      cx: targetBox.x + targetBox.width + 58,
      cy: ty + 30,
    },
    left: {
      sx: targetBox.x - 92,
      sy: ty + 38,
      ex: targetBox.x - 10,
      ey: ty + 6,
      cx: targetBox.x - 58,
      cy: ty + 30,
    },
  };

  const order = [placement, 'bottom', 'top', 'right', 'left'].filter(
    (v, i, arr) => v in candidates && arr.indexOf(v) === i
  );

  for (const dir of order) {
    const c = candidates[dir];
    if (
      c.sx >= cropRect.x + margin &&
      c.sx <= cropRect.x + cropRect.w - margin &&
      c.sy >= cropRect.y + margin &&
      c.sy <= cropRect.y + cropRect.h - margin
    ) {
      return {
        placement: dir,
        startX: Math.round(c.sx),
        startY: Math.round(c.sy),
        endX: Math.round(c.ex),
        endY: Math.round(c.ey),
        pathD: `M ${Math.round(c.sx)} ${Math.round(c.sy)} Q ${Math.round(c.cx)} ${Math.round(c.cy)} ${Math.round(c.ex)} ${Math.round(c.ey)}`,
      };
    }
  }

  // Fallback: geklemmt innerhalb des Crop-Fensters
  const c = candidates.bottom;
  const sx = Math.round(Math.max(cropRect.x + margin, Math.min(cropRect.x + cropRect.w - margin, c.sx)));
  const sy = Math.round(Math.max(cropRect.y + margin, Math.min(cropRect.y + cropRect.h - margin, c.sy)));
  return {
    placement: 'clamped',
    startX: sx,
    startY: sy,
    endX: Math.round(c.ex),
    endY: Math.round(c.ey),
    pathD: `M ${sx} ${sy} Q ${Math.round((sx + c.ex) / 2)} ${Math.round((sy + c.ey) / 2)} ${Math.round(c.ex)} ${Math.round(c.ey)}`,
  };
}

async function runAction(page, action, days, cursorState) {
  const selector = resolvePlaceholders(action.selector, days);
  const waitMs = action.waitMs ?? 250;
  const locator = page.locator(selector).first();
  await locator.waitFor({ state: 'visible', timeout: 12_000 });
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  if (box) {
    const dest = { x: box.x + box.width / 2, y: box.y + box.height / 2 };
    await page.mouse.move(dest.x, dest.y, { steps: 10 });
    cursorState.x = dest.x;
    cursorState.y = dest.y;
  }

  if (action.type === 'click') {
    await locator.click();
  } else if (action.type === 'fill') {
    const value = resolvePlaceholders(action.value ?? '', days);
    await locator.click();
    await locator.fill(value);
  } else if (action.type === 'select') {
    const value = resolvePlaceholders(action.value ?? '', days);
    await locator.selectOption(value);
  }
  await page.waitForTimeout(waitMs);
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const scenarioId = args.scenario;
  const timingPath = args['timing-json'];
  const outDir = resolve(args['out-dir'] || '.');

  if (!scenarioId || !timingPath) {
    console.error('Nutzung: node record_focus_walkthrough.mjs --scenario <id> --timing-json <audio_timing.json> --out-dir <dir>');
    process.exit(2);
  }

  mkdirSync(outDir, { recursive: true });
  const scenario = getScenario(scenarioId);
  const audioTiming = JSON.parse(readFileSync(resolve(timingPath), 'utf8'));
  const totalDurationSec = Number(audioTiming.totalDurationSec);

  const anchorIso = getBerlinTodayIso();
  const days = getWeekDates(anchorIso);
  const mockState = buildInitialMockState(days, scenario.role || 'admin');

  const { server, baseUrl } = await startStaticServer(DIST_DIR);
  const videoTmpDir = resolve(outDir, '_pw_raw');
  mkdirSync(videoTmpDir, { recursive: true });

  const pageErrors = [];
  const cursorState = { x: 960, y: 540 };
  const recordedSteps = [];

  try {
    const browser = await chromium.launch({ headless: true });
    const context = await browser.newContext({
      viewport: { width: 1920, height: 1080 },
      deviceScaleFactor: 1,
      locale: 'de-DE',
      timezoneId: 'Europe/Berlin',
      serviceWorkers: 'block',
      recordVideo: { dir: videoTmpDir, size: { width: 1920, height: 1080 } },
    });
    await context.addInitScript(REGIE_OVERLAY_SCRIPT);
    const page = await context.newPage();
    page.on('pageerror', (err) => pageErrors.push(String(err)));

    await setupMockApi(page, mockState, days);
    await page.goto(`${baseUrl}${scenario.route}`, { waitUntil: 'domcontentloaded' });
    if (scenario.route.startsWith('/planer')) {
      await page.getByTestId('planer-ressourcentyp').waitFor({ timeout: 20_000 });
      await page.getByTestId(/^planer-spur-/).first().waitFor({ timeout: 20_000 });
    }
    // Nach vollstaendigem Seitenaufbau Sync-Beacon stabil einblenden, halten, dann bei t=0 loeschen
    await page.evaluate(() => window.__zrRegieShowBeacon?.());
    await page.waitForTimeout(700);
    await page.evaluate(() => window.__zrRegieClearBeacon?.());
    const t0 = Date.now();
    const elapsedSec = () => (Date.now() - t0) / 1000;
    const waitUntilSec = async (sec) => {
      const remainMs = sec * 1000 - (Date.now() - t0);
      if (remainMs > 0) await page.waitForTimeout(remainMs);
      return elapsedSec();
    };
    await waitUntilSec(0.8);

    for (let idx = 0; idx < scenario.steps.length; idx += 1) {
      const step = scenario.steps[idx];
      const audioStep = audioTiming.steps[idx];
      if (!audioStep) throw new Error(`Fehlendes Audio-Timing fuer Step ${idx + 1}`);

      if (step.route && !page.url().endsWith(step.route)) {
        await page.goto(`${baseUrl}${step.route}`, { waitUntil: 'domcontentloaded' });
      }

      for (const prep of step.prepareActions || []) {
        await runAction(page, prep, days, cursorState);
      }

      const bboxSel = resolvePlaceholders(step.bboxSelector, days);
      const scopeSel = resolvePlaceholders(step.focusScopeSelector || step.bboxSelector, days);
      const arrowSel = resolvePlaceholders(step.arrowTargetSelector || step.bboxSelector, days);

      const targetLoc = page.locator(bboxSel).first();
      await targetLoc.waitFor({ state: 'visible', timeout: 12_000 });
      const scopeLoc = page.locator(scopeSel).first();
      const arrowLoc = page.locator(arrowSel).first();

      // Ziel + Pfeil-Anker mittig in den 1080p-Viewport holen, bevor Boxen gemessen werden
      await page.evaluate((sel) => {
        const el = document.querySelector(sel);
        if (el && typeof el.scrollIntoView === 'function') {
          el.scrollIntoView({ behavior: 'instant', block: 'center', inline: 'nearest' });
        }
      }, bboxSel);
      await targetLoc.scrollIntoViewIfNeeded();
      await page.waitForTimeout(120);

      const bbox = await targetLoc.boundingBox();
      if (!bbox) throw new Error(`Keine BoundingBox fuer ${bboxSel}`);

      const scopeBox = (await scopeLoc.count()) > 0 ? await scopeLoc.boundingBox() : null;
      const arrowBox = ((await arrowLoc.count()) > 0 ? await arrowLoc.boundingBox() : null) || bbox;

      const cropRect = computeCameraCrop(bbox, scopeBox, arrowBox, step, 1920, 1080);
      const arrow = computeSvgArrow(arrowBox, cropRect, step.arrowPlacement || 'bottom');

      await page.evaluate(
        ({ spot, arr }) => window.__zrRegieSetFocus?.({ spot, arrow: arr }),
        { spot: bbox, arr: arrow }
      );
      await page.waitForTimeout(250);

      const actualStartSec = Number(elapsedSec().toFixed(3));
      const audioDur = Number(audioStep.audioDurationSec || 5.0);
      const plannedEndSec = actualStartSec + audioDur + 0.75;
      const actionStartSec = step.measureBeforeAction
        ? Math.max(actualStartSec + 1.2, plannedEndSec - 2.2)
        : actualStartSec + Math.min(1.6, audioDur * 0.25);
      await waitUntilSec(actionStartSec);

      const executedActions = [];
      for (const act of step.actions || []) {
        const startedAtSec = Number(elapsedSec().toFixed(3));
        await runAction(page, act, days, cursorState);
        executedActions.push({
          type: act.type,
          selector: resolvePlaceholders(act.selector, days),
          startedAtSec,
          completedAtSec: Number(elapsedSec().toFixed(3)),
        });
      }

      if (step.measureBeforeAction) {
        await page.evaluate(() => window.__zrRegieSetFocus?.(null));
      }
      await waitUntilSec(Math.max(plannedEndSec, elapsedSec() + 0.35));
      await page.evaluate(() => window.__zrRegieSetFocus?.(null));
      const actualEndSec = Number(elapsedSec().toFixed(3));

      recordedSteps.push({
        stepOrder: step.stepOrder,
        id: step.id,
        title: step.title,
        narration: step.narration,
        route: step.route,
        bboxSelector: bboxSel,
        arrowTargetSelector: arrowSel,
        audioFile: audioStep.audioFile,
        audioDurationSec: audioDur,
        measureBeforeAction: Boolean(step.measureBeforeAction),
        startSec: actualStartSec,
        endSec: actualEndSec,
        actualStartSec,
        actualEndSec,
        bbox: {
          x: Math.round(bbox.x),
          y: Math.round(bbox.y),
          width: Math.round(bbox.width),
          height: Math.round(bbox.height),
        },
        arrowTargetBox: {
          x: Math.round(arrowBox.x),
          y: Math.round(arrowBox.y),
          width: Math.round(arrowBox.width),
          height: Math.round(arrowBox.height),
        },
        cropRect,
        arrow,
        actions: executedActions,
      });
    }

    const finalTotalDurationSec = Number((elapsedSec() + 1.0).toFixed(3));
    await waitUntilSec(finalTotalDurationSec);
    const videoHandle = page.video();
    await context.close();
    const rawVideoPath = await videoHandle.path();
    await browser.close();

    const masterPath = resolve(outDir, 'master_1080p.webm');
    const rawBytes = readFileSync(rawVideoPath);
    writeFileSync(masterPath, rawBytes);

    const timeline = {
      scenarioId: scenario.id,
      title: scenario.title,
      outputFile: scenario.outputFile,
      masterViewport: { width: 1920, height: 1080 },
      targetFormat: { width: 1280, height: 720, fps: 25 },
      totalDurationSec: finalTotalDurationSec,
      syncBeacon: { colorHex: '#FF00FF', boxPx: { x: 0, y: 0, width: 24, height: 24 } },
      masterVideoPath: masterPath,
      audioTimingPath: resolve(timingPath),
      narrationPath: audioTiming.narrationFile,
      weekAnchorIso: anchorIso,
      weekDays: days,
      pageErrors,
      steps: recordedSteps,
    };

    const timelinePath = resolve(outDir, 'timeline.json');
    writeFileSync(timelinePath, `${JSON.stringify(timeline, null, 2)}\n`, 'utf8');

    console.log(
      JSON.stringify(
        {
          ok: pageErrors.length === 0,
          scenarioId: scenario.id,
          masterVideoPath: masterPath,
          masterSizeBytes: rawBytes.length,
          timelinePath,
          stepsRecorded: recordedSteps.length,
          pageErrors,
        },
        null,
        2
      )
    );
    if (pageErrors.length > 0) process.exitCode = 1;
  } finally {
    server.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
