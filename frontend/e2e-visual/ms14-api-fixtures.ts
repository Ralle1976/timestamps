/**
 * Planer-API-Mock: zustandsbehaftetes Board. Zugewiesene, angelegte und
 * verschobene Einsaetze stehen danach in der Tafel — wie beim echten Server.
 * Die Uhr steht auf der Fixture-Woche, damit Horizont und Board zusammenpassen.
 */
import { type Page, type Request } from '@playwright/test';
import type {
  EinsatzOut, EinsatzPayload, ZuweisungRequest, ZuweisungResponse,
} from '../src/services/planungstafelService';
import { ADMIN_USER, BOARD } from './ms10-fixtures';

/** Dienstag der Fixture-Woche (MS10-Board: 07.–13.12.2026). */
export const HEUTE = new Date('2026-12-08T09:30:00');

/**
 * Die App sendet mit Credentials — dann verwirft der Browser Wildcards.
 * Origin und angeforderte Header werden deshalb pro Anfrage gespiegelt.
 */
function corsHeaders(anfrage: Request): Record<string, string> {
  const kopf = anfrage.headers();
  return {
    'access-control-allow-origin': kopf['origin'] ?? '*',
    'access-control-allow-credentials': 'true',
    'access-control-allow-headers': kopf['access-control-request-headers'] ?? 'authorization,content-type',
    'access-control-allow-methods': 'GET,POST,PUT,DELETE,OPTIONS',
  };
}

const TEST_BOARD = {
  ...BOARD,
  optionen: {
    ...BOARD.optionen,
    maschinen: [
      ...BOARD.optionen.maschinen,
      { id: 'maschine-neu-1', name: 'Test-Bagger', nummer: 'TB-01' },
    ],
  },
};

/** Was die Tests prüfen: die gesendeten Zuweisungs-Anfragen in Sendereihenfolge. */
export interface PlanerStand {
  zuweisungen: ZuweisungRequest[];
  /** IDs je Sammel-Bestätigung (Entwurf → bestätigt). */
  bestaetigt: string[][];
}

/** Antworten, die nur manche Spec braucht (gespeicherte Ansichten, Zweitmonitor, zusätzliche Zeilen). */
export interface MockAntworten {
  ansichten?: unknown;
  monitorBoard?: unknown;
  /** Zeilen, die nur diese Spec im Board braucht — z. B. Mitarbeiter ohne jeden Einsatz. */
  zusatzZeilen?: MockZeile[];
  /** KPI der Schaltzentrale (/cockpit/kpi) — ohne Angabe antwortet der Mock mit einem leeren Objekt. */
  kpi?: unknown;
  /** API-Schlüssel-Übersicht (/integrations/api-keys): nur Präfix und Metadaten. */
  apiKeys?: unknown[];
}

interface MockZeile {
  zeile_id: string;
  ressource_typ: string;
  mitarbeiter_id: string | null;
  name: string;
  abteilung: string | null;
  kolonne_id: string | null;
  qualifikation_id: string | null;
  abwesenheiten: { von_datum: string; bis_datum: string; typ_label: string }[];
  einsaetze: EinsatzOut[];
  konflikte: unknown[];
}

function json(daten: unknown, cors: Record<string, string>, status = 200) {
  return {
    status,
    headers: { ...cors, 'content-type': 'application/json' },
    body: JSON.stringify(daten),
  };
}

function tage(von: string, bis: string): string[] {
  const out: string[] = [];
  // Mittag als Uhrzeit: der Tag kippt in keiner Zeitzone beim Formatieren.
  for (const t = new Date(`${von}T12:00:00`); t <= new Date(`${bis}T12:00:00`); t.setDate(t.getDate() + 1)) {
    out.push(`${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, '0')}-${String(t.getDate()).padStart(2, '0')}`);
  }
  return out;
}

function isoTag(datum: string): number {
  return (new Date(`${datum}T12:00:00`).getDay() + 6) % 7;
}

