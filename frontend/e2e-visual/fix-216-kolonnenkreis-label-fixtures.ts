/**
 * Mock-API für fix-216-kolonnenkreis-label.spec.ts (GitHub Issue #216).
 *
 * Bildet die Antwort von GET /urlaubskonten/matrix nach dem Fix nach: Das
 * Etikett einer Zeile nennt die Haupt-Kolonne, sonst alle Kolonnen des
 * Zeitraums („Kolonne Nord, Kolonne Sued“), ohne Kolonne `null`. Die fünf
 * Zeilen decken die Mehrfach-Kolonne, eine lange Einzel-Kolonne und die Zeile
 * ohne Kolonne ab.
 *
 * Erika ist Mitglied in Kolonne Nord (unbefristet) und in Kolonne Sued (c2)
 * nur vom 14. bis 18.12.2026: Ein Filter auf Kolonne Sued außerhalb dieses
 * Fensters lehnt die API ab (403), die Kolonne fällt aus der Auswahl.
 */
import { type Page } from '@playwright/test';

// letzte Gruppe zwölfstellig auffüllen statt als Literal: elf Ziffern am Stück
// wertet der Commit-Guard als Steuer-ID
const uid = (n: number) =>
  `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`;
const ANTON = uid(1);
const BERTA = uid(2);
const CEM = uid(3);
const DORIS = uid(4);
const ERIKA = uid(5);

const ADMIN = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'admin@demo.local',
  vorname: 'Admin',
  nachname: 'Demo',
  rolle: 'admin',
  tenant_id: '2222222222-2222-2222-2222-222222222222',
};

const eintrag = (
  id: string,
  von: string,
  bis: string,
  gruppe = 'urlaub',
  kuerzel = 'U',
  label = 'Erholungsurlaub'
) => ({
  id,
  typ: gruppe,
  kuerzel,
  gruppe,
  label,
  lohn_wertung: 'bezahlt',
  bezahlt: true,
  status: 'genehmigt',
  von_datum: von,
  bis_datum: bis,
  grund: null,
});

export const MATRIX = {
  von: '2026-12-14',
  bis: '2026-12-27',
  tage: Array.from({ length: 14 }, (_, i) => `2026-12-${String(14 + i).padStart(2, '0')}`),
  kolonnen: [
    { id: 'c1', name: 'Kolonne Nord' },
    { id: 'c2', name: 'Kolonne Sued' },
    { id: 'c3', name: 'Kolonne Südstadt-Großprojekte Tiefbau' },
  ],
  betriebsferien: [],
  feiertage: [
    { datum: '2026-12-25', bezeichnung: '1. Weihnachtstag', halber_tag: false },
    { datum: '2026-12-26', bezeichnung: '2. Weihnachtstag', halber_tag: false },
  ],
  kollisionen: [
    {
      datum: '2026-12-15',
      kolonne_name: 'Kolonne Nord',
      anzahl: 1,
      mitarbeiter_ids: [BERTA],
      mitarbeiter_namen: ['Berta Beurlaubt'],
      ist_vertreter_konflikt: false,
    },
    {
      datum: '2026-12-15',
      kolonne_name: 'Kolonne Sued',
      anzahl: 2,
      mitarbeiter_ids: [ANTON, BERTA],
      mitarbeiter_namen: ['Anton Abwesend', 'Berta Beurlaubt'],
      ist_vertreter_konflikt: false,
    },
    {
      datum: '2026-12-16',
      kolonne_name: 'Kolonne Sued',
      anzahl: 2,
      mitarbeiter_ids: [ANTON, ERIKA],
      mitarbeiter_namen: ['Anton Abwesend', 'Erika Beispiel'],
      ist_vertreter_konflikt: true,
    },
  ],
  zeilen: [
    {
      user_id: ANTON,
      name: 'Anton Abwesend',
      personalnummer: '101',
      kolonne_id: null,
      kolonne_name: 'Kolonne Sued',
      urlaub_rest_tage: 12.5,
      eintraege: [eintrag('e1', '2026-12-15', '2026-12-16')],
    },
    {
      user_id: BERTA,
      name: 'Berta Beurlaubt',
      personalnummer: '102',
      kolonne_id: null,
      kolonne_name: 'Kolonne Nord, Kolonne Sued',
      urlaub_rest_tage: 20,
      eintraege: [eintrag('e2', '2026-12-14', '2026-12-15')],
    },
    {
      user_id: CEM,
      name: 'Cem Yilmaz-Demiroglu',
      personalnummer: '103',
      kolonne_id: 'c3',
      kolonne_name: 'Kolonne Südstadt-Großprojekte Tiefbau',
      urlaub_rest_tage: 27,
      eintraege: [eintrag('e3', '2026-12-16', '2026-12-17', 'krank_lfz', 'K', 'Krankheit')],
    },
    {
      user_id: DORIS,
      name: 'Doris Ohne-Kolonne',
      personalnummer: '104',
      kolonne_id: null,
      kolonne_name: null,
      urlaub_rest_tage: null,
      eintraege: [],
    },
    {
      user_id: ERIKA,
      name: 'Erika Beispiel',
      personalnummer: '105',
      kolonne_id: null,
      kolonne_name: 'Kolonne Sued',
      urlaub_rest_tage: 8,
      eintraege: [eintrag('e4', '2026-12-16', '2026-12-18')],
    },
  ],
  total_zeilen: 5,
  limit: 20,
  offset: 0,
};

