import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { RechtsKompassSection } from '../RechtsKompassSection';
import { VerfahrensdokuKarte } from '../../audit/VerfahrensdokuKarte';
import {
  LEGAL_COMPASS_ENTRIES,
  OFFICIAL_PRIMARY_SOURCES,
  OPEN_SOURCE_CONTRIBUTION_URL,
} from '../../../data/legalCompassContent';

describe('RechtsKompass & GoBD Verfahrensdokumentation (Wave 8A)', () => {
  it('trennt belegbare Prüfungen ehrlich von offenen Rechtsfragen inkl. BAG 5 AZR 51/24', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <RechtsKompassSection />
      </MemoryRouter>
    );
    expect(html).toContain('data-testid="rechtskompass-section"');
    expect(html).toContain('BAG 5 AZR 51/24');
    expect(html).toContain('EuGH C-55/18');
    expect(html).toContain(OPEN_SOURCE_CONTRIBUTION_URL);
    expect(LEGAL_COMPASS_ENTRIES.some((e) => e.status === 'validiert')).toBe(true);
    expect(LEGAL_COMPASS_ENTRIES.some((e) => e.status === 'offen')).toBe(true);
    expect(OFFICIAL_PRIMARY_SOURCES.length).toBeGreaterThanOrEqual(4);
  });

  it('filtert Eintraege per searchQuery und rendert VerfahrensdokuKarte', () => {
    const filtered = renderToStaticMarkup(
      <MemoryRouter>
        <RechtsKompassSection searchQuery="5 AZR 51/24" />
      </MemoryRouter>
    );
    expect(filtered).toContain('Pausenabzug');

    const karte = renderToStaticMarkup(<VerfahrensdokuKarte />);
    expect(karte).toContain('data-testid="verfahrensdoku-karte"');
    expect(karte).toContain('GoBD');
    expect(karte).toContain('BetrVG');
  });
});
