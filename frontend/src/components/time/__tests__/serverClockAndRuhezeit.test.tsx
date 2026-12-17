import React from 'react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';

const { authState, timeState, gpsState, statusState, serviceMocks, meineStatusState } = vi.hoisted(() => ({
  authState: {
    user: {
      id: 'u1',
      email: 'mitarbeiter@demo.local',
      vorname: 'Martin',
      nachname: 'Schmidt',
      rolle: 'mitarbeiter',
      erfassungsmodus: 'kommen_gehen',
    },
    isAuthenticated: true,
    isAdmin: false,
    canStampTime: true,
    isKolonnenführer: false,
  },
  timeState: {
    currentStatus: 'checked_out' as 'checked_in' | 'checked_out' | 'on_break',
    isClockingIn: false,
    clockIn: vi.fn(),
    selectedTimezone: 'Europe/Berlin',
    setSelectedTimezone: vi.fn(),
  },
  gpsState: {
    policy: null,
    platform: 'desktop',
    consentChoice: null,
    promptOpen: false,
    isCapturingGps: false,
    resolveGpsCapture: vi.fn(),
    confirmAllow: vi.fn(),
    confirmSkip: vi.fn(),
    cancelPrompt: vi.fn(),
    setConsentPreference: vi.fn(),
  },
  // Statik-Render laedt nichts: der Status wird hier direkt vorgegeben.
  statusState: { meineStatus: null as Record<string, unknown> | null },
  serviceMocks: {
    getMeineZeitStatus: vi.fn(),
    fetchServerZeit: vi.fn(),
  },
  meineStatusState: { value: null as Record<string, unknown> | null },
}));

vi.mock('../../../hooks', () => ({
  useAuth: () => authState,
  useTimeEntry: () => timeState,
  useGpsStamp: () => gpsState,
  useModuleFlags: () => ({ geladen: true, istAktiv: () => true }),
  useMeineZeitStatus: () => meineStatusState.value ?? statusState.meineStatus,
}));

vi.mock('../../../hooks/useMeineZeitStatus', () => ({
  useMeineZeitStatus: () => meineStatusState.value ?? statusState.meineStatus,
}));

vi.mock('../../../services', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../../services')>();
  return {
    ...actual,
    getMeineZeitStatus: serviceMocks.getMeineZeitStatus,
    fetchServerZeit: serviceMocks.fetchServerZeit,
  };
});

import {
  computeClockOffsetMs,
  formatServerClockParts,
  resolveZeitquelleStatus,
} from '../serverClockUtils';
import { ServerLiveClock } from '../ServerLiveClock';
import { ClockInButton } from '../ClockInButton';
import { HeaderStampBar } from '../HeaderStampBar';
import { I18nProvider } from '../../../i18n';

// Whole button element (label is a child); Tailwind classes contain "disabled:"
// so only the opening tag may decide whether the button is really disabled.
const buttonHtml = (markup: string, testId: string) =>
  markup.match(new RegExp(`<button[^>]*data-testid="${testId}"[\\s\\S]*?</button>`))?.[0] ?? '';
const isDisabled = (html: string) => /^<button[^>]*\sdisabled=""/.test(html);

const renderPanel = () =>
  renderToStaticMarkup(
    <I18nProvider initialLocale="de">
      <MemoryRouter>
        <ClockInButton />
      </MemoryRouter>
    </I18nProvider>
  );

