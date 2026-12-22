import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { I18nProvider } from '../../i18n';
import { ConfirmDialog } from '../common/ConfirmDialog';
import { AntragApprovalPanel } from '../antrag/AntragApprovalPanel';
import { AntragKontextZusammenfassung } from '../antrag/AntragKontextZusammenfassung';
import { AntragPruefKontextCard, AntragWarnhinweise } from '../antrag/AntragPruefKontextCard';
import { hatKritischeWarnung, pruefKontextFuerAntrag } from '../antrag/antragPruefKontext';
import { AntragAuswahl } from '../antrag/AntragAuswahl';
import { MODULE_GUIDES } from '../../data/helpContent';
import type { AntragPruefKontext, AntragResponse } from '../../types';

const URLAUB: AntragResponse = {
  id: 'aaaa1111-1111-1111-1111-111111111111',
  mitarbeiter_name: 'Max Ausgeschieden',
  mitarbeiter_aktiv: false,
  mitarbeiter_austrittsdatum: '2026-06-30',
  typ: 'urlaub',
  von_datum: '2026-07-06',
  bis_datum: '2026-07-10',
  status: 'offen',
  created_at: '2026-06-15T09:00:00Z',
};

const KONTEXT_UEBERSCHRITTEN: AntragPruefKontext = {
  antrag_id: URLAUB.id,
  mitarbeiter_id: '22345678-1234-1234-1234-123456789014',
  mitarbeiter_name: 'Max Ausgeschieden',
  mitarbeiter_aktiv: false,
  austrittsdatum: '2026-06-30',
  ausgeschieden: true,
  beschaeftigungsstatus: 'ausgeschieden',
  antrag_nach_austritt: true,
  urlaubskonto_vorhanden: true,
  jahr: 2026,
  jahresanspruch_tage: 15.0,
  verbraucht_tage: 12.0,
  resturlaub_tage: 3.0,
  beantragte_arbeitstage: 5.0,
  geschaetzte_stunden: 40.0,
  resturlaub_nach_genehmigung: -2.0,
  resturlaub_ueberschritten: true,
  kollisionen: [],
  warnungen: [
    'Mitarbeiter zum 30.06.2026 ausgeschieden.',
    'Antragszeitraum (06.07.2026 – 10.07.2026) reicht über das Austrittsdatum (30.06.2026) hinaus.',
  ],
};

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAntrag: () => ({
      antraege: [],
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
    }),
  };
});

describe('Issue #127: Anträge Genehmigungs-Kontext, Rückfrage & Hilfe-Doku', () => {
  it('rendert ConfirmDialog mit strukturiertem Zusatz-Kontext und beiden >=44px Buttons', () => {
    const html = renderToStaticMarkup(
      <ConfirmDialog
        isOpen={true}
        title="Antrag trotz Warnhinweis genehmigen?"
        message="Max Mustermann · Urlaub (U) (06.07.2026 – 10.07.2026)"
        confirmLabel="Trotzdem genehmigen"
        cancelLabel="Abbrechen"
        confirmVariant="success"
        onConfirm={vi.fn()}
        onCancel={vi.fn()}
      >
        <div data-testid="approval-confirm-summary">
          <span>Ausgeschieden zum 30.06.2026</span>
          <span>Resturlaub: 3,0 Tage</span>
        </div>
      </ConfirmDialog>
    );

    expect(html).toContain('role="dialog"');
    expect(html).toContain('Antrag trotz Warnhinweis genehmigen?');
    expect(html).toContain('06.07.2026 – 10.07.2026');
    expect(html).toContain('Ausgeschieden zum 30.06.2026');
    expect(html).toContain('Resturlaub: 3,0 Tage');
    expect(html).toContain('Trotzdem genehmigen');
    expect(html).toContain('Abbrechen');
    expect(html).toContain('min-h-[44px]');
  });

  it('rendert AntragApprovalPanel mit Kontext-Hinweis', () => {
    const html = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <AntragApprovalPanel />
      </I18nProvider>
    );
    expect(html).toContain('Antrag prüfen');
    expect(html).toContain('Resturlaub, Beschäftigungsstatus');
  });

  it('dokumentiert den kontextgestützten Genehmigungsablauf in helpContent.ts', () => {
    const entry = MODULE_GUIDES.find((g) => g.route === '/antraege');
    expect(entry).toBeDefined();
    const joined = `${entry?.description} ${(entry?.steps ?? []).join(' ')}`;
    expect(joined).toContain('Resturlaub');
    expect(joined).toContain('ausgeschieden');
    expect(joined).toContain('Team-Kollisionen');
    expect(joined).toContain('Rückfrage');
  });
});

