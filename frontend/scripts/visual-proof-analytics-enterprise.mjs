/**
 * Visual Proof: Enterprise Analytics UI (Feldzeit, Betriebsstatistik, DSGVO-Audit,
 * Leistungsnachweis -> Nach Mitarbeiter, Fehlzeiten inkl. EFZG >42d K->K0-Banner).
 *
 * Runs headless against `vite preview` on isolated port 5231, answers all API
 * endpoints with verified contract shapes, enforces 0 console.error, 0 pageerror,
 * 0 failed API responses (>=400), and 0 horizontal overflow on desktop & mobile.
 *
 * Usage: node scripts/visual-proof-analytics-enterprise.mjs [baseUrl]
 */
import { chromium } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';

const ziel = resolve(import.meta.dirname, '../visual-proof');
mkdirSync(ziel, { recursive: true });
const base = process.argv[2] ?? 'http://127.0.0.1:5231';

const admin = {
  id: '12345678-1234-1234-1234-123456789013',
  email: 'admin@demo.local',
  vorname: 'Rita',
  nachname: 'Sachbearbeitung',
  rolle: 'admin',
  tenant_id: '87654321-4321-4321-4321-210987654321',
  erfassungsmodus: 'kommen_gehen',
  kolonnen: [],
};

const bmfBestaetigt = {
  status: 'bestaetigt',
  bezugsdatum: '2026-12-17',
  bezugsjahr: 2026,
  bestaetigt: true,
  geladen: false,
  veraltet: false,
  warnung: '',
  hinweis: 'BMF-Pauschalen 2026: Tabellenstand vom 2025-12-05 (gültig ab 2026-01-01) am 2026-12-15 geprüft und bestätigt.',
  stand_jahr: 2026,
  bmf_schreiben_datum: '2025-12-05',
  stand_datum: '2025-12-05',
  gueltig_ab: '2026-01-01',
  quelle_url: 'https://www.bundesfinanzministerium.de/',
  quelle_hinweis: 'Mitgelieferter Standard (BMF-Schreiben vom 2025-12-05)',
  quelle_typ: 'fixture',
  kennung: 'bmf-standard-2026',
  pruefsumme: 'b1ef1b4d71b04331954f1727f4c83ab2659452571dfb104f81a604ae2f9b9320',
  bestaetigt_am: '2026-12-15T09:12:00+00:00',
  bestaetigt_von: admin.id,
  jahre: [],
  abschnitte: [],
  fallback: false,
};

const mitarbeiterListe = [
  { user_id: 'u-1', name: 'Stefan Stempel', personalnummer: '1044' },
  { user_id: 'u-2', name: 'Monika Meier', personalnummer: '1087' },
  { user_id: 'u-3', name: 'Klaus Becker', personalnummer: '1042' },
];