describe('ServerLiveClock & ArbZG Ruhezeit-UX', () => {
  beforeEach(() => {
    authState.isAuthenticated = true;
    timeState.currentStatus = 'checked_out';
    meineStatusState.value = null;
    statusState.meineStatus = null;
    serviceMocks.getMeineZeitStatus.mockResolvedValue({
      erfasst_eigene_zeit: true,
      darf_stempeln: true,
      ist_readonly: false,
      status: 'ruht',
      letzter_eintrag_typ: null,
      letzter_eintrag_am: null,
      heute_eintraege: 0,
      ruhezeit_aktiv: false,
    });
    serviceMocks.fetchServerZeit.mockResolvedValue({
      server_utc: '2026-12-16T14:15:00Z',
      zeitzone: 'Europe/Berlin',
      lokale_zeit: '2026-12-16T15:15:00+01:00',
      wochentag: 'Mittwoch',
      sommerzeit: false,
      zeitzonen_kuerzel: 'MEZ',
      jahreszeit_label: 'Winterzeit (MEZ, UTC+1)',
      utc_offset_minuten: 60,
      zeitquelle_modus: 'system_ntp',
      zeitserver: 'ptbtime1.ptb.de, de.pool.ntp.org',
    });
  });

  it('erkennt Winterzeit (MEZ) und Sommerzeit (MESZ) korrekt', () => {
    const winter = formatServerClockParts(
      new Date('2026-12-16T14:15:30Z'),
      'Europe/Berlin'
    );
    expect(winter.weekdayShort).toBe('Mi');
    expect(winter.dateShort).toBe('16.12.');
    expect(winter.timeHms).toBe('15:15:30');
    expect(winter.sommerzeit).toBe(false);
    expect(winter.kuerzel).toBe('MEZ');
    expect(winter.jahreszeitKurz).toBe('Winterzeit');

    const sommer = formatServerClockParts(
      new Date('2026-07-15T13:15:30Z'),
      'Europe/Berlin'
    );
    expect(sommer.weekdayShort).toBe('Mi');
    expect(sommer.dateShort).toBe('15.07.');
    expect(sommer.timeHms).toBe('15:15:30');
    expect(sommer.sommerzeit).toBe(true);
    expect(sommer.kuerzel).toBe('MESZ');
    expect(sommer.jahreszeitKurz).toBe('Sommerzeit');
  });

  it('rendert ServerLiveClock nur im eingeloggten Zustand mit Wochentag und DST-Badge', () => {
    const loggedInHtml = renderToStaticMarkup(<ServerLiveClock />);
    expect(loggedInHtml).toContain('data-testid="server-live-clock"');
    expect(loggedInHtml).toContain('data-testid="server-clock-dst-badge"');

    authState.isAuthenticated = false;
    const loggedOutHtml = renderToStaticMarkup(<ServerLiveClock />);
    expect(loggedOutHtml).toBe('');
  });

  it('rendert ClockInButton ohne Ruhezeit-Sperre mit normalem Kommen-Button', () => {
    const markup = renderPanel();
    expect(markup).toContain('Arbeit starten (Kommen)');
    expect(markup).not.toContain('arbzg-ruhezeit-banner');
  });

  it('kompensiert Antwortlatenz per RTT-Halbierung (#48)', () => {
    const serverUtc = '2026-12-16T14:15:03.000Z';
    const sentAt = Date.parse('2026-12-16T14:15:00.000Z');
    const receivedAt = Date.parse('2026-12-16T14:15:06.000Z');
    // Symmetrische 6s-Latenz mit Stempel in der Mitte -> 0 ms Offset
    expect(computeClockOffsetMs(serverUtc, sentAt, receivedAt)).toBe(0);
    // Stempel bei Sendezeit und 6s Verzoegerung -> hoechstens halbe Laufzeit (-3000 ms statt -6000 ms)
    expect(computeClockOffsetMs('2026-12-16T14:15:00.000Z', sentAt, receivedAt)).toBe(-3000);
    expect(computeClockOffsetMs('ungueltig', sentAt, receivedAt)).toBeNull();
  });

  it('zeigt fuer Zeitzonen ohne Sommerzeit Keine Umstellung statt Winterzeit (#51)', () => {
    const dubaiFallback = formatServerClockParts(
      new Date('2026-12-16T14:15:30Z'),
      'Asia/Dubai'
    );
    expect(dubaiFallback.sommerzeit).toBe(false);
    expect(dubaiFallback.jahreszeitKurz).toBe('Keine Umstellung');
    expect(dubaiFallback.jahreszeitLabel).toContain('Keine Umstellung');
    expect(dubaiFallback.jahreszeitLabel).not.toContain('Winterzeit');

    const dubaiServer = formatServerClockParts(
      new Date('2026-12-16T14:15:30Z'),
      'Asia/Dubai',
      {
        sommerzeit: false,
        zeitzonen_kuerzel: '+04',
        jahreszeit_label: 'Keine Umstellung (+04, UTC+4)',
      }
    );
    expect(dubaiServer.jahreszeitKurz).toBe('Keine Umstellung');
    expect(dubaiServer.jahreszeitLabel).toBe('Keine Umstellung (+04, UTC+4)');
  });

  it('unterscheidet NTP-Erfolg (ok) sauber vom fehlgeschlagenen NTP-Fallback (#47)', () => {
    const base = {
      server_utc: '2026-12-16T14:15:00Z',
      zeitzone: 'Europe/Berlin',
      lokale_zeit: '2026-12-16T15:15:00+01:00',
      wochentag: 'Mittwoch',
      sommerzeit: false,
      zeitzonen_kuerzel: 'MEZ',
      jahreszeit_label: 'Winterzeit (MEZ, UTC+1)',
      utc_offset_minuten: 60,
      zeitserver: 'ptbtime1.ptb.de, de.pool.ntp.org',
    };

    expect(
      resolveZeitquelleStatus({
        ...base,
        zeitquelle_modus: 'ntp_abgleich',
        abgleich_ok: true,
        abgleich_quelle: 'ptbtime1.ptb.de',
        abgleich_drift_ms: 12,
      })
    ).toEqual({ state: 'ok', label: 'NTP (ptbtime1.ptb.de, 12 ms)' });

    expect(
      resolveZeitquelleStatus({
        ...base,
        zeitquelle_modus: 'ntp_abgleich',
        abgleich_ok: false,
        abgleich_quelle: null,
        abgleich_fehler: 'timeout',
      })
    ).toEqual({
      state: 'fallback',
      label: 'Zeitserver nicht erreichbar – Systemuhr wird verwendet',
    });

    expect(resolveZeitquelleStatus({ ...base, zeitquelle_modus: 'system_ntp' })).toEqual({
      state: 'ok',
      label: 'Server-Systemuhr (OS / NTP)',
    });

    expect(resolveZeitquelleStatus(null)).toEqual({
      state: 'offline',
      label: 'Geräteuhr (Offline-Fallback)',
    });
  });
});

