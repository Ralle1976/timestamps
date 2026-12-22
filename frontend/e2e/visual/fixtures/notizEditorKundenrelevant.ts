/**
 * Mock-API und Helfer für den Notiz-Editor-Proof der laufenden Buchung (#95).
 * Alle Antworten werden im Browser-Kontext beantwortet; kein Backend, keine
 * Produktivdaten. Start, Wechsel und PATCH schreiben in denselben Zustand wie
 * das Backend (zeitbuchung_repo.create / set_notiz), damit prüfbar ist, welches
 * Feld eine Korrektur tatsächlich erreicht.
 */
import { type Page } from '@playwright/test';

export const TENANT = '87654321-4321-4321-4321-210987654321';
export const PANEL = '[data-tour="auftrag-panel"]';
export const KUNDENNOTIZ = 'Heizkörper im 2. OG entlüftet und gewartet';
const AUFTRAG_NORD = 'a0000000-0000-0000-0000-000000000001';
const AUFTRAG_KLINIKUM = 'a0000000-0000-0000-0000-000000000002';

const AUFTRAEGE = [
  { id: AUFTRAG_NORD, name: 'Baustelle Nord', nummer: 'P-2001', typ: 'kunde', is_active: true, status: 'aktiv' },
  { id: AUFTRAG_KLINIKUM, name: 'Wartung Klinikum', nummer: 'P-2002', typ: 'kunde', is_active: true, status: 'aktiv' },
];

function AUFTRAG_NAME(auftragId: string): 'Baustelle Nord' | 'Wartung Klinikum' {
  return AUFTRAEGE.find((a) => a.id === auftragId)?.name === 'Wartung Klinikum'
    ? 'Wartung Klinikum'
    : 'Baustelle Nord';
}

const BRANCHEN_FLAGS = {
  preset: 'bau_handwerk',
  preset_name: 'Bau & Handwerk',
  flags: {
    kolonnen: true, maschinen: true, gaeb: true, schichtplan: true, stempeluhr: true,
    stundenzettel: true, kiosk: true, zertifikate: true, auftragsbuchung: true,
  },
  ueberschrieben: {},
  auswahl_offen: false,
};

const VMA_STAND = {
  status: 'bestaetigt', bezugsdatum: '2026-12-08', bezugsjahr: 2026, bestaetigt: true, geladen: true,
  veraltet: false, warnung: '', hinweis: 'BMF-Stand bestätigt', stand_jahr: 2026, bmf_schreiben_datum: '2025-12-05',
  stand_datum: '2026-01-01', gueltig_ab: '2026-01-01', quelle_url: null, quelle_hinweis: 'Standard',
  quelle_typ: 'fixture', kennung: '2026-01', pruefsumme: 'abc123', bestaetigt_am: '2026-01-02T10:00:00Z',
  bestaetigt_von: 'Admin', jahre: [], abschnitte: [], fallback: false,
};

export const MA = (erfassungsmodus: string): Record<string, unknown> => ({
  id: '12345678-1234-1234-1234-123456789012', email: 'lukas@bau.example', vorname: 'Lukas', nachname: 'Becker',
  rolle: 'mitarbeiter', erfassungsmodus, tenant_id: TENANT, erfasst_eigene_zeit: true,
  kolonne_id: null, kolonnen: [],
});

export interface Zustand {
  user: Record<string, unknown>;
  branding: Record<string, unknown>;
  /** Laufende Buchung (höchstens eine je Mitarbeiter). */
  aktiv: Record<string, unknown>[];
  startPayloads: Record<string, unknown>[];
  wechselPayloads: Record<string, unknown>[];
  patchPayloads: Record<string, unknown>[];
  patchStatus: number;
  patchDetail: unknown;
  seitenfehler: string[];
  /** Wie im Backend bekommt jede gestartete Buchung eine eigene ID. */
  buchungsNr: number;
}

export function neuerZustand(user: Record<string, unknown> = MA('auftragsbezogen')): Zustand {
  return {
    user,
    branding: { theme_preset: 'buero_smaragd', brand_accent_hex: null, brand_name_override: null, ui_variant: 'saas_modern' },
    aktiv: [],
    startPayloads: [],
    wechselPayloads: [],
    patchPayloads: [],
    patchStatus: 200,
    patchDetail: null,
    seitenfehler: [],
    buchungsNr: 1,
  };
}