const statischeDaten = {
  '/settings/arbzg': { arbzg_zeitzone: 'Europe/Berlin' },
  '/settings/clock-drift': { clock_drift_warn_sec: 120, clock_drift_block_sec: 600 },
  '/settings/mail': {
    quelle: 'mandant',
    smtp_host: 'mail.demo.test',
    smtp_port: 587,
    smtp_user: 'noreply@demo.test',
    smtp_from: 'noreply@demo.test',
    smtp_security: 'starttls',
    passwort_gesetzt: true,
    updated_at: '2026-12-01T09:00:00Z',
    unverschluesselt_erlaubt: false,
  },
  '/settings/mindestlohn': { mindestlohn_eur: '13.90', wirksam_eur: '12.82', quelle: 'mandant' },
  '/settings/mfa-policy': { mfa_pflicht_aktiv: false, mfa_pflicht_alle_rollen: false, mfa_pflicht_rollen: [] },
  '/auth/mfa/status': { pflicht: false, enabled: false, pflicht_rollen: [], has_passkey: false, passkey_anzahl: 0 },
  '/auth/passkeys': [],
  '/settings/aussendienst': { aussendienst_pro_aktiv: true, presets: [] },
  '/settings/gps': {
    gps_addon_aktiv: true,
    gps_modus: 'optional',
    gps_default_radius_green_m: 100,
    gps_default_radius_yellow_m: 300,
    gps_max_accuracy_m: 150,
    gps_retention_days: 90,
    gps_sichtbar_admin: true,
    gps_sichtbar_zentral_hr: true,
    gps_sichtbar_abteilungsleiter: true,
    gps_sichtbar_mitarbeiter_eigene: true,
    updated_at: null,
  },
  '/audit-history': { total: 0, items: [] },
  '/notifications/live-alerts': { worked_today_min: 0, alerts: [] },
  '/hinweise/zaehler': { warnung: 0, kritisch: 0 },
  '/zeiterfassung/history': [],
  '/zeiterfassung/server-zeit': {
    server_utc: '2026-12-17T02:44:32Z',
    zeitzone: 'Europe/Berlin',
    lokale_zeit: '2026-12-17T03:44:32+01:00',
    wochentag: 'Donnerstag',
    sommerzeit: false,
    zeitzonen_kuerzel: 'MEZ',
    jahreszeit_label: 'Winterzeit',
    utc_offset_minuten: 60,
    zeitquelle_modus: 'system_ntp',
    zeitserver: 'ntp.example.test',
    abgleich_ok: true,
  },
  '/kolonnen': [],
  '/auth/demo-status': {
    demo_mode: false,
    reset_interval: '60 Min. (private Sandbox)',
    sandbox_active: false,
    sandbox_slug: null,
    sandbox_expires_at: null,
    sandbox_ttl_sec: null,
  },
  '/branding': {
    theme_preset: 'bau_orange',
    brand_accent_hex: null,
    brand_name_override: null,
    ui_variant: 'werkbank_klar',
    updated_at: null,
  },
  '/settings/branding': {
    theme_preset: 'bau_orange',
    brand_accent_hex: null,
    brand_name_override: null,
    ui_variant: 'werkbank_klar',
    updated_at: null,
  },
  '/branchen/einstellungen': {
    preset: 'bau',
    preset_name: 'Bau',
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
    preset_gewaehlt_am: '2026-11-02T09:00:00+01:00',
    pflichtregeln: [],
  },
  '/planung/einstellungen': { horizont_tage: 28, kolonne_id: null },
  '/gps/policy': {
    gps_addon_aktiv: true,
    gps_modus: 'optional',
    effective_enabled: true,
    default_radius_green_m: 100,
    default_radius_yellow_m: 300,
    max_accuracy_m: 150,
    can_view_own_map: true,
    can_view_team_map: true,
  },
  '/analytics/uebersicht': {
    zeitraum: { typ: 'monat', label: 'Dezember 2026', von: '2026-12-01', bis: '2026-12-31' },
    kennzahlen: [
      {
        user_id: 'u-1',
        name: 'Stefan Stempel',
        personalnummer: '1044',
        kolonne_id: 'kol-1',
        soll_stunden: 80,
        ist_stunden: 84,
        saldo_stunden: 4,
        kumulativ_saldo_stunden: 8.5,
        urlaub_stunden: 0,
        krank_stunden: 0,
        nacht_stunden: 0,
        sonntag_stunden: 0,
        feiertag_stunden: 0,
        pausen_verstoesse: 0,
        tages_verstoesse: 0,
        ruhezeit_verstoesse: 0,
        tage: 10,
        compliance_status: 'gruen',
        warnungen: [],
        jarbschg_verstoesse: 0,
        mutterschutz_aktiv: false,
        schutz_warnungen: [],
      },
      {
        user_id: 'u-2',
        name: 'Monika Meier',
        personalnummer: '1087',
        kolonne_id: 'kol-2',
        soll_stunden: 80,
        ist_stunden: 80,
        saldo_stunden: 0,
        kumulativ_saldo_stunden: 4,
        urlaub_stunden: 0,
        krank_stunden: 0,
        nacht_stunden: 0,
        sonntag_stunden: 0,
        feiertag_stunden: 0,
        pausen_verstoesse: 0,
        tages_verstoesse: 0,
        ruhezeit_verstoesse: 0,
        tage: 10,
        compliance_status: 'gruen',
        warnungen: [],
        jarbschg_verstoesse: 0,
        mutterschutz_aktiv: false,
        schutz_warnungen: [],
      },
    ],
    summe: {
      soll_stunden: 160,
      ist_stunden: 164,
      saldo_stunden: 4,
      kumulativ_saldo_stunden: 12.5,
      urlaub_stunden: 0,
      krank_stunden: 0,
      nacht_stunden: 0,
      sonntag_stunden: 0,
      feiertag_stunden: 0,
      pausen_verstoesse: 0,
      tages_verstoesse: 0,
      ruhezeit_verstoesse: 0,
      mitarbeiter: 2,
      compliance_status: 'gruen',
    },
    serie: [
      { label: 'KW 49', von: '2026-11-30', bis: '2026-12-06', soll_stunden: 80, ist_stunden: 82, saldo_stunden: 2 },
      { label: 'KW 50', von: '2026-12-07', bis: '2026-12-13', soll_stunden: 80, ist_stunden: 82, saldo_stunden: 2 },
    ],
    hinweise: [],
    gesamt_mitarbeiter: 2,
    limit: 100,
    offset: 0,
  },
  '/analytics/zeitkarte': {
    zeitraum: { typ: 'monat', label: 'Dezember 2026', von: '2026-12-01', bis: '2026-12-31' },
    mitarbeiter: {
      user_id: admin.id,
      name: 'Rita Sachbearbeitung',
      personalnummer: '1001',
      kolonne_name: 'Verwaltung',
      rolle: 'admin',
    },
    auswaehlbare_mitarbeiter: mitarbeiterListe,
    tage: [],
    konten: [],
    retro_deltas: [],
    zusammenfassung: {
      soll_stunden: 168,
      ist_stunden: 168,
      saldo_stunden: 0,
      kumulativ_saldo_stunden: 4,
      pausen_minuten: 450,
      pausen_stunden: 7.5,
      zuschlaege_gesamt_stunden: 0,
      nacht_stunden: 0,
      sonntag_stunden: 0,
      feiertag_stunden: 0,
      urlaub_tage: 0,
      urlaub_stunden: 0,
      krank_mit_lfz_tage: 0,
      krank_mit_lfz_stunden: 0,
      krank_ohne_lfz_tage: 0,
      krank_ohne_lfz_stunden: 0,
      ueberstundenabbau_tage: 0,
      ueberstundenabbau_stunden: 0,
      sonstige_fehlzeit_tage: 0,
      sonstige_fehlzeit_stunden: 0,
      arbeitstage_anzahl: 21,
      compliance_status: 'gruen',
      lohnbuero_hinweis: 'Keine Auffälligkeiten im Zeitraum.',
    },
  },
  '/analytics/arbeitsnachweis': {
    zeitraum: { von: '2026-12-01', bis: '2026-12-17' },
    rolle_hinweis: null,
    auswaehlbare_mitarbeiter: mitarbeiterListe,
    mitarbeiter: [],
    summe: {
      mitarbeiter: 3,
      soll_stunden: 480,
      ist_stunden: 492,
      saldo_stunden: 12,
      urlaub_stunden: 0,
      krank_stunden: 16,
      nacht_stunden: 8,
      sonntag_stunden: 0,
      feiertag_stunden: 0,
      arbzg_verstoesse: 0,
      compliance_status: 'gruen',
    },
    efzg_hinweise: [],
  },
  '/analytics/feldzeit': {
    zeitraum: { von: '2026-12-01', bis: '2026-12-17' },
    auswaehlbare_mitarbeiter: mitarbeiterListe,
    bmf_aktualitaet: bmfBestaetigt,
    gps_compliance: {
      gps_buchungen_gesamt: 148,
      gruen: 132,
      gelb: 11,
      rot: 5,
      unsicher: 0,
      ohne_gps: 4,
      compliance_quote_prozent: 96.6,
      gruen_gelb_quote_prozent: 96.6,
    },
    dreimonatsfrist_warnungen: [
      {
        user_id: 'u-1',
        name: 'Stefan Stempel',
        auftrag_id: 'auf-1',
        auftrag_name: 'B-2418 · Großbaustelle Lindenstraße 12',
        erste_taetigkeit: '2026-09-12',
        ablauf_datum: '2026-12-12',
        frist_abgelaufen: true,
        tage_bis_ablauf: -5,
        vma_steuerpflichtig_ab: '2026-12-13',
      },
      {
        user_id: 'u-2',
        name: 'Monika Meier',
        auftrag_id: 'auf-2',
        auftrag_name: 'B-2430 · Sanierung Tiefgarage Hafenkai',
        erste_taetigkeit: '2026-09-28',
        ablauf_datum: '2026-12-28',
        frist_abgelaufen: false,
        tage_bis_ablauf: 11,
        vma_steuerpflichtig_ab: '2026-12-29',
      },
    ],
    mitarbeiter: [
      {
        user_id: 'u-1',
        name: 'Stefan Stempel',
        personalnummer: '1044',
        baustellenzeit_stunden: 92.5,
        fahrtzeit_bezahlt_minuten: 630,
        fahrtzeit_bezahlt_stunden: 10.5,
        fahrtzeit_unbezahlt_minuten: 180,
        fahrtzeit_unbezahlt_stunden: 3.0,
        fahrtzeit_offen_minuten: 0,
        fahrtzeit_gesamt_minuten: 810,
        fahrtzeit_gesamt_stunden: 13.5,
        fahrtanteil_prozent: 12.7,
        kilometer: 684.5,
        vma_tage_8h: 9,
        vma_tage_24h: 2,
        vma_eur: 182.0,
        uebernachtungen: 2,
        uebernachtung_eur: 230.0,
        dreimonatsfrist_warnungen_anzahl: 1,
        gps_gruen: 48,
        gps_gelb: 4,
        gps_rot: 2,
        gps_unsicher: 0,
        gps_ohne: 1,
        gps_compliance_prozent: 96.3,
      },
      {
        user_id: 'u-2',
        name: 'Monika Meier',
        personalnummer: '1087',
        baustellenzeit_stunden: 86.0,
        fahrtzeit_bezahlt_minuten: 510,
        fahrtzeit_bezahlt_stunden: 8.5,
        fahrtzeit_unbezahlt_minuten: 120,
        fahrtzeit_unbezahlt_stunden: 2.0,
        fahrtzeit_offen_minuten: 0,
        fahrtzeit_gesamt_minuten: 630,
        fahrtzeit_gesamt_stunden: 10.5,
        fahrtanteil_prozent: 10.9,
        kilometer: 512.0,
        vma_tage_8h: 7,
        vma_tage_24h: 1,
        vma_eur: 126.0,
        uebernachtungen: 1,
        uebernachtung_eur: 118.0,
        dreimonatsfrist_warnungen_anzahl: 1,
        gps_gruen: 44,
        gps_gelb: 3,
        gps_rot: 1,
        gps_unsicher: 0,
        gps_ohne: 1,
        gps_compliance_prozent: 97.9,
      },
      {
        user_id: 'u-3',
        name: 'Klaus Becker',
        personalnummer: '1042',
        baustellenzeit_stunden: 68.0,
        fahrtzeit_bezahlt_minuten: 420,
        fahrtzeit_bezahlt_stunden: 7.0,
        fahrtzeit_unbezahlt_minuten: 90,
        fahrtzeit_unbezahlt_stunden: 1.5,
        fahrtzeit_offen_minuten: 0,
        fahrtzeit_gesamt_minuten: 510,
        fahrtzeit_gesamt_stunden: 8.5,
        fahrtanteil_prozent: 11.1,
        kilometer: 418.0,
        vma_tage_8h: 5,
        vma_tage_24h: 0,
        vma_eur: 70.0,
        uebernachtungen: 0,
        uebernachtung_eur: 0.0,
        dreimonatsfrist_warnungen_anzahl: 0,
        gps_gruen: 40,
        gps_gelb: 4,
        gps_rot: 2,
        gps_unsicher: 0,
        gps_ohne: 2,
        gps_compliance_prozent: 95.7,
      },
    ],
    auftraege: [],
    summe: {
      mitarbeiter: 3,
      auftraege: 6,
      baustellenzeit_stunden: 246.5,
      fahrtzeit_bezahlt_minuten: 1560,
      fahrtzeit_bezahlt_stunden: 26.0,
      fahrtzeit_unbezahlt_minuten: 390,
      fahrtzeit_unbezahlt_stunden: 6.5,
      fahrtzeit_offen_minuten: 0,
      fahrtzeit_gesamt_minuten: 1950,
      kilometer: 1614.5,
      vma_eur: 378.0,
      uebernachtungen: 3,
      uebernachtung_eur: 348.0,
      dreimonatsfrist_warnungen: 2,
      gps_compliance_prozent: 96.6,
    },
  },
  '/analytics/betriebsstatistik': {
    zeitraum: { von: '2026-01-01', bis: '2026-12-17' },
    finanzen_sichtbar: true,
    auswaehlbare_mitarbeiter: mitarbeiterListe,
    uebersicht: {
      mitarbeiter_anzahl: 18,
      mitarbeiter_aktiv: 16,
      kalender_soll_stunden: 2688.0,
      plan_soll_stunden: 2560.0,
      einsatz_plan_stunden: 2180.0,
      schicht_plan_stunden: 380.0,
      stempel_ist_stunden: 2496.5,
      plan_ist_abweichung_stunden: -63.5,
      plan_erfuellung_prozent: 97.5,
      auftrags_ist_stunden: 2410.0,
      produktiv_stunden: 2075.0,
      unproduktiv_stunden: 335.0,
      produktivitaets_quote_prozent: 83.1,
      zeitkonto_saldo_stunden: 142.5,
      zeitkonto_rueckstellung_eur: 4987.5,
      urlaub_rest_tage: 84.5,
      urlaub_rueckstellung_eur: 15210.0,
      rueckstellung_gesamt_eur: 20197.5,
    },
    kolonnen: [
      {
        kolonne_id: 'kol-1',
        name: 'Kolonne Nord – Hochbau',
        mitarbeiter_anzahl: 7,
        kalender_soll_stunden: 1092.0,
        plan_soll_stunden: 1040.0,
        stempel_ist_stunden: 1068.5,
        plan_ist_abweichung_stunden: 28.5,
        plan_erfuellung_prozent: 102.7,
        auftrags_ist_stunden: 1032.0,
        produktiv_stunden: 904.0,
        unproduktiv_stunden: 128.0,
        produktivitaets_quote_prozent: 87.6,
      },
      {
        kolonne_id: 'kol-2',
        name: 'Kolonne Süd – Tiefbau',
        mitarbeiter_anzahl: 6,
        kalender_soll_stunden: 936.0,
        plan_soll_stunden: 896.0,
        stempel_ist_stunden: 841.0,
        plan_ist_abweichung_stunden: -55.0,
        plan_erfuellung_prozent: 93.9,
        auftrags_ist_stunden: 814.0,
        produktiv_stunden: 675.0,
        unproduktiv_stunden: 139.0,
        produktivitaets_quote_prozent: 82.9,
      },
      {
        kolonne_id: 'kol-3',
        name: 'Service & Kundendienst',
        mitarbeiter_anzahl: 5,
        kalender_soll_stunden: 660.0,
        plan_soll_stunden: 624.0,
        stempel_ist_stunden: 587.0,
        plan_ist_abweichung_stunden: -37.0,
        plan_erfuellung_prozent: 94.1,
        auftrags_ist_stunden: 564.0,
        produktiv_stunden: 496.0,
        unproduktiv_stunden: 68.0,
        produktivitaets_quote_prozent: 87.9,
      },
    ],
    monatsverlauf: [],
  },
  '/analytics/dsgvo-konformitaet': {
    stichtag: '2026-12-17',
    ampel: 'gelb',
    score_prozent: 84,
    gps_einwilligungen: {
      aktive_mitarbeiter: 18,
      gps_addon_aktiv: true,
      gps_modus: 'optional',
      erteilt_aktiv: 17,
      widerrufen: 0,
      verweigert: 1,
      ohne_einwilligung: 0,
      quote_prozent: 94.4,
    },
    loeschantraege_art17: {
      gesamt: 13,
      offen: 2,
      ueberfaellig_30_tage: 1,
      abgeschlossen: 11,
      frist_tage: 30,
    },
    vorfaelle_art33_34: {
      gesamt: 1,
      offen: 0,
      frist_72h_ueberschritten: 0,
      hohes_risiko_ohne_betroffenen_info: 0,
      frist_stunden: 72,
    },
    foto_einwilligungen: {
      mitarbeiter_mit_foto: 14,
      mit_einwilligung: 14,
      ohne_einwilligung: 0,
      quote_prozent: 100.0,
    },
    zweitmonitor_pin_hygiene: {
      pin_gesetzt: true,
      geraete_gesamt: 5,
      geraete_aktiv: 4,
      geraete_abgelaufen: 0,
      geraete_ohne_ablaufdatum: 0,
      ungenutzt_ueber_90_tage: 1,
      hinweis: '1 Kiosk-Gerät seit >90 Tagen inaktiv — Token-Bereinigung empfohlen.',
    },
    aufbewahrungsfristen: {
      gps_retention_days: 90,
      ausgetretene_gesamt: 6,
      ausgetreten_ueber_3_jahre_aktiv_oder_unpseudonymisiert: 1,
    },
    kategorien: [
      {
        kategorie: 'GPS-Tracking Einwilligungen',
        artikel: 'Art. 6 / Art. 7 DSGVO',
        status: 'gruen',
        kennzahl: '94,4 %',
        zielwert: '>= 90 % dokumentiert',
        problem_anzahl: 0,
        hinweis: '17 aktiv erteilt, 1 dokumentierter Widerspruch ohne Ortung.',
      },
      {
        kategorie: 'Betroffenen-Löschanträge',
        artikel: 'Art. 17 DSGVO',
        status: 'rot',
        kennzahl: '2 offen (1 >30d)',
        zielwert: '0 überfällig (>30 Tage)',
        problem_anzahl: 1,
        hinweis: 'Ein Löschantrag hat die 30-Tage-Bearbeitungsfrist überschritten.',
      },
      {
        kategorie: 'Datenpannen & Meldefristen',
        artikel: 'Art. 33 / Art. 34 DSGVO',
        status: 'gruen',
        kennzahl: '0 offen',
        zielwert: '0 über 72h-Frist',
        problem_anzahl: 0,
        hinweis: 'Alle dokumentierten Vorfälle fristgerecht abgeschlossen.',
      },
      {
        kategorie: 'Mitarbeiterfotos & Ausweise',
        artikel: 'Art. 7 / § 26 BDSG',
        status: 'gruen',
        kennzahl: '100 %',
        zielwert: '100 % Einwilligung',
        problem_anzahl: 0,
        hinweis: 'Alle 14 hinterlegten Profilfotos besitzen eine gültige Einwilligung.',
      },
      {
        kategorie: 'Aufbewahrungsfristen & Zweitmonitor-PIN',
        artikel: 'Art. 5 Abs. 1 lit. e DSGVO',
        status: 'gelb',
        kennzahl: '1 Altdatensatz >3J',
        zielwert: '0 unpseudonymisiert >3J',
        problem_anzahl: 1,
        hinweis: 'Zweitmonitor-PIN aktiv; 1 ausgetretener Datensatz >3 Jahre zur Pseudonymisierung markiert.',
      },
    ],
    summe: {
      kategorien_gesamt: 5,
      gruen: 3,
      gelb: 1,
      rot: 1,
      offene_risiken: 2,
    },
  },
  '/analytics/fehlzeiten': {
    zeitraum: { von: '2026-01-01', bis: '2026-12-17' },
    kategorie: 'alle',
    auswaehlbare_mitarbeiter: mitarbeiterListe,
    mitarbeiter: [
      {
        user_id: 'u-3',
        name: 'Klaus Becker',
        personalnummer: '1042',
        soll_stunden: 1920,
        urlaub_tage: 18,
        urlaub_stunden: 144,
        krank_lfz_tage: 42,
        krank_lfz_stunden: 336,
        krank_ohne_lfz_tage: 7,
        krank_ohne_lfz_stunden: 56,
        fza_tage: 2,
        fza_stunden: 16,
        sonstige_tage: 0,
        sonstige_stunden: 0,
        krank_episoden: 2,
        gesamt_tage: 69,
        gesamt_stunden: 552,
        krank_quote_prozent: 20.4,
        ausfall_quote_prozent: 28.8,
        bradford_faktor: 196,
      },
      {
        user_id: 'u-1',
        name: 'Stefan Stempel',
        personalnummer: '1044',
        soll_stunden: 1920,
        urlaub_tage: 24,
        urlaub_stunden: 192,
        krank_lfz_tage: 6,
        krank_lfz_stunden: 48,
        krank_ohne_lfz_tage: 0,
        krank_ohne_lfz_stunden: 0,
        fza_tage: 4,
        fza_stunden: 32,
        sonstige_tage: 1,
        sonstige_stunden: 8,
        krank_episoden: 2,
        gesamt_tage: 35,
        gesamt_stunden: 280,
        krank_quote_prozent: 2.5,
        ausfall_quote_prozent: 14.6,
        bradford_faktor: 24,
      },
    ],
    zeitreihe: [
      { label: 'Jul', urlaub_tage: 12, krank_tage: 4, fza_tage: 1, sonstige_tage: 0 },
      { label: 'Aug', urlaub_tage: 18, krank_tage: 3, fza_tage: 2, sonstige_tage: 0 },
      { label: 'Sep', urlaub_tage: 6, krank_tage: 5, fza_tage: 1, sonstige_tage: 1 },
      { label: 'Okt', urlaub_tage: 4, krank_tage: 8, fza_tage: 1, sonstige_tage: 0 },
      { label: 'Nov', urlaub_tage: 2, krank_tage: 22, fza_tage: 0, sonstige_tage: 0 },
      { label: 'Dez', urlaub_tage: 0, krank_tage: 13, fza_tage: 1, sonstige_tage: 0 },
    ],
    efzg_ueberwachung: {
      stichtag: '2026-12-17',
      schwelle_kalendertage: 42,
      rollierendes_fenster_monate: 12,
      warnung_ab_rest_tagen: 7,
      mitarbeiter: [
        {
          user_id: 'u-3',
          name: 'Klaus Becker',
          personalnummer: '1042',
          status: 'ueberschritten',
          aktuell_krank: true,
          aktuelle_strecke_tage: 49,
          aktuelle_strecke_von: '2026-10-30',
          aktuelle_strecke_bis: '2026-12-17',
          kumulierte_tage_12m: 52,
          massgebliche_tage: 49,
          rest_lfz_tage: 0,
          tage_ueber_lfz: 7,
          lfz_ueberschritten: true,
          uebergang_k_zu_k0_datum: '2026-12-11',
          uebergang_typ: 'erreicht',
          offene_umstellung_k_zu_k0: true,
          episoden_12m: 2,
          hinweis: 'EFZG-6-Wochen-Grenze überschritten: ab 2026-12-11 Umstellung K -> K0 prüfen.',
        },
        {
          user_id: 'u-2',
          name: 'Monika Meier',
          personalnummer: '1087',
          status: 'kritisch',
          aktuell_krank: true,
          aktuelle_strecke_tage: 38,
          aktuelle_strecke_von: '2026-11-10',
          aktuelle_strecke_bis: '2026-12-17',
          kumulierte_tage_12m: 38,
          massgebliche_tage: 38,
          rest_lfz_tage: 4,
          tage_ueber_lfz: 0,
          lfz_ueberschritten: false,
          uebergang_k_zu_k0_datum: '2026-12-21',
          uebergang_typ: 'prognose',
          offene_umstellung_k_zu_k0: false,
          episoden_12m: 1,
          hinweis: 'Nur noch 4 Kalendertage bis zum Ende der Lohnfortzahlung (Prognose 2026-12-21).',
        },
      ],
      summe: {
        ueberwacht_mitarbeiter: 2,
        ueberschritten: 1,
        kritisch: 1,
        umstellung_noetig: 1,
        aktuell_krank: 2,
      },
    },
    summe: {
      mitarbeiter: 2,
      urlaub_tage: 42,
      krank_lfz_tage: 48,
      krank_ohne_lfz_tage: 7,
      fza_tage: 6,
      sonstige_tage: 1,
      gesamt_tage: 104,
      krank_quote_prozent: 11.5,
      ausfall_quote_prozent: 21.7,
    },
  },
};

