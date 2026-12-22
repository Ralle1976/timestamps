/**
 * Mock-API für antraege-beschaeftigungsfenster-issue116.spec.ts (GitHub Issue #116).
 *
 * Bildet die Regeln aus backend/app/services/antrag_beschaeftigungsfenster.py nach:
 * Anlage, Genehmigung und Gegenvorschlag werden für Ausgeschiedene und für Tage
 * außerhalb der Beschäftigung mit 409 abgelehnt; der Prüf-Kontext nennt denselben
 * Grund schon vorher. Krankmeldungen sind Anzeigen (§ 5 EFZG) und gehen immer durch.
 * Daten: antraege-beschaeftigungsfenster-issue116-daten.ts
 */
import { type Page } from '@playwright/test';
import {
  ADMIN_USER,
  AUSGESCHIEDEN,
  GEGANGEN_USER,
  VORSCHLAG_NACH_AUSTRITT,
  antraege,
  kontexte,
  pruefKontext,
  type Persona,
} from './antraege-beschaeftigungsfenster-issue116-daten';

const letzteAustrittstag = '2026-12-23';

export async function setupAntraegeMocks(page: Page, persona: Persona = 'admin') {
  let stand = antraege;
  const user = persona === 'admin' ? ADMIN_USER : GEGANGEN_USER;

  const approveCalls: Array<{ id: string; status: string; refused?: boolean }> = [];
  const createCalls: Array<{ typ: string; von_datum: string; bis_datum: string; status: number }> = [];
  const counterCalls: Array<{ id: string; von_datum: string; bis_datum: string; status: number }> = [];

  await page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }),
    );
    localStorage.setItem('timestamps_color_mode', 'light');
  }, user);

  await page.route('**/api/v1/**', (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const pfad = url.pathname.replace('/api/v1', '');
    const json = (data: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(data) });

    if (pfad === '/auth/demo-status') {
      return json({ demo_mode: false, sandbox_active: false });
    }
    if (pfad === '/auth/me') return json(user);
    if (pfad === '/branding') {
      return json({ theme_preset: 'buero_smaragd', ui_variant: 'werkbank_klar' });
    }
    if (pfad === '/branchen/einstellungen') {
      return json({
        preset: 'bau_handwerk',
        preset_name: 'Bau & Handwerk',
        flags: { kolonnen: true, stempeluhr: true, auftragsbuchung: true },
        ueberschrieben: {},
        auswahl_offen: false,
        preset_gewaehlt_am: '2026-12-01T09:00:00+01:00',
      });
    }
    if (pfad === '/hinweise/zaehler') return json({ warnung: 0, kritisch: 0 });
    if (pfad === '/hinweise') return json({ hinweise: [], zaehler: { warnung: 0, kritisch: 0 } });
    if (pfad === '/korrekturen/inbox/zaehler') return json({ offen: 0, kritisch: 0, count: 0 });
    if (pfad === '/notifications/live-alerts') return json({ worked_today_min: 0, alerts: [] });
    if (pfad === '/audit-history') return json({ total: 0, items: [] });

    if (pfad === '/antraege' && req.method() === 'POST') {
      const body = (req.postDataJSON() ?? {}) as { typ: string; von_datum: string; bis_datum: string };
      const istAnzeige = body.typ === 'krank' || body.typ === 'krank_ohne_lfz';
      // Repro a of #116: the exited employee files leave with an account that is still active
      if (persona === 'mitarbeiter' && !istAnzeige) {
        createCalls.push({ ...body, status: 409 });
        return json({ detail: AUSGESCHIEDEN }, 409);
      }
      createCalls.push({ ...body, status: 201 });
      const neu = {
        ...antraege[2],
        id: 'eeee5555-5555-5555-5555-555555555555',
        user_id: user.id,
        mitarbeiter_name: `${user.vorname} ${user.nachname}`,
        ...body,
        status: istAnzeige ? 'angezeigt' : 'offen',
        created_at: '2026-12-02T08:00:00Z',
      };
      stand = [...stand, neu];
      return json(neu, 201);
    }
    if (pfad === '/antraege') {
      // Approvers see every request in "Meine Anträge", an employee only their own
      const sichtbar = persona === 'mitarbeiter' ? stand.filter((a) => a.user_id === user.id) : stand;
      return json(url.searchParams.get('alle') === 'true' ? sichtbar.filter((a) => a.status === 'offen') : sichtbar);
    }
    if (pfad === '/antraege/vorschau-tage') {
      const von = url.searchParams.get('von_datum') ?? '';
      const bis = url.searchParams.get('bis_datum') ?? '';
      const tage: string[] = [];
      for (let tag = new Date(`${von}T00:00:00Z`); tag <= new Date(`${bis}T00:00:00Z`); tag.setUTCDate(tag.getUTCDate() + 1)) {
        tage.push(tag.toISOString().slice(0, 10));
      }
      const wochenenden = tage.filter(
        (t) => new Date(`${t}T00:00:00Z`).getUTCDay() % 6 === 0,
      ).length;
      const arbeitstage = tage.length - wochenenden;
      return json({
        von_datum: von,
        bis_datum: bis,
        arbeitstage,
        arbeitstage_netto: arbeitstage,
        kalendertage: tage.length,
        feiertage_anzahl: 0,
        feiertage_im_zeitraum: [],
        abzug_tage: arbeitstage,
        betriebsferien_tage: 0,
        geschaetzte_stunden: arbeitstage * 8,
        wochenenden_anzahl: wochenenden,
      });
    }
    if (pfad.endsWith('/kontext')) {
      const antrag = stand.find((a) => a.id === pfad.split('/').slice(-2, -1)[0]);
      return json(antrag ? pruefKontext(antrag) : {});
    }
    if (pfad.endsWith('/approve') && req.method() === 'PATCH') {
      const id = pfad.split('/').slice(-2, -1)[0];
      const { status } = req.postDataJSON() as { status: string };
      const sperre = kontexte[id]?.beschaeftigungs_sperre_grund;
      if (status === 'genehmigt' && sperre) {
        approveCalls.push({ id, status, refused: true });
        return json({ detail: sperre }, 409);
      }
      approveCalls.push({ id, status });
      stand = stand.map((a) => (a.id === id ? { ...a, status } : a));
      return json(stand.find((a) => a.id === id));
    }
    if (pfad.endsWith('/gegenvorschlag') && req.method() === 'POST') {
      const id = pfad.split('/').slice(-2, -1)[0];
      const { von_datum, bis_datum } = req.postDataJSON() as { von_datum: string; bis_datum: string };
      // An exited employee has no day left at all; a planned exit ends on its last day
      const sperre =
        kontexte[id]?.beschaeftigungsstatus === 'ausgeschieden'
          ? AUSGESCHIEDEN
          : bis_datum > letzteAustrittstag
            ? VORSCHLAG_NACH_AUSTRITT
            : null;
      counterCalls.push({ id, von_datum, bis_datum, status: sperre ? 409 : 200 });
      if (sperre) return json({ detail: sperre }, 409);
      stand = stand.map((a) => (a.id === id ? { ...a, status: 'gegenvorschlag' } : a));
      return json(stand.find((a) => a.id === id));
    }
    return json([]);
  });

  return { approveCalls, createCalls, counterCalls };
}
