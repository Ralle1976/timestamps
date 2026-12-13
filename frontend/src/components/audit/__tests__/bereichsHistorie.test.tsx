import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { BereichsHistorieButton } from '../BereichsHistorieButton';
import { aktionLabel } from '../auditLabels';
import { AuditTimelineList } from '../AuditTimelineList';

describe('BereichsHistorie & AuditTimeline', () => {
  it('uebersetzt fachliche Aktionsnamen lesbar', () => {
    expect(aktionLabel('branchen_preset_gesetzt')).toBe('Branchen-Preset geändert');
    expect(aktionLabel('mfa_policy_aktualisiert')).toBe('2FA-Policy aktualisiert');
  });

  it('rendert den BereichsHistorieButton mit Zugangs-Button', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <BereichsHistorieButton bereich="branchen" />
      </MemoryRouter>
    );
    expect(html).toContain('Änderungshistorie');
  });

  it('rendert Alt/Neu-Diff und Audit-Link im Timeline-Element', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <AuditTimelineList
          showObjectLink
          items={[
            {
              id: '11111111-1111-1111-1111-111111111111',
              sequence_number: 12,
              aktion: 'branchen_preset_gesetzt',
              entitaet_typ: 'tenant_settings',
              entitaet_id: '22222222-2222-2222-2222-222222222222',
              user_name: 'Admin Tester',
              timestamp: '2026-12-09T10:00:00Z',
              alt_wert: { preset: 'bau_handwerk' },
              neuer_wert: { preset: 'buero_agentur' },
              current_hash: 'abcdef1234567890',
              hash_version: 2,
            },
          ]}
        />
      </MemoryRouter>
    );
    expect(html).toContain('Branchen-Preset geändert');
    expect(html).toContain('Branchenvorlage');
    expect(html).toContain('Bau &amp; Handwerk');
    expect(html).toContain('Büro &amp; Agentur');
    expect(html).not.toContain('bau_handwerk');
    expect(html).not.toContain('buero_agentur');
    expect(html).toContain('Objekt im GoBD-Audit prüfen');
  });
});