/** Board-Filter wie beim Server: Zeilen-Merkmale, oder irgendein Einsatz passt. */
function passt(z: MockZeile, filter: URLSearchParams): boolean {
  const merkmale: [string, string | null][] = [
    ['abteilung', z.abteilung], ['kolonne_id', z.kolonne_id], ['qualifikation_id', z.qualifikation_id],
  ];
  if (merkmale.some(([key, wert]) => filter.get(key) && filter.get(key) !== wert)) return false;
  if (filter.get('nur_konflikte') && z.konflikte.length === 0) return false;
  const ueberEinsatz = z.einsaetze.some((e) =>
    (!filter.get('auftrag_id') || e.auftrag_id === filter.get('auftrag_id'))
    && (!filter.get('maschine_id') || e.maschine_id === filter.get('maschine_id'))
    && (!filter.get('status') || e.status === filter.get('status')));
  return !['auftrag_id', 'maschine_id', 'status'].some((key) => filter.get(key)) || ueberEinsatz;
}

/**
 * `leitfaden`: ob der Leitfaden des Planers beim Laden aufgeklappt ist.
 * Die Tafel-Screenshots zeigen die Tafel — deshalb standardmäßig zugeklappt.
 */
export async function setupAuth(page: Page, leitfaden: 'offen' | 'zu' = 'zu'): Promise<void> {
  await page.clock.setFixedTime(HEUTE);
  await page.addInitScript(({ user, leitfaden }) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 }),
    );
    // Nur der Erstbesuch: eine im Test getroffene Wahl steht auch über das Neuladen.
    if (localStorage.getItem('timestamps.planer.leitfaden') === null) {
      localStorage.setItem('timestamps.planer.leitfaden', leitfaden);
    }
  }, { user: ADMIN_USER, leitfaden });
}