/** Lokaler ISO-Zeitstempel mit Offset für heute, `stunde`:30 Uhr. */
function iso(stunde: number): string {
  const d = new Date();
  d.setHours(stunde, 30, 0, 0);
  const offset = -d.getTimezoneOffset();
  const pad = (n: number) => String(Math.abs(n)).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:00`
    + `${offset >= 0 ? '+' : '-'}${pad(Math.floor(Math.abs(offset) / 60))}:${pad(offset % 60)}`;
}

/** Wie zeitbuchung_repo.create: Legacy-notiz landet nie in der Kundennotiz, Fail-safe immer in intern_notiz. */
export function laufendeBuchung(
  auftrag: 'Baustelle Nord' | 'Wartung Klinikum',
  start: Record<string, unknown> = {},
): Record<string, unknown> {
  const id = AUFTRAEGE.find((a) => a.name === auftrag)?.id ?? '';
  const intern = start.intern_notiz ?? (start.kunden_leistungsbeschreibung === undefined ? start.notiz : null);
  return {
    id: 'zb-1', tenant_id: TENANT, user_id: 'u-1', auftrag_id: id || null,
    auftrag_name: auftrag, leistung_name: null,
    start_zeit: iso(9), notiz: start.notiz ?? intern ?? null, intern_notiz: intern ?? null,
    kunden_leistungsbeschreibung: start.kunden_leistungsbeschreibung ?? null,
    ist_produktiv: true, ist_bezahlt: true, is_storniert: false, created_at: iso(9),
  };
}

/** Start und Wechsel legen wie das Backend eine neue Buchung mit eigener ID an. */
function starteBuchung(z: Zustand, payload: Record<string, unknown>): Record<string, unknown>[] {
  z.aktiv = [
    { ...laufendeBuchung(AUFTRAG_NAME(String(payload.auftrag_id ?? '')), payload), id: `zb-${z.buchungsNr++}` },
  ];
  return z.aktiv;
}

export async function einloggen(
  page: Page,
  z: Zustand,
  modus: 'light' | 'dark' = 'light',
): Promise<void> {
  await page.addInitScript(
    ({ u, b, m, t }) => {
      localStorage.setItem('timestamps_access_token', 'visual-proof-token');
      localStorage.setItem('auth-storage', JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }));
      localStorage.setItem('timestamps_color_mode', m);
      localStorage.setItem(`timestamps_tenant_branding:${t}`, JSON.stringify(b));
    },
    { u: z.user, b: z.branding, m: modus, t: TENANT },
  );
}

export async function installApi(page: Page, z: Zustand): Promise<void> {
  await page.route('**/api/v1/**', (route) => {
    const req = route.request();
    const pfad = new URL(req.url()).pathname.replace('/api/v1', '');
    const methode = req.method();
    const json = (data: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(data) });

    if (methode === 'OPTIONS') return json({}, 204);
    if (pfad === '/auth/me') return json(z.user);
    if (pfad === '/auth/demo-status') return json({ demo_mode: false, sandbox_active: false });
    if (pfad === '/branding' || pfad === '/settings/branding') return json(z.branding);
    if (pfad === '/branchen/einstellungen') return json(BRANCHEN_FLAGS);
    if (pfad === '/gps/policy') {
      return json({
        gps_addon_aktiv: false, gps_modus: 'aus', effective_enabled: false, default_radius_green_m: 150,
        default_radius_yellow_m: 300, max_accuracy_m: 100, can_view_own_map: false, can_view_team_map: false,
      });
    }
    if (pfad === '/zeiterfassung/meine/status') {
      return json({
        erfasst_eigene_zeit: true, darf_stempeln: true, ist_readonly: false, status: 'ruht',
        letzter_eintrag_typ: null, letzter_eintrag_am: null, heute_eintraege: 0,
      });
    }
    if (pfad === '/zeiterfassung/server-zeit') {
      return json({
        server_utc: new Date().toISOString(), timezone: 'Europe/Berlin', offset_minutes: 60,
        dst_active: false, lokale_zeit: iso(9), wochentag: 'Donnerstag', sommerzeit: false,
        zeitzone_kuerzel: 'CET', jahreszeit_label: 'Winterzeit',
      });
    }
    if (pfad === '/zeitbuchungen/aktiv') return json(z.aktiv);
    if (pfad === '/zeitbuchungen' && methode === 'POST') {
      z.startPayloads.push(req.postDataJSON() as Record<string, unknown>);
      return json(starteBuchung(z, z.startPayloads[z.startPayloads.length - 1]));
    }
    if (pfad === '/zeitbuchungen/umstempeln' && methode === 'POST') {
      z.wechselPayloads.push(req.postDataJSON() as Record<string, unknown>);
      return json(starteBuchung(z, z.wechselPayloads[z.wechselPayloads.length - 1]));
    }
    if (/^\/zeitbuchungen\/[^/]+$/.test(pfad) && methode === 'PATCH') {
      const payload = req.postDataJSON() as Record<string, unknown>;
      z.patchPayloads.push(payload);
      if (z.patchStatus !== 200) return json({ detail: z.patchDetail }, z.patchStatus);
      // Wie zeitbuchung_repo.set_notiz: nur gesendete Felder ändern sich.
      const alt = z.aktiv[0] ?? laufendeBuchung('Baustelle Nord');
      const intern = 'intern_notiz' in payload ? (payload.intern_notiz || null) : alt.intern_notiz ?? null;
      const naechste = {
        ...alt,
        intern_notiz: intern,
        kunden_leistungsbeschreibung:
          'kunden_leistungsbeschreibung' in payload
            ? payload.kunden_leistungsbeschreibung || null
            : alt.kunden_leistungsbeschreibung ?? null,
      };
      if ('intern_notiz' in payload && !('notiz' in payload)) naechste.notiz = intern;
      if ('notiz' in payload) naechste.notiz = payload.notiz || null;
      z.aktiv = [naechste];
      return json(naechste);
    }
    if (pfad === '/auftraege' && methode === 'GET') return json(AUFTRAEGE);
    if (/^\/auftraege\/[^/]+\/leistungen$/.test(pfad)) return json([]);
    if (/^\/aussendienst\/buchungen\/[^/]+(\/vorschlag)?$/.test(pfad)) return json(null);
    if (pfad === '/vma/aktualitaet') return json(VMA_STAND);
    if (pfad === '/aussendienst/vma-pauschalen') {
      return json({
        bmf_aktualitaet: VMA_STAND,
        version: { kennung: '2026-01', gueltig_ab: '2026-01-01', stand_datum: '2026-01-01', quelle_hinweis: 'Standard', ist_standard: true },
        pauschalen: [], versionen: [], bestaetigungen: [], quelle_konfiguriert: false,
      });
    }
    if (pfad === '/zeiterfassung/history') return json([]);
    if (pfad === '/kolonnen' || pfad === '/teams' || pfad === '/mitarbeiter' || pfad === '/kalender/mitarbeiter') {
      return json([]);
    }
    return json({});
  });
  page.on('pageerror', (fehler) => z.seitenfehler.push(fehler.message.slice(0, 300)));
}