function leistungsnachweisAntwort(perspektive) {
  if (perspektive === 'mitarbeiter') {
    return {
      zeitraum: { von: '2026-12-01', bis: '2026-12-17' },
      perspektive: 'mitarbeiter',
      bereich: 'laufend',
      modus: 'detail',
      finanzen_sichtbar: true,
      bmf_aktualitaet: bmfBestaetigt,
      auswaehlbare_mitarbeiter: mitarbeiterListe,
      mitarbeiter: [
        {
          user_id: 'u-1',
          name: 'Stefan Stempel',
          personalnummer: '1044',
          kolonne_name: 'Kolonne Nord – Hochbau',
          auftraege_anzahl: 2,
          buchungen_anzahl: 14,
          ist_stunden: 96.0,
          produktiv_stunden: 85.5,
          unproduktiv_stunden: 10.5,
          produktivitaet_prozent: 89.1,
          fahrtzeit_stunden: 10.5,
          kilometer: 684.5,
          vma_eur: 182.0,
          uebernachtungen: 2,
          uebernachtung_eur: 230.0,
          soll_stunden: 92.0,
          arbeitszeit_ist_stunden: 96.0,
          saldo_stunden: 4.0,
          ueberstunden_stunden: 4.0,
          lohnkosten_eur: 3360.0,
          auftraege: [
            {
              auftrag_id: 'auf-1',
              nummer: 'B-2418',
              name: 'Dachsanierung Kita',
              kunde: 'Stadt Musterstadt',
              ist_stunden: 62.0,
              produktiv_stunden: 56.0,
              unproduktiv_stunden: 6.0,
              fahrtzeit_stunden: 6.5,
              kilometer: 420.0,
              vma_eur: 112.0,
              uebernachtungen: 1,
              uebernachtung_eur: 115.0,
              lohnkosten_eur: 2170.0,
              buchungen_anzahl: 9,
            },
            {
              auftrag_id: 'auf-2',
              nummer: 'B-2430',
              name: 'Sanierung Tiefgarage',
              kunde: 'Hafenbau AG',
              ist_stunden: 34.0,
              produktiv_stunden: 29.5,
              unproduktiv_stunden: 4.5,
              fahrtzeit_stunden: 4.0,
              kilometer: 264.5,
              vma_eur: 70.0,
              uebernachtungen: 1,
              uebernachtung_eur: 115.0,
              lohnkosten_eur: 1190.0,
              buchungen_anzahl: 5,
            },
          ],
        },
        {
          user_id: 'u-2',
          name: 'Monika Meier',
          personalnummer: '1087',
          kolonne_name: 'Kolonne Süd – Tiefbau',
          auftraege_anzahl: 1,
          buchungen_anzahl: 11,
          ist_stunden: 86.0,
          produktiv_stunden: 77.5,
          unproduktiv_stunden: 8.5,
          produktivitaet_prozent: 90.1,
          fahrtzeit_stunden: 8.5,
          kilometer: 512.0,
          vma_eur: 126.0,
          uebernachtungen: 1,
          uebernachtung_eur: 118.0,
          soll_stunden: 88.0,
          arbeitszeit_ist_stunden: 86.0,
          saldo_stunden: -2.0,
          ueberstunden_stunden: 0,
          lohnkosten_eur: 3010.0,
          auftraege: [
            {
              auftrag_id: 'auf-2',
              nummer: 'B-2430',
              name: 'Sanierung Tiefgarage',
              kunde: 'Hafenbau AG',
              ist_stunden: 86.0,
              produktiv_stunden: 77.5,
              unproduktiv_stunden: 8.5,
              fahrtzeit_stunden: 8.5,
              kilometer: 512.0,
              vma_eur: 126.0,
              uebernachtungen: 1,
              uebernachtung_eur: 118.0,
              lohnkosten_eur: 3010.0,
              buchungen_anzahl: 11,
            },
          ],
        },
      ],
      summe: {
        mitarbeiter: 2,
        auftraege_zuordnungen: 3,
        ist_stunden: 182.0,
        produktiv_stunden: 163.0,
        unproduktiv_stunden: 19.0,
        produktivitaet_prozent: 89.6,
        fahrtzeit_stunden: 19.0,
        kilometer: 1196.5,
        vma_eur: 308.0,
        uebernachtungen: 3,
        uebernachtung_eur: 348.0,
        ueberstunden_stunden: 4.0,
        lohnkosten_eur: 6370.0,
      },
    };
  }
  return {
    zeitraum: { von: '2026-12-01', bis: '2026-12-17' },
    bereich: 'laufend',
    modus: 'detail',
    finanzen_sichtbar: true,
    bmf_aktualitaet: bmfBestaetigt,
    auswaehlbare_mitarbeiter: mitarbeiterListe,
    auftraege: [
      {
        auftrag_id: 'auf-1',
        nummer: 'B-2418',
        name: 'Dachsanierung Kita',
        kunde: 'Stadt Musterstadt',
        status: 'aktiv',
        typ: 'baustelle',
        kolonne_name: 'Kolonne Nord – Hochbau',
        budget_stunden: 120,
        ist_stunden: 62.0,
        produktiv_stunden: 56.0,
        unproduktiv_stunden: 6.0,
        produktivitaet_prozent: 90.3,
        rest_stunden: 58.0,
        auslastung_prozent: 51.7,
        soll_ist_status: 'im_plan',
        buchungen_anzahl: 9,
        regieberichte_gesamt: 3,
        regieberichte_signiert: 3,
        vma_eur: 112.0,
        uebernachtungen: 1,
        uebernachtung_eur: 115.0,
        kilometer: 420.0,
      },
    ],
    summe: {
      auftraege: 1,
      budget_stunden: 120,
      ist_stunden: 62.0,
      produktiv_stunden: 56.0,
      unproduktiv_stunden: 6.0,
      produktivitaet_prozent: 90.3,
      vma_eur: 112.0,
      uebernachtung_eur: 115.0,
      lohnkosten_eur: null,
    },
  };
}

