import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import type { AxiosResponse } from 'axios';

import de from '../../locales/de.json';
import en from '../../locales/en.json';
import pl from '../../locales/pl.json';
import tr from '../../locales/tr.json';
import el from '../../locales/el.json';
import ar from '../../locales/ar.json';

import { I18nProvider, LOCALE_META, SUPPORTED_LOCALES } from '../../i18n';
import { AntragCreateForm } from '../antrag/AntragCreateForm';
import { AntragList } from '../antrag/AntragList';
import { AntragApprovalPanel } from '../antrag/AntragApprovalPanel';
import { AntragStatusBadge } from '../antrag/AntragStatusBadge';
import { KorrekturStatusChip } from '../korrektur/KorrekturBausteine';
import { formatKorrekturWert } from '../korrektur/korrekturFormat';
import { MeineKorrekturen } from '../korrektur/MeineKorrekturen';
import { SyncStatusIndicator } from '../sync/SyncStatusIndicator';
import { TimezoneSelector } from '../time/TimezoneSelector';
import { STANDARD_IANA_TIMEZONES } from '../time/timezones';
import { WorkDurationDisplay } from '../time/WorkDurationDisplay';
import { AktivBuchungBanner } from '../time/AktivBuchungBanner';
import { RegieberichtForm } from '../aussendienst/RegieberichtForm';
import { ArbeitsplanZuweisungPanel } from '../planung/ArbeitsplanZuweisungPanel';
import { StundensaetzeSection } from '../saetze/StundensaetzeSection';
import { DataBreachAlert } from '../admin/DataBreachAlert';
import { KapazitaetsStreifen } from '../planung/KapazitaetsStreifen';
import EinsatzDialog from '../planungstafel/EinsatzDialog';
import { EmptyState, InlineAlert } from '../common';

import { apiClient } from '../../services/api';
import {
  acceptAntragGegenvorschlag,
  getAntragVorschauTage,
  proposeAntragGegenvorschlag,
  rejectAntragGegenvorschlag,
} from '../../services/antragService';
import {
  acceptKorrekturGegenvorschlag,
  proposeKorrekturGegenvorschlag,
  rejectKorrekturGegenvorschlag,
} from '../../services/korrekturService';
import {
  getAuftragArbeitsplan,
  getMitarbeiterArbeitsplan,
  syncArbeitsplaene,
  upsertAuftragArbeitsplan,
  upsertMitarbeiterArbeitsplan,
} from '../../services/arbeitsplanService';
import { saveAussendienstFelder } from '../../services/aussendienstService';
import { startZeitbuchung } from '../../services/zeitbuchungService';
import { useAntragStore, useTimeEntryStore } from '../../store';

const { mockUseAntragState } = vi.hoisted(() => ({
  mockUseAntragState: {
    antraege: [] as Array<Record<string, unknown>>,
    statusFilter: null,
    isLoading: false,
    isSubmitting: false,
    isProcessing: false,
    error: null,
    filterByStatus: vi.fn(),
    withdraw: vi.fn(),
    stornieren: vi.fn(),
    approve: vi.fn(),
    reject: vi.fn(),
    proposeCounter: vi.fn(),
    acceptCounter: vi.fn(),
    rejectCounter: vi.fn(),
    create: vi.fn(),
    fetchAntraege: vi.fn(),
    clearError: vi.fn(),
    reset: vi.fn(),
  },
}));

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAntrag: () => mockUseAntragState,
    useAuth: () => ({
      user: {
        id: 'u-1',
        email: 'admin@timestamps.local',
        vorname: 'Max',
        nachname: 'Mustermann',
        rolle: 'admin',
        tenant_id: 't-1',
        erfasst_eigene_zeit: true,
      },
      isAuthenticated: true,
      isLoading: false,
      isAdmin: true,
      isKolonnenführer: false,
      isBackoffice: true,
      canStampTime: true,
      startroute: '/cockpit',
      checkAuth: vi.fn(),
      logout: vi.fn(),
    }),
  };
});

function flattenKeys(obj: Record<string, unknown>, prefix = ''): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(obj)) {
    const key = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === 'object' && !Array.isArray(v)) {
      Object.assign(out, flattenKeys(v as Record<string, unknown>, key));
    } else if (typeof v === 'string') {
      out[key] = v;
    }
  }
  return out;
}

