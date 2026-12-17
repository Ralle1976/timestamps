/**
 * Visual-Proof fuer Aussendienst Pro (MS 14).
 *
 * Kein Backend noetig: Auth kommt aus dem localStorage, alle API-Antworten
 * werden per page.route gemockt. Screenshots: Regiebericht-Liste,
 * Detail mit Touch-/Maus-Signaturpad und die Admin-Einstellungskarte
 * mit Branchen-Presets.
 */
import { expect, test, type Page, type TestInfo } from '@playwright/test';
import path from 'node:path';

const AUSGABE = path.join(process.cwd(), 'test-results', 'visual');

/** Desktop und Mobil schreiben getrennte Dateien (Muster ms3-visual). */
function bildPfad(testInfo: TestInfo, name: string): string {
  const praefix = testInfo.project.name === 'desktop' ? '' : 'mobil-';
  return path.join(AUSGABE, `${praefix}${name}.png`);
}

const ADMIN = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'admin@demo.local',
  vorname: 'Admin',
  nachname: 'Demo',
  rolle: 'admin',
  tenant_id: '22222222-2222-2222-2222-222222222222',
};

const AUFTRAEGE = [
  { id: 'c0000000-0000-0000-0000-000000000001', name: 'Sanitaer Muellerstr', nummer: 'P-2001', typ: 'kunde', is_active: true },
  { id: 'c0000000-0000-0000-0000-000000000002', name: 'Wartung Klinikum', nummer: 'P-2002', typ: 'kunde', is_active: true },
];

const REGIEBERICHTE = [
  {
    id: 'd0000000-0000-0000-0000-000000000001',
    auftrag_id: 'c0000000-0000-0000-0000-000000000001',
    bericht_nummer: 'RG-2026-001',
    titel: 'Sanitaer-Installation EG',
    positionen: [
      { beschreibung: 'WC-Anlage montiert', menge: '1', einheit: 'Stk', einzelpreis: '450.00' },
    ],
    material_notiz: 'Foto der Installation im Anhang (Aufmass 2,10 m).',
    status: 'signiert',
    unterschrift_vorhanden: true,
    unterzeichner_name: 'K. Kunde',
    unterschrift_zeitpunkt: '2026-12-08T09:30:00+00:00',
    pdf_vorhanden: true,
    pdf_erzeugt_am: '2026-12-08T09:30:01+00:00',
    created_at: '2026-12-08T09:12:00+00:00',
  },
  {
    id: 'd0000000-0000-0000-0000-000000000002',
    auftrag_id: 'c0000000-0000-0000-0000-000000000002',
    bericht_nummer: 'RG-2026-002',
    titel: 'Wartung Heizungsanlage',
    positionen: [
      { beschreibung: 'Filter gewechselt', menge: '2', einheit: 'Stk', einzelpreis: '35.00' },
      { beschreibung: 'Anfahrt', menge: '1', einheit: 'pauschal', einzelpreis: '28.00' },
    ],
    material_notiz: null,
    status: 'offen',
    unterschrift_vorhanden: false,
    unterzeichner_name: null,
    unterschrift_zeitpunkt: null,
    pdf_vorhanden: false,
    pdf_erzeugt_am: null,
    created_at: '2026-12-08T11:45:00+00:00',
  },
];

const SETTINGS = {
  aussendienst_pro_aktiv: true,
  presets: [
    { key: 'handwerk', name: 'Handwerk / Bau', beschreibung: 'Monteure im Aussendienst.', aussendienst_pro_aktiv: true },
    { key: 'reinigung', name: 'Gebaeudereinigung', beschreibung: 'Objekt-Teams mit Regiebericht.', aussendienst_pro_aktiv: true },
    { key: 'wartung', name: 'Technischer Service / Wartung', beschreibung: 'Anfahrt abrechnen, digital abnehmen.', aussendienst_pro_aktiv: true },
    { key: 'buero', name: 'Buero / Verwaltung', beschreibung: 'Kein Aussendienst.', aussendienst_pro_aktiv: false },
  ],
};

