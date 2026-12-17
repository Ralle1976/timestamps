import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import type { Zeitbuchung } from '../../../types';
import { AktivBuchungBanner } from '../AktivBuchungBanner';
import { BuchungNotizFelder } from '../BuchungNotizFelder';

const SRC_ROOT = resolve(__dirname, '../../..');

describe('Kundennotiz Sichtbarkeit (#89)', () => {
  it('rendert Kundenrelevant-Zustand in BuchungNotizFelder & AktivBuchungBanner', () => {
    const felderHtml = renderToStaticMarkup(
      <MemoryRouter>
        <BuchungNotizFelder
          auftragId=""
          istProduktiv
          unproduktivGrund=""
          notiz="Rohr verlegt"
          notizSichtbarkeit="kundenrelevant"
          onChangeIstProduktiv={() => {}}
          onChangeUnproduktivGrund={() => {}}
          onChangeNotiz={() => {}}
          onChangeNotizSichtbarkeit={() => {}}
        />
      </MemoryRouter>
    );
    expect(felderHtml).toContain('Leistungstext für Kundenbericht / Regiebericht');
    expect(felderHtml).toContain('aria-pressed="true"');

    const aktiveBuchung: Zeitbuchung = {
      id: 'zb-1',
      tenant_id: 't-1',
      user_id: 'u-1',
      auftrag_id: 'a-1',
      auftrag_name: 'Baustelle Nord',
      leistung_name: 'Montage',
      start_zeit: '2026-12-17T08:00:00Z',
      intern_notiz: 'Intern-Hinweis',
      kunden_leistungsbeschreibung: 'Kundentext',
      ist_produktiv: true,
      ist_bezahlt: true,
      is_storniert: false,
      created_at: '2026-12-17T08:00:00Z',
    };

    const bannerHtml = renderToStaticMarkup(
      <MemoryRouter>
        <AktivBuchungBanner
          aktive={aktiveBuchung}
          busy={false}
          kannStornieren={false}
          onBeenden={() => {}}
          onStorno={() => {}}
          onNotizSpeichern={async () => aktiveBuchung}
        />
      </MemoryRouter>
    );
    expect(bannerHtml).toContain('Intern-Hinweis');
    expect(bannerHtml).toContain('Kundentext');
  });

  it('verwendet in Typdefinition und Time-Komponenten ausschliesslich kundenrelevant statt kunde', () => {
    const dbTypes = readFileSync(resolve(SRC_ROOT, 'types/database.ts'), 'utf-8');
    expect(dbTypes).toContain("export type NotizSichtbarkeit = 'intern' | 'kundenrelevant';");

    for (const rel of [
      'components/time/BuchungNotizFelder.tsx',
      'components/time/AuftragBuchungPanel.tsx',
      'components/time/AktivBuchungBanner.tsx',
    ]) {
      const code = readFileSync(resolve(SRC_ROOT, rel), 'utf-8');
      expect(code).not.toMatch(/['"]kunde['"]/);
      expect(code).toContain("'kundenrelevant'");
    }
  });
});