const browser = await chromium.launch({ headless: true, args: ['--mute-audio'] });
const seitenfehler = [];
const konsolenfehler = [];
const fehlerhafteAufrufe = [];
const unbelegtePfade = new Set();

async function neuerKontext({ viewport, colorMode, scale = 1 }) {
  const context = await browser.newContext({
    viewport,
    baseURL: base,
    serviceWorkers: 'block',
    deviceScaleFactor: scale,
  });

  await context.route('**/api/v1/**', async (route) => {
    const url = new URL(route.request().url());
    const pfad = url.pathname.replace('/api/v1', '');
    let antwort = statischeDaten[pfad];
    if (pfad === '/auth/me') antwort = admin;
    if (pfad === '/analytics/leistungsnachweis') {
      antwort = leistungsnachweisAntwort(url.searchParams.get('perspektive'));
    }
    if (pfad === '/vma/aktualitaet') antwort = bmfBestaetigt;
    if (antwort === undefined) {
      unbelegtePfade.add(pfad);
      antwort = [];
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(antwort),
    });
  });

  await context.addInitScript(
    ({ u, mode }) => {
      localStorage.setItem('timestamps_access_token', 'visual-proof-token');
      localStorage.setItem(
        'auth-storage',
        JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 })
      );
      localStorage.setItem('timestamps_color_mode', mode);
    },
    { u: admin, mode: colorMode }
  );

  const page = await context.newPage();
  page.on('pageerror', (err) => seitenfehler.push(String(err)));
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      konsolenfehler.push(`${page.url()} :: ${msg.text()}`);
    }
  });
  page.on('response', (res) => {
    if (res.url().includes('/api/v1/') && res.status() >= 400) {
      fehlerhafteAufrufe.push(`${res.status()} ${res.url()}`);
    }
  });
  return { context, page };
}