async function mitMockApi(page: Page): Promise<void> {
  await page.addInitScript((admin) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: admin, isAuthenticated: true }, version: 0 })
    );
  }, ADMIN);

  // Catch-all FIRST (Playwright evaluates routes in LIFO order)
  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(ADMIN) })
  );
  await page.route('**/api/v1/auth/demo-status', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ demo_mode: false }) })
  );
  await page.route('**/api/v1/branding*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' }) })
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
      }),
    })
  );
  await page.route('**/api/v1/hinweise/zaehler*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ungelesen: 0 }) })
  );
  await page.route('**/api/v1/zeiterfassung/server-zeit', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        server_utc: '2026-12-17T09:00:00Z',
        zeitzone: 'Europe/Berlin',
        lokale_zeit: '2026-12-17T10:00:00+01:00',
        wochentag: 'Donnerstag',
        sommerzeit: false,
        zeitzonen_kuerzel: 'MEZ',
        jahreszeit_label: 'Winterzeit (MEZ, UTC+1)',
        utc_offset_minuten: 60,
        zeitquelle_modus: 'system_ntp',
        zeitserver: 'ptbtime1.ptb.de',
        abgleich_ok: true,
      }),
    })
  );
  await page.route('**/api/v1/branding*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        theme_preset: 'bau_orange',
        brand_accent_hex: null,
        brand_name_override: null,
        ui_variant: 'werkbank_klar',
      }),
    })
  );
  await page.route('**/api/v1/auth/mfa/status', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ pflicht: false, enabled: false, pflicht_rollen: [] }) })
  );
  await page.route('**/api/v1/settings/mfa-policy', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ mfa_pflicht_aktiv: false, mfa_pflicht_alle_rollen: false, mfa_pflicht_rollen: [] }) })
  );
  await page.route('**/api/v1/settings/arbzg', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ arbzg_zeitzone: 'Europe/Berlin' }) })
  );
  await page.route('**/api/v1/settings/clock-drift', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ clock_drift_warn_sec: 30, clock_drift_block_sec: 120 }) })
  );
  await page.route('**/api/v1/settings/zeitquelle', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ zeitquelle_modus: 'system_ntp', zeitserver_hosts: 'ptbtime1.ptb.de', hosts_liste: ['ptbtime1.ptb.de'] }),
    })
  );
  await page.route('**/api/v1/settings/gps', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        gps_addon_aktiv: false,
        gps_modus: 'optional',
        gps_default_radius_green_m: 100,
        gps_default_radius_yellow_m: 300,
        gps_max_accuracy_m: 150,
        gps_retention_days: 90,
        gps_sichtbar_admin: true,
        gps_sichtbar_zentral_hr: true,
        gps_sichtbar_abteilungsleiter: true,
        gps_sichtbar_mitarbeiter_eigene: true,
      }),
    })
  );
  await page.route('**/api/v1/planung/einstellungen*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ horizont_tage: 28, kolonne_id: null, geerbt: false }),
    })
  );
  await page.route('**/api/v1/audit-history*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ total: 0, items: [] }) })
  );
  await page.route('**/api/v1/vma/aktualitaet*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        status: 'bestaetigt',
        bezugsdatum: '2026-12-31',
        bezugsjahr: 2026,
        bestaetigt: true,
        geladen: true,
        veraltet: false,
        warnung: '',
        hinweis: 'BMF-Pauschalen 2026 bestätigt.',
        stand_jahr: 2026,
        bmf_schreiben_datum: '2026-01-01',
        stand_datum: '2026-01-01',
        gueltig_ab: '2026-01-01',
        quelle_url: null,
        quelle_hinweis: 'Standard',
        quelle_typ: 'fixture',
        kennung: 'BMF-2026',
        pruefsumme: 'demo',
        bestaetigt_am: '2026-01-15T10:00:00Z',
        bestaetigt_von: 'Admin Demo',
        jahre: [],
        abschnitte: [],
        fallback: false,
      }),
    })
  );
  await page.route('**/api/v1/aussendienst/vma-pauschalen*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        bmf_aktualitaet: {
          status: 'bestaetigt',
          bezugsdatum: '2026-12-31',
          bezugsjahr: 2026,
          bestaetigt: true,
          geladen: true,
          veraltet: false,
          warnung: '',
          hinweis: 'BMF-Pauschalen 2026 bestätigt.',
          stand_jahr: 2026,
          bmf_schreiben_datum: '2026-01-01',
          stand_datum: '2026-01-01',
          gueltig_ab: '2026-01-01',
          quelle_url: null,
          quelle_hinweis: 'Standard',
          quelle_typ: 'fixture',
          kennung: 'BMF-2026',
          pruefsumme: 'demo',
          bestaetigt_am: '2026-01-15T10:00:00Z',
          bestaetigt_von: 'Admin Demo',
          jahre: [],
          abschnitte: [],
          fallback: false,
        },
        version: {
          kennung: 'BMF-2026',
          gueltig_ab: '2026-01-01',
          stand_datum: '2026-01-01',
          quelle_hinweis: 'Standard',
          quelle_url: null,
          quelle_typ: 'fixture',
          pruefsumme: 'demo',
          importiert_am: null,
          ist_standard: true,
        },
        pauschalen: [],
        versionen: [],
        bestaetigungen: [],
        quelle_konfiguriert: false,
      }),
    })
  );
  await page.route('**/api/v1/aussendienst/status', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ aktiv: true, vma_8h_eur: '14.00', vma_24h_eur: '28.00' }),
    })
  );
  await page.route('**/api/v1/aussendienst/regieberichte?*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(REGIEBERICHTE) })
  );
  await page.route('**/api/v1/aussendienst/regieberichte', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(REGIEBERICHTE) })
  );
  await page.route('**/api/v1/aussendienst/regieberichte/d0000000-0000-0000-0000-000000000002', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(REGIEBERICHTE[1]),
    })
  );
  await page.route('**/api/v1/auftraege?*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(AUFTRAEGE) })
  );
  await page.route('**/api/v1/auftraege', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(AUFTRAEGE) })
  );
  await page.route('**/api/v1/settings/aussendienst', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(SETTINGS) })
  );
  await page.route('**/api/v1/settings/mail', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        quelle: 'server', smtp_host: null, smtp_port: 587, smtp_user: null, smtp_from: null,
        smtp_security: 'starttls', passwort_gesetzt: false, updated_at: null,
        unverschluesselt_erlaubt: false,
      }),
    })
  );
  await page.route('**/api/v1/settings/mindestlohn', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ mindestlohn_eur: null, wirksam_eur: '13.90', quelle: 'server' }),
    })
  );
}

