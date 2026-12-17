/**
 * Fixtures fuer den MS15-Visual-Proof: Arbeitsunfall-Dokumentation
 * (SGB VII §193) mit allen vier Status und Meldefrist-Ampel.
 *
 * Alle Daten sind erfunden, aber in Form und Bedeutung identisch mit den
 * echten API-Antworten (app/schemas/arbeitsunfall.py). Damit zeigen die
 * Screenshots die echten Komponenten mit realistischen Zustaenden.
 */
import type { Page } from '@playwright/test';

const TENANT = '87654321-4321-4321-4321-210987654321';
const USER = '12345678-1234-1234-1234-123456789013';

/** Backoffice-Admin (MS 11: kein Stempel-Flag) mit Leserecht auf Unfaelle. */
export const ADMIN_USER = {
  id: USER,
  email: 'admin@demo.local',
  vorname: 'Rita',
  nachname: 'Sachbearbeitung',
  rolle: 'admin',
  tenant_id: TENANT,
  erfasst_eigene_zeit: false,
};

const MITARBEITER_OPTIONEN = [
  {
    id: '12345678-1234-1234-1234-123456789012',
    label: 'Lukas Becker',
    rolle: 'mitarbeiter',
  },
  {
    id: '12345678-1234-1234-1234-123456789014',
    label: 'Anna Backe',
    rolle: 'mitarbeiter',
  },
];

const EINSTELLUNGEN = {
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
};

/** Vier Unfaelle: alle Status, meldepflichtig + nicht meldepflichtig. */
export const UNFAELLE = [
  {
    id: 'aa000000-0000-4000-8000-000000000001',
    unfall_nummer: 'AU-2026-001',
    mitarbeiter_id: '12345678-1234-1234-1234-123456789012',
    betroffener_name: 'Lukas Becker',
    auftrag_id: null,
    ereignis_zeitpunkt: '2026-12-08T07:30:00+01:00',
    ort: 'Baustelle Nord, Keller',
    unfallhergang: 'Glatt getretene Treppe, Handgelenk gestuerzt',
    verletzungsart: 'Prellung',
    koerperstelle: 'Handgelenk links',
    toedlich: false,
    arbeitsunfaehig_tage: 5,
    meldepflichtig: true,
    meldefrist_bis: '2026-12-11',
    erste_hilfe: 'Handgelenk gekuehlt und verbunden',
    erste_hilfe_durch: 'Meister Weber',
    zeugen: [{ name: 'Sandra Klein' }],
    status: 'erfasst',
    bg_gemeldet_am: null,
    bg_aktenzeichen: null,
    created_at: '2026-12-08T09:00:00+01:00',
    updated_at: '2026-12-08T09:00:00+01:00',
  },
  {
    id: 'aa000000-0000-4000-8000-000000000002',
    unfall_nummer: 'AU-2026-002',
    mitarbeiter_id: '12345678-1234-1234-1234-123456789014',
    betroffener_name: 'Anna Backe',
    auftrag_id: null,
    ereignis_zeitpunkt: '2026-12-04T10:15:00+01:00',
    ort: 'Werkstatt, Maschine 3',
    unfallhergang: 'Rotorblatt-Wechsel, Schnitt an der Hand',
    verletzungsart: 'Schnittverletzung',
    koerperstelle: 'Hand rechts',
    toedlich: false,
    arbeitsunfaehig_tage: 4,
    meldepflichtig: true,
    meldefrist_bis: '2026-12-07',
    erste_hilfe: 'Wunde desinfiziert, Pflaster',
    erste_hilfe_durch: 'Meister Weber',
    zeugen: null,
    status: 'erfasst',
    bg_gemeldet_am: null,
    bg_aktenzeichen: null,
    created_at: '2026-12-04T11:00:01+01:00',
    updated_at: '2026-12-04T11:00:01+01:00',
  },
  {
    id: 'aa000000-0000-4000-8000-000000000003',
    unfall_nummer: 'AU-2026-003',
    mitarbeiter_id: '12345678-1234-1234-1234-123456789012',
    betroffener_name: 'Lukas Becker',
    auftrag_id: null,
    ereignis_zeitpunkt: '2026-12-01T14:00:00+01:00',
    ort: 'Baustelle Sued, 2. OG',
    unfallhergang: 'Umknicken auf der Treppe',
    verletzungsart: 'Verstauchung',
    koerperstelle: 'Knöchel rechts',
    toedlich: false,
    arbeitsunfaehig_tage: 6,
    meldepflichtig: true,
    meldefrist_bis: '2026-12-04',
    erste_hilfe: 'Kuehlung',
    erste_hilfe_durch: 'Kollege Brandt',
    zeugen: [{ name: 'Sandra Klein' }],
    status: 'gemeldet',
    bg_gemeldet_am: '2026-12-03',
    bg_aktenzeichen: 'BG 2026/AU/88123',
    created_at: '2026-12-01T15:00:00+01:00',
    updated_at: '2026-12-03T10:00:00+01:00',
  },
  {
    id: 'aa000000-0000-4000-8000-000000000004',
    unfall_nummer: 'AU-2026-004',
    mitarbeiter_id: '12345678-1234-1234-1234-123456789014',
    betroffener_name: 'Anna Backe',
    auftrag_id: null,
    ereignis_zeitpunkt: '2026-11-20T08:00:00+01:00',
    ort: 'Lager',
    unfallhergang: 'Umgefallenes Regal, Streifschuss am Arm',
    verletzungsart: 'Schürfwunde',
    koerperstelle: 'Unterarm links',
    toedlich: false,
    arbeitsunfaehig_tage: 1,
    meldepflichtig: false,
    meldefrist_bis: '2026-11-23',
    erste_hilfe: 'Desinfektion, Pflaster',
    erste_hilfe_durch: 'Kollege Brandt',
    zeugen: null,
    status: 'storniert',
    bg_gemeldet_am: null,
    bg_aktenzeichen: null,
    created_at: '2026-11-20T09:30:00+01:00',
    updated_at: '2026-11-21T08:00:00+01:00',
  },
];