async function pruefeLayoutUndModus(page, expectedTheme, isMobile) {
  const info = await page.evaluate(() => {
    const doc = document.documentElement;
    const tablist = document.querySelector('[role="tablist"]');
    const tabRects = tablist
      ? [...tablist.querySelectorAll('[role="tab"]')].map((el) => el.getBoundingClientRect().top)
      : [];
    const distinctRows = new Set(tabRects.map((t) => Math.round(t))).size;
    return {
      theme: doc.getAttribute('data-theme'),
      scrollWidth: doc.scrollWidth,
      clientWidth: doc.clientWidth,
      tablistClass: tablist?.className ?? '',
      distinctTabRows: distinctRows,
    };
  });
  if (info.theme !== expectedTheme) {
    throw new Error(`Expected data-theme=${expectedTheme}, got ${info.theme}`);
  }
  if (info.scrollWidth > info.clientWidth) {
    throw new Error(`Horizontal overflow detected: scrollWidth=${info.scrollWidth} > clientWidth=${info.clientWidth}`);
  }
  if (!info.tablistClass.includes('flex-wrap') || !info.tablistClass.includes('gap-1')) {
    throw new Error(`TabBar missing flex-wrap gap-1: ${info.tablistClass}`);
  }
  if (isMobile && info.distinctTabRows < 2) {
    throw new Error(`Expected mobile TabBar to wrap across >=2 rows, got ${info.distinctTabRows}`);
  }
}