test('Regieberichte: Liste, Detail mit Signaturpad und Vorschau', async ({ page }, testInfo) => {
  await mitMockApi(page);
  await page.goto('/regieberichte');

  await expect(page.getByRole('heading', { name: 'Regieberichte', exact: true })).toBeVisible();
  await expect(page.getByTestId('regiebericht-RG-2026-001')).toBeVisible();
  await expect(page.getByTestId('regiebericht-RG-2026-002')).toBeVisible();
  await page.screenshot({ path: bildPfad(testInfo, 'aussendienst-liste'), fullPage: true });

  // Detail des offenen Berichts oeffnen und Signatur-Flow starten
  await page.getByTestId('regiebericht-RG-2026-002').click();
  await expect(page.getByText('RG-2026-002').first()).toBeVisible();
  await expect(page.getByText('Offen', { exact: true }).first()).toBeVisible();
  await page.getByRole('button', { name: 'Signieren' }).click();
  await expect(page.getByTestId('signatur-flow')).toBeVisible();
  await expect(page.getByTestId('signature-pad')).toBeVisible();

  // Signatur per Maus zeichnen (Pointer-Events auf dem Canvas)
  const pad = page.getByTestId('signature-pad');
  await pad.scrollIntoViewIfNeeded();
  const box = await pad.boundingBox();
  if (box) {
    await page.mouse.move(box.x + box.width * 0.15, box.y + box.height * 0.5);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width * 0.5, box.y + box.height * 0.3, { steps: 8 });
    await page.mouse.move(box.x + box.width * 0.85, box.y + box.height * 0.55, { steps: 8 });
    await page.mouse.up();
  }
  await page
    .getByLabel('Name des Unterzeichners')
    .fill('K. Kunde');
  await expect(page.getByRole('button', { name: /Signieren & fixieren/ })).toBeEnabled();

  await page.screenshot({ path: bildPfad(testInfo, 'aussendienst-signatur'), fullPage: true });
});

test('Einstellungen: Aussendienst-Flag und Branchen-Presets', async ({ page }, testInfo) => {
  await mitMockApi(page);
  await page.goto('/einstellungen');

  await expect(page.getByText('Aussendienst Pro', { exact: true })).toBeVisible();
  await expect(page.getByTestId('aussendienst-flag')).toHaveText('Aktiv');
  await expect(page.getByTestId('preset-handwerk')).toBeVisible();
  await expect(page.getByTestId('preset-buero')).toBeVisible();
  await page.screenshot({ path: bildPfad(testInfo, 'aussendienst-einstellungen'), fullPage: true });
});