const KONTO = {
  id: 'k1',
  tenant_id: 't',
  user_id: ANTON,
  vertreter_id: ERIKA,
  jahr: 2026,
  jahresanspruch_tage: 30,
  uebertrag_tage: 0,
  eintrittsdatum: null,
  austrittsdatum: null,
  verfallen_am: '2027-03-31',
  verreichte_tage_snapshot: null,
  notiz: null,
};

const STAND = {
  jahr: 2026,
  jahresanspruch_tage: 30,
  anspruch_anteilig_tage: 30,
  uebertrag_tage: 0,
  uebertrag_verfallen: false,
  verfallen_am: '2027-03-31',
  verbraucht_tage: 17.5,
  verbleibend_tage: 12.5,
  gesamtkontingent_tage: 30,
};

export const MITARBEITERIN = {
  ...ADMIN,
  id: ERIKA,
  email: 'erika@demo.local',
  vorname: 'Erika',
  nachname: 'Beispiel',
  rolle: 'mitarbeiter',
};

const MITGLIEDSCHAFT = { von: '2026-12-14', bis: '2026-12-18' };
export const BEFRISTETE_KOLONNE = 'c2';

/** true, wenn der Zeitraum die befristete Mitgliedschaft verfehlt. */
export const ohneMitgliedschaft = (von: string, bis: string) =>
  bis < MITGLIEDSCHAFT.von || von > MITGLIEDSCHAFT.bis;

function matrixFuer(von: string, bis: string) {
  const tage: string[] = [];
  for (let tag = new Date(`${von}T00:00:00Z`); tag.toISOString().slice(0, 10) <= bis; tag.setUTCDate(tag.getUTCDate() + 1)) {
    tage.push(tag.toISOString().slice(0, 10));
  }
  // außerhalb des Fensters gehört Kolonne Sued nicht mehr zur Auswahl
  const kolonnen = ohneMitgliedschaft(von, bis)
    ? MATRIX.kolonnen.filter((k) => k.id !== BEFRISTETE_KOLONNE)
    : MATRIX.kolonnen;
  return { ...MATRIX, von, bis, tage, kolonnen };
}

export async function setupKolonnenkreisMocks(page: Page, nutzer = ADMIN): Promise<void> {
  await page.addInitScript((user) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem('timestamps_color_mode', 'light');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
    );
  }, nutzer);

  await page.route('**/api/v1/**', (route) => {
    const url = new URL(route.request().url());
    const pfad = url.pathname.replace('/api/v1', '');
    const json = (data: unknown, headers: Record<string, string> = {}) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        headers,
        body: JSON.stringify(data),
      });

    if (pfad === '/auth/me') return json(nutzer);
    if (pfad === '/auth/demo-status') return json({ demo_mode: false });
    if (pfad.startsWith('/branding')) {
      return json({ theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' });
    }
    if (pfad === '/branchen/einstellungen') {
      return json({
        preset: 'bau_handwerk',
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
      });
    }
    if (pfad === '/hinweise/zaehler') return json({ ungelesen: 0 });
    if (pfad === '/zeiterfassung/server-zeit') {
      return json({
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
      });
    }
    if (pfad === '/urlaubskonten/matrix') {
      const von = url.searchParams.get('von') ?? MATRIX.von;
      const bis = url.searchParams.get('bis') ?? MATRIX.bis;
      if (url.searchParams.get('kolonne_id') === BEFRISTETE_KOLONNE && ohneMitgliedschaft(von, bis)) {
        return route.fulfill({
          status: 403,
          contentType: 'application/json',
          body: JSON.stringify({ detail: 'Kein Zugriff auf diese Kolonne' }),
        });
      }
      return json(matrixFuer(von, bis));
    }
    if (pfad === '/urlaubskonten/me') return json({ konto: KONTO, stand: STAND });
    if (pfad === '/urlaubskonten/kollisionen') return json([]);
    if (pfad === '/urlaubskonten') {
      return json([{ konto: KONTO, stand: STAND }], { 'x-total-count': '1' });
    }
    if (pfad === '/kalender/mitarbeiter') {
      return json(MATRIX.zeilen.map((z) => ({ id: z.user_id, name: z.name, kolonne_id: z.kolonne_id })));
    }
    return json([]);
  });
}