const desktop = { width: 1440, height: 900 };
const mobile = { width: 390, height: 844 };

try {
  // 1) Feldzeit — Desktop Light 1440x900
  {
    const { context, page } = await neuerKontext({ viewport: desktop, colorMode: 'light' });
    await page.goto('/auswertung');
    await page.getByTestId('analytics-tab-feldzeit').click();
    await page.getByTestId('feldzeit-panel').waitFor();
    await page.getByText('VMA 3-Monats-Frist-Warnung').waitFor();
    await page.getByTestId('feldzeit-panel').locator('table').getByText('Stefan Stempel').waitFor();
    await page.waitForTimeout(400);
    await pruefeLayoutUndModus(page, 'light', false);
    await page.screenshot({
      path: `${ziel}/analytics-enterprise-feldzeit-desktop-light.png`,
      fullPage: true,
    });
    await context.close();
  }

  // 2) Betriebsstatistik — Desktop Dark 1440x900
  {
    const { context, page } = await neuerKontext({ viewport: desktop, colorMode: 'dark' });
    await page.goto('/auswertung');
    await page.getByTestId('analytics-tab-betriebsstatistik').click();
    await page.getByTestId('betriebsstatistik-panel').waitFor();
    await page.getByText('Kolonne Nord – Hochbau').waitFor();
    await page.waitForTimeout(400);
    await pruefeLayoutUndModus(page, 'dark', false);
    await page.screenshot({
      path: `${ziel}/analytics-enterprise-betriebsstatistik-desktop-dark.png`,
      fullPage: true,
    });
    await context.close();
  }

  // 3) DSGVO-Audit — Desktop Light 1440x900
  {
    const { context, page } = await neuerKontext({ viewport: desktop, colorMode: 'light' });
    await page.goto('/auswertung');
    await page.getByTestId('analytics-tab-dsgvo').click();
    await page.getByTestId('dsgvo-konformitaet-panel').waitFor();
    await page.getByText('DSGVO-Konformitätsauswertung').waitFor();
    await page.getByText('Betroffenen-Löschanträge').waitFor();
    await page.waitForTimeout(400);
    await pruefeLayoutUndModus(page, 'light', false);
    await page.screenshot({
      path: `${ziel}/analytics-enterprise-dsgvo-desktop-light.png`,
      fullPage: true,
    });
    await context.close();
  }

  // 4) Leistungsnachweis -> Nach Mitarbeiter — Mobile 390x844
  {
    const { context, page } = await neuerKontext({ viewport: mobile, colorMode: 'light', scale: 2 });
    await page.goto('/auswertung');
    await page.getByTestId('analytics-tab-leistungsnachweis').click();
    await page.getByTestId('ln-perspektive-mitarbeiter').click();
    await page.getByTestId('leistungsnachweis-mitarbeiter-liste').waitFor();
    await page.getByText('B-2418 · Dachsanierung Kita').waitFor();
    await page.waitForTimeout(400);
    await pruefeLayoutUndModus(page, 'light', true);
    await page.screenshot({
      path: `${ziel}/analytics-enterprise-leistungsnachweis-ma-mobile.png`,
      fullPage: true,
    });
    await context.close();
  }

  // 5) Fehlzeiten inkl. EFZG >42d K->K0-Banner — Mobile 390x844
  {
    const { context, page } = await neuerKontext({ viewport: mobile, colorMode: 'light', scale: 2 });
    await page.goto('/auswertung');
    await page.getByTestId('analytics-tab-fehlzeiten').click();
    await page.getByTestId('fehlzeiten-panel').waitFor();
    await page.getByTestId('efzg-ueberwachung-banner').waitFor();
    await page.getByText('K→K0: 2026-12-11').waitFor();
    await page.waitForTimeout(400);
    await pruefeLayoutUndModus(page, 'light', true);
    await page.screenshot({
      path: `${ziel}/analytics-enterprise-fehlzeiten-efzg-mobile.png`,
      fullPage: true,
    });
    await context.close();
  }

  // 6) Gesamtübersicht (#64: kein interner Entwicklertext, Tab-data-testid vorhanden) — Desktop Light/Dark & Mobile
  for (const cfg of [
    { name: 'desktop-light', viewport: desktop, colorMode: 'light', isMobile: false, scale: 1 },
    { name: 'desktop-dark', viewport: desktop, colorMode: 'dark', isMobile: false, scale: 1 },
    { name: 'mobile', viewport: mobile, colorMode: 'light', isMobile: true, scale: 2 },
  ]) {
    const { context, page } = await neuerKontext({
      viewport: cfg.viewport,
      colorMode: cfg.colorMode,
      scale: cfg.scale,
    });
    await page.goto('/auswertung');
    await page.getByTestId('analytics-tab-uebersicht').click();
    await page.getByText('Zuschläge & Pausen').waitFor();
    await page.locator(':text("Stefan Stempel"):visible').first().waitFor();
    await page.waitForTimeout(300);
    const bodyText = await page.locator('body').innerText();
    for (const verboten of [
      'Ollama',
      'Gemma',
      'Halluzination',
      'GoBD-Tabellen',
      '/api/v1/analytics/',
      'Auswertungs-Portfolio nach Unternehmens-Perspektive',
    ]) {
      if (bodyText.includes(verboten)) {
        throw new Error(`Interner Entwicklertext in Gesamtübersicht (${cfg.name}) gefunden: ${verboten}`);
      }
    }
    if ((await page.locator('[data-testid="zielgruppen-portfolio-card"]').count()) > 0) {
      throw new Error(`ZielgruppenPortfolioCard in Gesamtübersicht (${cfg.name}) gefunden`);
    }
    await pruefeLayoutUndModus(page, cfg.colorMode, cfg.isMobile);
    await page.screenshot({
      path: `${ziel}/analytics-gesamtuebersicht-${cfg.name}.png`,
      fullPage: true,
    });
    await context.close();
  }
} finally {
  await browser.close();
}

if (seitenfehler.length > 0) throw new Error(`Page errors: ${seitenfehler.join(' | ')}`);
if (konsolenfehler.length > 0) throw new Error(`Console errors: ${konsolenfehler.join(' | ')}`);
if (fehlerhafteAufrufe.length > 0) throw new Error(`API >=400: ${fehlerhafteAufrufe.join(' | ')}`);
if (unbelegtePfade.size > 0) throw new Error(`Unpatched API paths: ${[...unbelegtePfade].join(', ')}`);

console.log('Visual Proof OK:', ziel);