describe('Prüf-Kontext-Karte und Dialog-Zusammenfassung bei nicht geladenem Kontext', () => {
  it('sagt "nicht geladen" statt "Kein Konto", wenn der Prüf-Kontext nicht geladen wurde', () => {
    const html = renderToStaticMarkup(
      <AntragKontextZusammenfassung kontext={null} antrag={URLAUB} statusLabel="Aktiv" />,
    );

    expect(html.match(/nicht geladen/g)).toHaveLength(3);
    expect(html).not.toContain('Kein Konto');
    expect(hatKritischeWarnung(null)).toBe(false);
  });

  it('zeigt "Kein Konto" nur bei geladenem Kontext ohne Urlaubskonto', () => {
    const html = renderToStaticMarkup(
      <AntragKontextZusammenfassung
        kontext={{ ...KONTEXT_UEBERSCHRITTEN, urlaubskonto_vorhanden: false }}
        antrag={URLAUB}
        statusLabel="Aktiv"
      />,
    );

    expect(html).toContain('Kein Konto');
    expect(html).not.toContain('nicht geladen');
    expect(html).toContain('5,0 Tage');
  });

  it('zeigt Resturlaub vor → nach Genehmigung und markiert die Überschreitung', () => {
    const html = renderToStaticMarkup(
      <AntragKontextZusammenfassung
        kontext={KONTEXT_UEBERSCHRITTEN}
        antrag={URLAUB}
        statusLabel="Ausgeschieden zum 30.06.2026"
      />,
    );

    expect(html).toContain('Ausgeschieden zum 30.06.2026');
    expect(html).toContain('5,0 Tage · 40,0 Std.');
    expect(html).toContain('3,0 Tage → -2,0 Tage');
    expect(hatKritischeWarnung(KONTEXT_UEBERSCHRITTEN)).toBe(true);
  });

  it('zeigt den Ladefehler auf der Karte, ohne Kontext-Zahlen zu erfinden', () => {
    const html = renderToStaticMarkup(
      <AntragPruefKontextCard
        kontext={null}
        selectedRequest={URLAUB}
        statusInfo={{ label: 'Inaktiv / deaktiviert', tone: 'danger' }}
        loadingKontext={false}
        kontextError="Netzwerkfehler"
      />,
    );

    expect(html).toContain('data-testid="approval-context-card"');
    expect(html).toContain('Prüf-Kontext konnte nicht vollständig geladen werden: Netzwerkfehler');
    expect(html).not.toContain('approval-resturlaub-box');
    expect(html).not.toContain('Kein Urlaubskonto');
  });
});

describe('Antrag-Auswahl (Select ab sm, Liste auf schmalen Screens)', () => {
  it('führt Select und Liste auf dieselben Anträge mit DE-Datum und kennzeichnet die Auswahl', () => {
    const urlaubMitGrund: AntragResponse = { ...URLAUB, grund: 'Sommerurlaub nach Austritt' };
    const aktiv: AntragResponse = {
      ...URLAUB,
      id: 'bbbb2222-2222-2222-2222-222222222222',
      mitarbeiter_name: 'Lukas Aktiv',
      mitarbeiter_aktiv: true,
      mitarbeiter_austrittsdatum: null,
      von_datum: '2026-08-03',
      bis_datum: '2026-08-05',
      grund: '',
    };
    const html = renderToStaticMarkup(
      <AntragAuswahl openRequests={[urlaubMitGrund, aktiv]} value={urlaubMitGrund.id} onChange={vi.fn()} />,
    );

    expect(html).toContain(
      'Max Ausgeschieden · Urlaub (U) (06.07.2026 – 10.07.2026) · Austritt 30.06.2026 — Sommerurlaub nach Austritt'
    );
    expect(html).toContain('data-testid="approval-auswahl-liste"');
    expect(html).toContain('Austritt 30.06.2026 — Sommerurlaub nach Austritt');
    expect(html.match(/aria-pressed="true"/g)).toHaveLength(1);
    expect(html.match(/aria-pressed="false"/g)).toHaveLength(1);
    expect(html).not.toContain('2026-07-06');
  });
});

describe('Prüf-Kontext-Karte: Hierarchie und Datumsbereiche', () => {
  it('setzt den Status neben den Namen, den Umfang als eigene Zahlzeile und Warnungen mit Kopf', () => {
    const html = renderToStaticMarkup(
      <AntragPruefKontextCard
        kontext={KONTEXT_UEBERSCHRITTEN}
        selectedRequest={URLAUB}
        statusInfo={{ label: 'Ausgeschieden zum 30.06.2026', tone: 'danger' }}
        loadingKontext={false}
        kontextError={null}
      />,
    );
    const name = html.indexOf('Max Ausgeschieden</p>');
    const badge = html.indexOf('data-testid="approval-employee-status-badge"');
    const zeitraum = html.indexOf('data-testid="approval-zeitraum"');
    const umfang = html.indexOf('data-testid="approval-umfang"');
    expect(name).toBeGreaterThan(-1);
    expect(badge).toBeGreaterThan(name);
    expect(zeitraum).toBeGreaterThan(badge);
    expect(umfang).toBeGreaterThan(zeitraum);

    expect(html).toContain('>5,0</span>');
    expect(html).toContain('>Tage</span>');
    expect(html).toContain('>40,0</span>');
    expect(html).not.toContain('(5,0 Tage');
    expect(html).toContain('Warnhinweise (2)');
    expect(html).toContain('<span class="whitespace-nowrap">06.07.2026 – 10.07.2026</span>) reicht über');
  });

  it('hält Datumsbereiche in Warnsätzen zusammen und lässt andere Gedankenstriche frei', () => {
    const html = renderToStaticMarkup(
      <AntragWarnhinweise
        warnungen={['Antragszeitraum (06.07.2026 – 10.07.2026) hinaus.', 'Urlaub – Sonderurlaub']}
      />,
    );

    expect(html.match(/whitespace-nowrap/g)).toHaveLength(1);
    expect(html).toContain('Urlaub – Sonderurlaub');
    expect(html.match(/text-wrap:balance/g)).toHaveLength(2);
  });

  it('verwirft veralteten Prüf-Kontext einer anderen Antrags-ID beim Laden (#310)', () => {
    const anderesId = 'bbbb2222-2222-2222-2222-222222222222';
    const aktiver = pruefKontextFuerAntrag(
      { ...KONTEXT_UEBERSCHRITTEN, genehmigung_geblockt: true },
      URLAUB.id,
    );
    const veraltet = pruefKontextFuerAntrag(
      { ...KONTEXT_UEBERSCHRITTEN, genehmigung_geblockt: true },
      anderesId,
    );

    expect(aktiver?.antrag_id).toBe(URLAUB.id);
    expect(veraltet).toBeNull();
    expect(hatKritischeWarnung(veraltet)).toBe(false);
  });
});