export async function mockApi(page: Page, antworten: MockAntworten = {}): Promise<PlanerStand> {
  const stand: PlanerStand = { zuweisungen: [], bestaetigt: [] };
  const zeilen = [...BOARD.zeilen, ...BOARD.ressourcen_zeilen, ...(antworten.zusatzZeilen ?? [])].map(
    (z) => ({ ...z, einsaetze: z.einsaetze.map((e) => ({ ...e })) }),
  ) as unknown as MockZeile[];
  let zaehler = 1000;
  // Stammdaten-Seite (/planer/ressourcen): startet leer und wächst mit jedem Anlegen.
  const stammdaten: Record<string, unknown>[] = [];
  const naechsteId = () => `ffffffff-0000-4000-8000-${String((zaehler += 1)).padStart(12, '0')}`;
  const hauptId = (z: MockZeile) => (z.ressource_typ === 'mitarbeiter' ? z.mitarbeiter_id : z.zeile_id);

  function einsatzAnlegen(payload: EinsatzPayload): EinsatzOut {
    const zeile = zeilen.find((z) => hauptId(z) === (payload.mitarbeiter_id ?? payload.ressource_id));
    const neu: EinsatzOut = {
      id: naechsteId(),
      datum: payload.datum,
      slot: payload.slot,
      start_zeit: payload.start_zeit ?? null,
      end_zeit: payload.end_zeit ?? null,
      status: payload.status,
      notiz: payload.notiz ?? null,
      mitarbeiter_id: payload.mitarbeiter_id ?? null,
      ressource_id: payload.ressource_id ?? null,
      ressource_name: zeile && zeile.ressource_typ !== 'mitarbeiter' ? zeile.name : null,
      auftrag_id: payload.auftrag_id ?? null,
      kolonne_id: payload.kolonne_id ?? null,
      maschine_id: payload.maschine_id ?? null,
      auftrag_name: TEST_BOARD.optionen.auftraege.find((a) => a.id === payload.auftrag_id)?.name ?? null,
      maschine_name: TEST_BOARD.optionen.maschinen.find((m) => m.id === payload.maschine_id)?.name ?? null,
    };
    zeile?.einsaetze.push(neu);
    return neu;
  }

  function zuweisung(body: ZuweisungRequest): ZuweisungResponse {
    stand.zuweisungen.push(body);
    const uebersprungen: ZuweisungResponse['uebersprungen'] = [];
    let erstellt = 0;
    for (const ziel of body.ziele) {
      const zeile = ziel.kolonne_id
        ? zeilen.filter((z) => z.kolonne_id === ziel.kolonne_id)
        : zeilen.filter((z) => z.zeile_id === (ziel.mitarbeiter_id ?? ziel.ressource_id));
      for (const z of zeile) {
        for (const datum of tage(body.von, body.bis)) {
          if (body.wochentage?.length && !body.wochentage.includes(isoTag(datum))) continue;
          const abwesenheit = z.abwesenheiten.find((a) => a.von_datum <= datum && datum <= a.bis_datum);
          if (abwesenheit) {
            uebersprungen.push({ name: z.name, grund: abwesenheit.typ_label, datum });
            continue;
          }
          einsatzAnlegen({
            mitarbeiter_id: z.ressource_typ === 'mitarbeiter' ? z.mitarbeiter_id : null,
            ressource_id: z.ressource_typ === 'mitarbeiter' ? null : z.zeile_id,
            datum,
            slot: body.slot,
            status: 'geplant',
            notiz: body.notiz ?? null,
            auftrag_id: body.auftrag_id,
            kolonne_id: z.kolonne_id,
            maschine_id: body.maschine_id ?? null,
          });
          erstellt += 1;
        }
      }
    }
    return { erstellt, uebersprungen, konflikte: [] };
  }

  function einsatzVerschieben(id: string, payload: EinsatzPayload): EinsatzOut {
    const von = zeilen.find((z) => z.einsaetze.some((e) => e.id === id));
    const alt = von?.einsaetze.find((e) => e.id === id);
    if (!von || !alt) return einsatzAnlegen(payload);
    von.einsaetze = von.einsaetze.filter((e) => e.id !== id);
    return einsatzAnlegen({ ...alt, ...payload });
  }

  await page.route('**/api/v1/**', async (route) => {
    const anfrage = route.request();
    const url = new URL(anfrage.url());
    const pfad = url.pathname.replace('/api/v1', '');
    const methode = anfrage.method();
    const cors = corsHeaders(anfrage);

    if (methode === 'OPTIONS') return route.fulfill({ status: 204, headers: cors });

    if (methode !== 'GET') {
      if (pfad === '/planungstafel/monitor/pin/verify') return route.fulfill(json({ status: 'ok' }, cors));
      if (pfad === '/planungstafel/ressourcen') {
        const body = await anfrage.postDataJSON();
        const id = `neu-${Date.now()}`;
        // Die neue Ressource braucht eine eigene Zeile — sonst landen ihre Einsätze im Leeren.
        zeilen.push({
          zeile_id: id, ressource_typ: body.typ, mitarbeiter_id: null, name: body.name,
          abteilung: null, kolonne_id: null, qualifikation_id: null, abwesenheiten: [], einsaetze: [], konflikte: [],
        } as unknown as MockZeile);
        return route.fulfill(json({
          id,
          typ: body.typ,
          name: body.name,
          kennzeichen: body.kennzeichen,
          kategorie: body.kategorie,
        }, cors, 201));
      }
      if (pfad === '/planung/ressourcen') {
        const body = await anfrage.postDataJSON();
        stammdaten.push({
          id: `stamm-${Date.now()}`, typ: body.typ, name: body.name, mitarbeiter_id: null,
          kennzeichen: body.kennzeichen ?? null, kategorie: body.kategorie ?? null,
          kolonne_id: body.kolonne_id ?? null, benoetigte_qualifikation: null, arbeitstage: null,
          tages_soll_stunden: body.tages_soll_stunden ?? null, ist_aktiv: true, qualifikationen: [],
        });
        return route.fulfill(json(stammdaten[stammdaten.length - 1], cors, 201));
      }
      if (pfad === '/planungstafel/zuweisung') {
        return route.fulfill(json(zuweisung(await anfrage.postDataJSON()), cors));
      }
      if (pfad === '/planungstafel/woche-kopieren') {
        const body = (await anfrage.postDataJSON()) as {
          quell_von?: string;
          ziel_von?: string;
          dry_run?: boolean;
        };
        const quellVon = body?.quell_von ?? BOARD.von;
        const zielVon = body?.ziel_von ?? '2026-12-14';
        const dryRun = body?.dry_run !== false;
        return route.fulfill(json({
          dry_run: dryRun,
          quell_von: quellVon,
          ziel_von: zielVon,
          uebernommen: [
            {
              quell_einsatz_id: 'mock-kopie-1',
              name: 'Anna Schmitt',
              datum: zielVon,
              slot: 'tag',
              auftrag_name: 'Werkhalle 2',
              einsatz_id: dryRun ? null : naechsteId(),
            },
            {
              quell_einsatz_id: 'mock-kopie-2',
              name: 'Dana Klein',
              datum: zielVon,
              slot: 'tag',
              auftrag_name: 'Baustelle Nord',
              einsatz_id: dryRun ? null : naechsteId(),
            },
          ],
          uebersprungen: [
            {
              quell_einsatz_id: 'mock-kopie-3',
              name: 'Frida Wolf',
              datum: zielVon,
              slot: 'frueh',
              auftrag_name: 'Baustelle Süd',
              einsatz_id: null,
              typ: 'abwesenheit',
              grund: 'Abwesend im Zielzeitraum',
            },
          ],
        }, cors));
      }
      if (pfad === '/planungstafel/einsaetze') {
        return route.fulfill(json(einsatzAnlegen(await anfrage.postDataJSON()), cors, 201));
      }
      // Vor dem allgemeinen /einsaetze/{id}-Zweig — sonst läse er „bestaetigen“ als Einsatz-ID.
      if (pfad === '/planungstafel/einsaetze/bestaetigen') {
        const { ids } = await anfrage.postDataJSON();
        let bestaetigt = 0;
        for (const z of zeilen) {
          for (const e of z.einsaetze) {
            if (ids.includes(e.id) && e.status === 'geplant') {
              e.status = 'bestaetigt';
              bestaetigt += 1;
            }
          }
        }
        stand.bestaetigt.push(ids);
        return route.fulfill(json({ bestaetigt }, cors));
      }
      if (pfad.startsWith('/planungstafel/einsaetze/') && pfad.endsWith('/storno')) {
        const id = pfad.split('/').at(-2);
        for (const z of zeilen) z.einsaetze = z.einsaetze.filter((e) => e.id !== id);
        return route.fulfill(json({ status: 'storniert' }, cors));
      }
      if (pfad.startsWith('/planungstafel/einsaetze/')) {
        return route.fulfill(json(einsatzVerschieben(pfad.split('/').at(-1) ?? '', await anfrage.postDataJSON()), cors));
      }
      return route.fulfill(json({}, cors));
    }

    if (pfad === '/auth/me') return route.fulfill(json(ADMIN_USER, cors));
    if (pfad === '/cockpit/kpi') return route.fulfill(json(antworten.kpi ?? {}, cors));
    if (pfad === '/integrations/api-keys') return route.fulfill(json(antworten.apiKeys ?? [], cors));
    if (pfad === '/planungstafel/board') {
      // Der angefragte Zeitraum gilt — die Einsätze der Fixture-Woche bleiben, wo sie sind.
      const sichtbar = zeilen.filter((z) => passt(z, url.searchParams));
      return route.fulfill(json({
        ...TEST_BOARD,
        von: url.searchParams.get('von') ?? BOARD.von,
        bis: url.searchParams.get('bis') ?? BOARD.bis,
        zeilen: sichtbar.filter((z) => z.ressource_typ === 'mitarbeiter'),
        ressourcen_zeilen: sichtbar.filter((z) => z.ressource_typ !== 'mitarbeiter'),
      }, cors));
    }
    if (pfad === '/planungstafel/ansichten') return route.fulfill(json(antworten.ansichten ?? [], cors));
    if (pfad === '/planung/qualifikationen' || pfad === '/kolonnen') return route.fulfill(json([], cors));
    if (pfad === '/planung/ressourcen') return route.fulfill(json(stammdaten, cors));
    const stammId = pfad.match(/^\/planung\/ressourcen\/([^/]+)$/)?.[1];
    if (stammId) {
      const eintrag = stammdaten.find((r) => r.id === stammId);
      return route.fulfill(json({ ...eintrag, stundensaetze: [], sperrzeiten: [] }, cors));
    }
    if (pfad === '/planungstafel/monitor/board') {
      return route.fulfill(json(antworten.monitorBoard ?? { von: '2026-12-08', bis: '2026-12-14', generiert_am: '2026-12-08T09:15:00Z', zeilen: [] }, cors));
    }

    return route.fulfill(json({}, cors));
  });
  return stand;
}