export type Antworten = {
  user?: typeof ADMIN_USER;
  unfaelle?: typeof UNFAELLE;
};

/**
 * API-Stub fuer alle /api/v1-Aufrufe. Unbekannte Pfade bekommen eine
 * leere Antwort, damit die App nicht in einen Fehler laeuft.
 */
export async function api(page: Page, varianten: Antworten = {}): Promise<void> {
  const user = varianten.user ?? ADMIN_USER;
  const unfaelle = varianten.unfaelle ?? UNFAELLE;

  await page.route('**/api/v1/**', async (route) => {
    const anfrage = route.request();
    const pfad = new URL(anfrage.url()).pathname.replace('/api/v1', '');
    const json = (daten: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(daten) });

    if (pfad === '/auth/me') return json(user);
    if (pfad === '/auth/demo-status') return json({ demo_mode: false });
    if (pfad === '/branding') return json({ theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' });
    if (pfad === '/branchen/einstellungen') return json(EINSTELLUNGEN);
    if (pfad === '/arbeitsunfaelle') return json(unfaelle);
    if (pfad === '/kalender/mitarbeiter') return json(MITARBEITER_OPTIONEN);
    if (pfad === '/hinweise/zaehler') return json({ ungelesen: 0, offen: 0 });
    if (pfad === '/hinweise') return json({ hinweise: [], zaehler: { warnung: 0, kritisch: 0 }, regeln: {}, zeitpunkt: '2026-12-09T09:00:00Z' });
    if (pfad.startsWith('/notifications')) return json([]);
    if (pfad === '/zeiterfassung/server-zeit') {
      return json({
        server_utc: '2026-12-09T09:00:00Z',
        zeitzone: 'Europe/Berlin',
        lokale_zeit: '2026-12-09T10:00:00+01:00',
        wochentag: 'Mittwoch',
        sommerzeit: false,
        zeitzonen_kuerzel: 'MEZ',
        jahreszeit_label: 'Winterzeit (MEZ, UTC+1)',
        utc_offset_minuten: 60,
        zeitquelle_modus: 'system_ntp',
        zeitserver: 'ptbtime1.ptb.de',
        abgleich_ok: true,
      });
    }
    if (pfad.startsWith('/arbeitsunfaelle/')) {
      const unfall = unfaelle.find((u) => pfad.endsWith(u.id));
      return json(unfall ?? {});
    }
    if (pfad.startsWith('/audit')) return json({ eintraege: [], chain: [] });
    return json([]);
  });
}