function axiosOk<T>(data: T): AxiosResponse<T> {
  return { data } as unknown as AxiosResponse<T>;
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe('Wave 3C UI, API Contracts, Stage 3 Anti-Slop & 6-Language i18n/RTL', () => {
  it('verifies 100% 6-language key parity and translated Wave 3C keys (de/en/pl/tr/el/ar)', () => {
    const dicts = { de, en, pl, tr, el, ar } as Record<string, Record<string, unknown>>;
    const deFlat = flattenKeys(de as unknown as Record<string, unknown>);
    const deKeys = Object.keys(deFlat);

    for (const loc of SUPPORTED_LOCALES) {
      const flat = flattenKeys(dicts[loc]);
      for (const key of deKeys) {
        expect(flat[key], `Missing key ${key} in locale ${loc}`).toBeTruthy();
        if (
          loc !== 'de' &&
          (key.startsWith('antraege.') ||
            key.startsWith('korrekturen.') ||
            key.startsWith('timezone.') ||
            key.startsWith('aussendienst.') ||
            key.startsWith('arbeitsplaene.') ||
            key.startsWith('saetze.'))
        ) {
          expect(flat[key], `Untranslated German fallback for ${key} in ${loc}`).not.toBe(deFlat[key]);
        }
      }
    }
    expect(LOCALE_META.ar.dir).toBe('rtl');
  });

  it('calls GET /antraege/vorschau-tage with von_datum, bis_datum, typ, region and renders region selector', async () => {
    const getSpy = vi.spyOn(apiClient, 'get').mockResolvedValue(
      axiosOk({
        von_datum: '2026-05-01',
        bis_datum: '2026-05-08',
        arbeitstage: 5,
        kalendertage: 8,
        feiertage_anzahl: 1,
        abzug_tage: 5,
        zeitmodell_name: 'Handwerk 40h',
        wochen_arbeitstage: 5,
        feiertage_im_zeitraum: [{ datum: '2026-05-01', bezeichnung: 'Tag der Arbeit', halber_tag: false }],
      })
    );

    const preview = await getAntragVorschauTage({
      von_datum: '2026-05-01',
      bis_datum: '2026-05-08',
      typ: 'urlaub',
      region: 'de-by',
    });

    expect(getSpy).toHaveBeenCalledWith(
      '/antraege/vorschau-tage',
      expect.objectContaining({
        params: {
          von_datum: '2026-05-01',
          bis_datum: '2026-05-08',
          typ: 'urlaub',
          region: 'de-by',
        },
      })
    );
    expect(preview.arbeitstage).toBe(5);
    expect(preview.zeitmodell_name).toBe('Handwerk 40h');

    const html = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <AntragCreateForm />
      </I18nProvider>
    );
    expect(html).toContain('data-testid="antrag-region-select"');
    expect(html).toContain('de-by');
    expect(html).toContain('de-nw');
    expect(html).not.toContain('border-blue-');
  });

  it('supports Gegenvorschlag API & UI for both Antraege and Korrekturen', async () => {
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue(axiosOk({ id: 'a-1', status: 'gegenvorschlag' }));

    await proposeAntragGegenvorschlag('a-1', {
      von_datum: '2026-06-10',
      bis_datum: '2026-06-12',
      typ: 'urlaub',
      grund: 'Baustellenengpass in der Vorwoche',
    });
    expect(postSpy).toHaveBeenCalledWith('/antraege/a-1/gegenvorschlag', {
      von_datum: '2026-06-10',
      bis_datum: '2026-06-12',
      typ: 'urlaub',
      grund: 'Baustellenengpass in der Vorwoche',
    });

    await acceptAntragGegenvorschlag('a-1');
    expect(postSpy).toHaveBeenCalledWith('/antraege/a-1/gegenvorschlag-annehmen');

    await rejectAntragGegenvorschlag('a-1', 'Termin unpassend');
    expect(postSpy).toHaveBeenCalledWith('/antraege/a-1/gegenvorschlag-ablehnen', {
      grund: 'Termin unpassend',
    });

    await proposeKorrekturGegenvorschlag('k-1', {
      vorgeschlagener_wert: '2026-12-12T07:15:00+01:00',
      grund: 'Toröffnung dokumentiert um 07:15',
    });
    expect(postSpy).toHaveBeenCalledWith('/korrekturen/k-1/gegenvorschlag', {
      vorgeschlagener_wert: '2026-12-12T07:15:00+01:00',
      grund: 'Toröffnung dokumentiert um 07:15',
    });

    await acceptKorrekturGegenvorschlag('k-1');
    expect(postSpy).toHaveBeenCalledWith('/korrekturen/k-1/gegenvorschlag-annehmen');

    await rejectKorrekturGegenvorschlag('k-1', 'Abweichung zu groß');
    expect(postSpy).toHaveBeenCalledWith('/korrekturen/k-1/gegenvorschlag-ablehnen', {
      grund: 'Abweichung zu groß',
    });

    mockUseAntragState.antraege = [
      {
        id: 'ant-counter-1',
        typ: 'urlaub',
        von_datum: '2026-07-01',
        bis_datum: '2026-07-05',
        status: 'gegenvorschlag',
        gegenvorschlag_von_datum: '2026-07-08',
        gegenvorschlag_bis_datum: '2026-07-12',
        gegenvorschlag_typ: 'urlaub',
        gegenvorschlag_grund: 'Kolonne in KW27 voll ausgelastet',
        created_at: '2026-06-01T10:00:00Z',
      },
    ];

    const listHtml = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <AntragList />
      </I18nProvider>
    );
    expect(listHtml).toContain('data-testid="antrag-counter-box-ant-counter-1"');
    expect(listHtml).toContain('data-testid="antrag-accept-counter-ant-counter-1"');
    expect(listHtml).toContain('data-testid="antrag-reject-counter-ant-counter-1"');
    expect(listHtml).toContain('Kolonne in KW27 voll ausgelastet');

    const badgeHtml = renderToStaticMarkup(<AntragStatusBadge status="gegenvorschlag" />);
    expect(badgeHtml).toContain('Gegenvorschlag');

    const korrChipHtml = renderToStaticMarkup(<KorrekturStatusChip status="gegenvorschlag" />);
    expect(korrChipHtml).toContain('Gegenvorschlag');

    const approvalHtml = renderToStaticMarkup(<AntragApprovalPanel />);
    expect(approvalHtml).toContain('Gegenvorschlag');

    useAntragStore.getState().reset();
    mockUseAntragState.antraege = [];
  });

  it('renders abroad timezone selector with all required IANA zones and persists event_timezone on clockin', async () => {
    const zones = STANDARD_IANA_TIMEZONES.map((z) => z.value);
    for (const expected of [
      'Europe/Berlin',
      'Europe/Athens',
      'Europe/Zurich',
      'Europe/Warsaw',
      'Europe/Istanbul',
      'Asia/Dubai',
      'Asia/Makassar',
      'America/New_York',
      'UTC',
    ]) {
      expect(zones).toContain(expected);
    }

    const berlinHtml = renderToStaticMarkup(
      <TimezoneSelector value="Europe/Berlin" onChange={vi.fn()} />
    );
    expect(berlinHtml).toContain('data-testid="timezone-readonly-chip"');
    expect(berlinHtml).toContain('data-testid="timezone-edit-toggle-btn"');
    expect(berlinHtml).not.toContain('data-testid="event-timezone-select"');
    expect(berlinHtml).not.toContain('abroad-timezone-notice');

    const expandedHtml = renderToStaticMarkup(
      <TimezoneSelector value="Europe/Berlin" onChange={vi.fn()} defaultEditing />
    );
    expect(expandedHtml).toContain('data-testid="event-timezone-select"');

    const dubaiHtml = renderToStaticMarkup(
      <TimezoneSelector value="Asia/Dubai" onChange={vi.fn()} />
    );
    expect(dubaiHtml).toContain('data-testid="abroad-timezone-notice"');
    expect(dubaiHtml).toContain('data-testid="reset-device-timezone-btn"');
    expect(dubaiHtml).toContain('Asia/Dubai');
    expect(dubaiHtml).toContain('Europe/Berlin');

    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue(
      axiosOk({ id: 'ze-1', typ: 'kommen', timestamp: '2026-12-12T08:00:00Z' })
    );
    vi.spyOn(apiClient, 'get').mockResolvedValue(axiosOk([]));
    (navigator as { onLine: boolean }).onLine = true;
    useTimeEntryStore.getState().reset();
    useTimeEntryStore.getState().setSelectedTimezone('Europe/Athens');
    await useTimeEntryStore.getState().performClockIn({ typ: 'kommen' });

    expect(postSpy).toHaveBeenCalledWith(
      '/zeiterfassung/clockin',
      expect.objectContaining({
        typ: 'kommen',
        event_timezone: 'Europe/Athens',
      })
    );
  });

  it('supports Aussendienst overnight fields, Regiebericht flags and Zeitbuchung ist_produktiv', async () => {
    const putSpy = vi.spyOn(apiClient, 'put').mockResolvedValue(axiosOk({}));
    await saveAussendienstFelder('zb-1', {
      uebernachtung: true,
      uebernachtung_pauschale_eur: '20.00',
      uebernachtung_ort: 'München',
      kilometer: '142.5',
    });
    expect(putSpy).toHaveBeenCalledWith('/aussendienst/buchungen/zb-1', {
      uebernachtung: true,
      uebernachtung_pauschale_eur: '20.00',
      uebernachtung_ort: 'München',
      kilometer: '142.5',
    });

    const rbHtml = renderToStaticMarkup(
      <RegieberichtForm
        bericht={{
          id: 'rb-1',
          auftrag_id: 'auf-1',
          bericht_nummer: 'RB-2026-001',
          titel: 'Montage',
          status: 'offen',
          unterschrift_vorhanden: false,
          pdf_vorhanden: false,
          ist_produktiv: true,
          uebernachtung: true,
          kilometer: '85.0',
        }}
        onGespeichert={vi.fn()}
      />
    );
    expect(rbHtml).toContain('data-testid="rb-ist-produktiv"');
    expect(rbHtml).toContain('data-testid="rb-uebernachtung"');
    expect(rbHtml).toContain('data-testid="rb-kilometer"');

    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue(axiosOk([]));
    await startZeitbuchung({
      modus: 'einzelbuchung',
      auftrag_id: 'a-1',
      ist_produktiv: false,
      unproduktiv_grund: 'Rüstzeit Baustelle',
    });
    expect(postSpy).toHaveBeenCalledWith('/zeitbuchungen', {
      modus: 'einzelbuchung',
      auftrag_id: 'a-1',
      ist_produktiv: false,
      unproduktiv_grund: 'Rüstzeit Baustelle',
    });

    const bannerHtml = renderToStaticMarkup(
      <MemoryRouter>
        <AktivBuchungBanner
          aktive={{
            id: 'zb-99',
            tenant_id: 't-1',
            user_id: 'u-1',
            auftrag_id: 'a-1',
            auftrag_name: 'Rohbau Nord',
            start_zeit: '2026-12-12T07:00:00Z',
            is_storniert: false,
            created_at: '2026-12-12T07:00:00Z',
            ist_produktiv: false,
            unproduktiv_grund: 'Rüstzeit',
          }}
          busy={false}
          kannStornieren={false}
          onBeenden={vi.fn()}
          onStorno={vi.fn()}
          onNotizSpeichern={vi.fn()}
        />
      </MemoryRouter>
    );
    expect(bannerHtml).toContain('Unproduktiv: Rüstzeit');
  });

  it('calls bidirectional arbeitsplaene API and renders employee/order views cleanly in ar RTL', async () => {
    const getSpy = vi.spyOn(apiClient, 'get').mockResolvedValue(axiosOk({ plan_eintraege: [] }));
    const putSpy = vi.spyOn(apiClient, 'put').mockResolvedValue(axiosOk({ angelegt: 1 }));
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue(
      axiosOk({ extern_quelle: 'ui', anzahl: { angelegt: 1, aktualisiert: 0, unveraendert: 0 }, ergebnisse: [] })
    );

    await getMitarbeiterArbeitsplan('m-1', '2026-12-01', '2026-12-07');
    expect(getSpy).toHaveBeenCalledWith('/arbeitsplaene/mitarbeiter/m-1', {
      params: { von_datum: '2026-12-01', bis_datum: '2026-12-07' },
    });

    await getAuftragArbeitsplan('a-1', '2026-12-01', '2026-12-07');
    expect(getSpy).toHaveBeenCalledWith('/arbeitsplaene/auftraege/a-1', {
      params: { von_datum: '2026-12-01', bis_datum: '2026-12-07' },
    });

    await upsertMitarbeiterArbeitsplan('m-1', {
      eintraege: [{ titel: 'Rohbau', start: '2026-12-01T07:00:00Z', ende: '2026-12-01T15:30:00Z' }],
      force: true,
    });
    expect(putSpy).toHaveBeenCalledWith('/arbeitsplaene/mitarbeiter/m-1', expect.objectContaining({ force: true }));

    await upsertAuftragArbeitsplan('a-1', {
      mitarbeiter_ids: ['m-1', 'm-2'],
      titel: 'Rohbau',
      start: '2026-12-01T07:00:00Z',
      ende: '2026-12-01T15:30:00Z',
    });
    expect(putSpy).toHaveBeenCalledWith('/arbeitsplaene/auftraege/a-1', expect.objectContaining({ mitarbeiter_ids: ['m-1', 'm-2'] }));

    await syncArbeitsplaene({ extern_quelle: 'erp', eintraege: [] });
    expect(postSpy).toHaveBeenCalledWith('/arbeitsplaene/sync', { extern_quelle: 'erp', eintraege: [] });

    const arHtml = renderToStaticMarkup(
      <I18nProvider initialLocale="ar">
        <ArbeitsplanZuweisungPanel
          vonDatum="2026-12-01"
          bisDatum="2026-12-07"
          mitarbeiter={[{ id: 'm-1', name: 'Max' }]}
          auftraege={[{ id: 'a-1', name: 'Neubau' }]}
        />
        <StundensaetzeSection />
      </I18nProvider>
    );
    expect(arHtml).toContain('data-testid="arbeitsplan-zuweisung-panel"');
    expect(arHtml).toContain('خطط العمل ثنائية الاتجاه');
    expect(arHtml).toContain('سجل GoBD');
  });

  it('enforces Stage 3 Anti-Slop rules across updated components (no animate-pulse, shadow-xl, or SaaS blue)', () => {
    const durationHtml = renderToStaticMarkup(<WorkDurationDisplay />);
    expect(durationHtml).toContain('data-testid="work-duration-split"');
    expect(durationHtml).not.toContain('text-blue-600');

    const breachHtml = renderToStaticMarkup(
      <DataBreachAlert
        breachId="12345678-aaaa"
        description="Test"
        riskLevel="HIGH"
        status="NOTIFICATION_PENDING"
        isOverdue
      />
    );
    expect(breachHtml).not.toContain('animate-pulse');
    expect(breachHtml).toContain('zr-schichtkante-blockiert');

    const kapHtml = renderToStaticMarkup(<KapazitaetsStreifen kapazitaet={null} laden />);
    expect(kapHtml).not.toContain('animate-pulse');

    const einsatzHtml = renderToStaticMarkup(
      <EinsatzDialog
        zelle={{
          zeile: {
            zeile_id: 'm1',
            ressource_typ: 'mitarbeiter',
            mitarbeiter_id: 'm1',
            kennzeichen: null,
            kategorie: null,
            name: 'Max',
            abteilung: null,
            kolonne_id: null,
            kolonne_name: null,
            qualifikation_id: null,
            qualifikation_name: null,
            abwesenheiten: [],
            einsaetze: [],
            konflikte: [],
          },
          datum: '2026-12-12',
          slot: 'tag',
          einsatz: null,
        }}
        optionen={{ abteilungen: [], kolonnen: [], auftraege: [], maschinen: [], qualifikationen: [] }}
        alleZeilen={null}
        ressourcenZeilen={[]}
        defaultTyp="mitarbeiter"
        land="DE"
        range={null}
        onRessourceAnlegen={vi.fn()}
        onSpeichern={vi.fn()}
        onStorno={vi.fn()}
        onClose={vi.fn()}
      />
    );
    expect(einsatzHtml).not.toContain('shadow-xl');

    const emptyHtml = renderToStaticMarkup(
      <EmptyState title="Leer" description="Keine Daten" actionLabel="Neu" onAction={vi.fn()} />
    );
    expect(emptyHtml).toContain('zr-schichtkante-ruht');

    const alertHtml = renderToStaticMarkup(
      <InlineAlert variant="warning" title="Hinweis">Test</InlineAlert>
    );
    expect(alertHtml).toContain('zr-schichtkante-pause');
    expect(formatKorrekturWert({ wert: '2026-12-10T07:15:00Z' }, 'timestamp')).toContain('10.12.2026');
    expect(renderToStaticMarkup(<SyncStatusIndicator status="SYNCED" onSync={vi.fn()} />)).not.toContain('bg-blue-');
    expect(typeof MeineKorrekturen).toBe('function');
  });
});
