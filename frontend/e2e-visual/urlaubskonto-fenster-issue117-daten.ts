/**
 * Answers of the real backend for urlaubskonto-fenster-issue117.spec.ts (#117):
 * a transcript (18 Dec 2026, the workflow over the real routes against an
 * empty test database, kept in
 * docs/qa/urlaubskonto-fenster-stammsatz-117/job-mxsf2k1s-123755/results/
 * live-api-mitschnitt.json) with made-up names and addresses. The rule itself
 * – the account window follows the employee master – is not modelled here:
 * every step answers with the recorded answer.
 */
export const NINA_ID = '12345678-1234-1234-1234-123456789012';
export const TOM_ID = '11111111-1111-1111-1111-111111111111';
export const AUSWAERTS_TAG = '2026-10-31';

/** Today in local time, as the exit form of the drawer offers it. */
export const HEUTE = [new Date().getFullYear(), new Date().getMonth() + 1, new Date().getDate()]
  .map((teil) => String(teil).padStart(2, '0'))
  .join('-');

const JAHR = 2026;
const ADMIN_ID = '12345678-1234-1234-1234-123456789013';
const TENANT = '87654321-4321-4321-4321-210987654321';

type Person = Record<string, unknown>;
type Fenster = [string | null, string | null];

// Full calendar months of the account year up to today, the rule of the
// backend: 1/12 of the entitlement per full month.
const MONATE_BIS_HEUTE = Array.from({ length: 12 }, (_, m) => new Date(JAHR, m + 1, 0)).filter(
  (ende) => ende <= new Date(`${HEUTE}T12:00:00`)
).length;
/** Prorated entitlement of the account that ends today. */
export const ANTEILIG_BIS_HEUTE = (30 * MONATE_BIS_HEUTE) / 12;

export const ADMIN: Person = {
  id: ADMIN_ID,
  email: 'admin@demo.local',
  vorname: 'Alex',
  nachname: 'Admin',
  rolle: 'admin',
  tenant_id: TENANT,
};

function person(id: string, name: string, rolle: string): Person {
  const [vorname, nachname] = name.split(' ');
  const admin = rolle === 'admin';
  return {
    id,
    email: `${vorname.toLowerCase()}.${nachname.toLowerCase()}@demo.local`,
    name,
    vorname,
    nachname,
    namenskuerzel: null,
    personalnummer: null,
    abteilung: null,
    stammabteilung: null,
    qualifikation_id: null,
    telefon: null,
    eintrittsdatum: null,
    austrittsdatum: null,
    email_privat: null,
    telefon_privat: null,
    rolle,
    kolonne_id: null,
    erfasst_eigene_zeit: !admin,
    erfassungsmodus: 'kommen_gehen',
    berechtigungen_json: null,
    effektive_berechtigungen: {
      mitarbeiter_lesen: admin ? 'alle' : 'keine',
      mitarbeiter_bearbeiten: admin,
      zeitmodelle_bearbeiten: admin,
      auftraege_sichtbarkeit: admin ? 'alle' : 'kolonne',
      auftraege_bearbeiten: admin,
      auswertung_sichtbarkeit: admin ? 'mandant' : 'eigene',
      auswertung_export: admin,
      lohn_auszahlung_buchen: admin,
      konten_historie_sehen: admin,
      merkmale_verwalten: admin,
      api_schluessel_verwalten: admin,
      audit_lesen: admin,
    },
    hat_foto: false,
    foto_einwilligung_am: null,
    is_active: true,
    created_at: '2026-12-18T03:57:06.995331Z',
  };
}

export const ALEX = person(ADMIN_ID, 'Alex Admin', 'admin');
export const NINA = person(NINA_ID, 'Nina Neu', 'mitarbeiter');
export const TOM: Person = {
  ...person(TOM_ID, 'Tom Teilzeit', 'mitarbeiter'),
  eintrittsdatum: '2026-07-01',
};

/** Return: the current employment starts today and has no exit. */
export const NINA_ZURUECK: Person = {
  ...NINA,
  eintrittsdatum: HEUTE,
  austrittsdatum: null,
  is_active: true,
};

export const NINA_KONTO_ID = '098d9e1c-f316-4fa2-9fe5-1224e5c058e3';

/** Account row with its balance, as the API returns it. */
function zeile(id: string, who: Person, anteilig: number, fenster: Fenster, aktiv = true) {
  return {
    konto: {
      tenant_id: TENANT,
      created_at: '2026-12-18T02:57:07.885584Z',
      updated_at: '2026-12-18T02:57:08.085871Z',
      id,
      user_id: who.id,
      mitarbeiter_name: who.name,
      personalnummer: null,
      mitarbeiter_aktiv: aktiv,
      vertreter_id: null,
      jahr: JAHR,
      jahresanspruch_tage: 30,
      uebertrag_tage: 0,
      eintrittsdatum: fenster[0],
      austrittsdatum: fenster[1],
      verfallen_am: '2027-03-31',
      verreichte_tage_snapshot: null,
      notiz: null,
    },
    stand: {
      jahr: JAHR,
      jahresanspruch_tage: 30,
      anspruch_anteilig_tage: anteilig,
      uebertrag_tage: 0,
      uebertrag_verfallen: false,
      verfallen_am: '2027-03-31',
      verbraucht_tage: 0,
      bewegungen_tage: 0,
      verbleibend_tage: anteilig,
      gesamtkontingent_tage: 30,
    },
  };
}

const ALEX_ZEILE = zeile('134e97fc-3595-4cc1-bae0-4a62cc8bfeba', ALEX, 30, [null, null]);
const NINA_BEARBEITET = zeile(NINA_KONTO_ID, NINA, 22.5, [null, '2026-09-30'], false);

/** Account list per step of the workflow, in the order of the steps. */
export const KONTEN = {
  offen: [ALEX_ZEILE, zeile(NINA_KONTO_ID, NINA, 30, [null, null])],
  austritt: [ALEX_ZEILE, zeile(NINA_KONTO_ID, NINA, 25, [null, AUSWAERTS_TAG], false)],
  wieder: [ALEX_ZEILE, zeile(NINA_KONTO_ID, NINA, 30, [null, null])],
  // Second exit, in the employment that began with the return.
  erneut: [ALEX_ZEILE, zeile(NINA_KONTO_ID, NINA, ANTEILIG_BIS_HEUTE, [null, HEUTE], false)],
  bearbeitet: [ALEX_ZEILE, NINA_BEARBEITET],
  angelegt: [
    ALEX_ZEILE,
    NINA_BEARBEITET,
    zeile('9bb9eaec-b370-4845-b749-8d5afa27a8f0', TOM, 15, ['2026-07-01', null]),
  ],
};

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
  '/korrekturen/inbox/zaehler': { offen: 0, kritisch: 0, count: 0 },
  '/notifications/live-alerts': { worked_today_min: 0, alerts: [] },
  '/audit-history': { total: 0, items: [] },
  '/settings/arbzg': { arbzg_zeitzone: 'Europe/Berlin' },
  '/settings/clock-drift': { clock_drift_warn_sec: 120, clock_drift_block_sec: 600 },
};
