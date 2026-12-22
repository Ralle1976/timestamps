/**
 * Antwortdaten der Mock-API für fix-122-jahresfeld-422.spec.ts.
 *
 * Jede Antwort trägt das angefragte Jahr, damit die Seite einen falschen oder
 * alten Stand nicht zufällig richtig zeigt.
 */

export const TENANT = '11111111-1111-1111-1111-111111111111';
export const MA_USER = '22222222-2222-2222-2222-222222222222';

export const ADMIN = {
  id: '33333333-3333-3333-3333-333333333333',
  email: 'admin@demo.local',
  vorname: 'Ada',
  nachname: 'Admin',
  rolle: 'admin',
  tenant_id: TENANT,
};

export const HEUTE = new Date().getFullYear();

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

/** Antworten für Pfade ohne Jahres-Bezug. */
export const NEBEN_ANTWORTEN: Record<string, unknown> = {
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
  '/kalender/mitarbeiter': [{ id: MA_USER, name: 'Max Mustermann', kolonne_id: null }],
  '/urlaubskonten/matrix': {
    von: '2026-12-14',
    bis: '2026-12-27',
    tage: [],
    kolonnen: [],
    betriebsferien: [],
    feiertage: [],
    kollisionen: [],
    zeilen: [],
  },
};

export const stand = (jahr: number, verbraucht: number) => ({
  jahr,
  jahresanspruch_tage: 30,
  anspruch_anteilig_tage: 30,
  uebertrag_tage: 5,
  uebertrag_verfallen: false,
  verfallen_am: `${jahr + 1}-03-31`,
  verbraucht_tage: verbraucht,
  verbleibend_tage: 35 - verbraucht,
  gesamtkontingent_tage: 35,
});

export const kontoMitStand = (jahr: number) => ({
  konto: {
    id: `konto-${jahr}`,
    tenant_id: TENANT,
    user_id: MA_USER,
    mitarbeiter_name: 'Max Mustermann',
    personalnummer: '101',
    vertreter_id: null,
    jahr,
    jahresanspruch_tage: 30,
    uebertrag_tage: 5,
    eintrittsdatum: null,
    austrittsdatum: null,
    verfallen_am: `${jahr + 1}-03-31`,
    verreichte_tage_snapshot: null,
    notiz: null,
  },
  stand: stand(jahr, 12),
});

export const bewegung = (jahr: number) => ({
  id: `bewegung-${jahr}`,
  tenant_id: TENANT,
  user_id: MA_USER,
  konto_typ: 'urlaub',
  vorgangsart: 'korrektur',
  betrag: 1,
  periode_jahr: jahr,
  periode_monat: 6,
  gueltig_am: `${jahr}-06-15`,
  grund: `Korrektur ${jahr}`,
  storniert_bewegung_id: null,
  created_at: `${jahr}-06-15T10:00:00+02:00`,
});

export const katalog = (jahr: number) => ({
  katalog: [
    {
      id: 'art-urlaub',
      tenant_id: TENANT,
      code: 'urlaub',
      bezeichnung: 'Erholungsurlaub',
      kategorie: 'urlaub',
      genehmigung_noetig: true,
      aktiv: true,
      max_tage_jahr: 24,
      bezahlt: true,
      farbe: '#3b82f6',
      hinweis: 'Antrag vor Urlaubsantritt stellen.',
    },
  ],
  betriebsferien: [
    {
      id: `ferien-${jahr}`,
      tenant_id: TENANT,
      von_datum: `${jahr}-12-24`,
      bis_datum: `${jahr}-12-26`,
      bezeichnung: `Betriebsferien ${jahr}`,
      jahr,
      created_at: `${jahr}-12-01T08:00:00+00:00`,
    },
  ],
});

export const cockpitZeile = (jahr: number) => ({
  user_id: MA_USER,
  name: 'Max Mustermann',
  personalnummer: '101',
  stufe: 'mitarbeiter',
  periode_status: 'OPEN',
  periode_jahr: jahr,
  ist_festgehalt: false,
  employment_type: 'hourly',
  arbzg_bestaetigt: false,
  r8_blocker_count: 0,
  r8_blocker_codes: [],
});

export const status = (jahr: number) => ({
  jahr,
  monate: Array.from({ length: 12 }, (_, i) => ({
    jahr,
    monat: i + 1,
    stufe: 'mitarbeiter',
    festgeschrieben: false,
  })),
});