describe('ArbZG Ruhezeit-Sperre auch im Pause-Status (#38)', () => {
  const ruhezeit = {
    ruhezeit_aktiv: true,
    ruhezeit_frei_ab: '2026-12-18T04:00:00Z',
    letztes_schichtende_am: '2026-12-17T17:00:00Z',
    arbzg_zeitzone: 'Europe/Berlin',
  };
  const renderClock = () =>
    renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <MemoryRouter>
          <ClockInButton />
        </MemoryRouter>
      </I18nProvider>
    );

  beforeEach(() => {
    timeState.currentStatus = 'checked_out';
    meineStatusState.value = null;
  });

  it.each([
    ['checked_out', 'stamp-btn-kommen'],
    ['on_break', 'stamp-btn-pause-ende'],
  ] as const)('sperrt in %s die Arbeitsaufnahme und zeigt das Ruhezeit-Banner', (status, buttonId) => {
    timeState.currentStatus = status;
    meineStatusState.value = ruhezeit;
    const markup = renderClock();
    expect(markup).toContain('arbzg-ruhezeit-banner');
    expect(markup).toContain('Gesetzliche Ruhezeit aktiv (ArbZG §5)');
    expect(isDisabled(buttonHtml(markup, buttonId))).toBe(true);
    expect(buttonHtml(markup, buttonId)).toContain('Ruhezeit bis ');
    expect(buttonHtml(markup, buttonId)).toContain('Ruhezeit aktiv bis ');
    // Ausstempeln scheitert nie an der Ruhezeit
    if (status === 'on_break') {
      expect(isDisabled(buttonHtml(markup, 'stamp-btn-gehen'))).toBe(false);
    }
  });

  it('zeigt im Header die Ruhezeit statt "Pause beenden"', () => {
    timeState.currentStatus = 'on_break';
    meineStatusState.value = ruhezeit;
    const markup = renderToStaticMarkup(<HeaderStampBar />);
    expect(markup).toContain('Ruhezeit aktiv');
    expect(markup).not.toContain('Pause beenden');
    expect(isDisabled(buttonHtml(markup, 'header-stamp-primary'))).toBe(true);
    // Phones have no status chip, so the button names the reason itself.
    expect(buttonHtml(markup, 'header-stamp-primary')).toContain('Ruhezeit bis ');
    expect(buttonHtml(markup, 'header-stamp-primary')).toMatch(/Ab .*05:00/);
    // The visible text depends on the viewport; the accessible name does not.
    expect(buttonHtml(markup, 'header-stamp-primary')).toContain(
      'aria-label="ArbZG §5 Ruhezeit bis 18.12., 05:00 Uhr"'
    );
  });

  it('lässt "Pause beenden" frei, wenn keine Ruhezeit läuft', () => {
    timeState.currentStatus = 'on_break';
    meineStatusState.value = { ruhezeit_aktiv: false };
    const markup = renderClock();
    expect(markup).not.toContain('arbzg-ruhezeit-banner');
    expect(markup).toContain('Pause beenden');
    expect(isDisabled(buttonHtml(markup, 'stamp-btn-pause-ende'))).toBe(false);
  });

  it('sperrt bei laufender Arbeit nichts, auch wenn der Server die Ruhezeit meldet', () => {
    timeState.currentStatus = 'checked_in';
    meineStatusState.value = ruhezeit;
    const markup = renderClock();
    expect(markup).not.toContain('arbzg-ruhezeit-banner');
    expect(isDisabled(buttonHtml(markup, 'stamp-btn-pause-start'))).toBe(false);
    expect(isDisabled(buttonHtml(markup, 'stamp-btn-gehen'))).toBe(false);
  });

  // Regression #42: Header und Panel sperren nur, solange der Status die Ruhezeit
  // als aktiv meldet - ein aktualisierter Status hebt die Sperre ohne Neuladen auf.
  it('sperrt Header und Panel bei aktiver Ruhezeit und gibt sie mit dem Status frei', () => {
    statusState.meineStatus = {
      ruhezeit_aktiv: true,
      ruhezeit_frei_ab: '2026-12-17T05:00:00+01:00',
      letztes_schichtende_am: '2026-12-16T18:00:00+01:00',
      arbzg_zeitzone: 'Europe/Berlin',
    };
    const panel = renderPanel();
    const kopf = renderToStaticMarkup(<HeaderStampBar />);
    expect(panel).toContain('data-testid="arbzg-ruhezeit-banner"');
    expect(panel).toContain('Ruhezeit bis 17.12.2026, 05:00');
    expect(panel).toMatch(/disabled=""[^>]*data-testid="stamp-btn-kommen"/);
    expect(kopf).toContain('Ruhezeit aktiv');
    expect(kopf).toContain('Ab </span>17.12., 05:00');
    expect(kopf).toMatch(/disabled=""[^>]*data-testid="header-stamp-primary"/);

    statusState.meineStatus = { ruhezeit_aktiv: false, ruhezeit_frei_ab: null };
    const panelOffen = renderPanel();
    const kopfOffen = renderToStaticMarkup(<HeaderStampBar />);
    expect(panelOffen).toContain('Arbeit starten (Kommen)');
    expect(panelOffen).not.toContain('arbzg-ruhezeit-banner');
    expect(panelOffen).not.toMatch(/disabled=""[^>]*data-testid="stamp-btn-kommen"/);
    expect(kopfOffen).toContain('Nicht gestempelt');
    expect(kopfOffen).toContain('Arbeit starten');
    expect(kopfOffen).not.toMatch(/disabled=""[^>]*data-testid="header-stamp-primary"/);
  });
});
