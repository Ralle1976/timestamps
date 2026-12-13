/**
 * Wave 3A UI & i18n Regression Tests:
 * - InboxPage D1 metrik/status i18n-Keys in allen 6 Sprachen (de/en/pl/tr/el/ar)
 * - ZeitkartePanel Mode Switch (Rohstempel <-> Bewertet) & Zwei-Ebenen-Notizen
 * - MonatsabschlussPage D6 + FotoAnnotationEditor + AuftragAktePage
 */
import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';

import de from '../../locales/de.json';
import en from '../../locales/en.json';
import pl from '../../locales/pl.json';
import tr from '../../locales/tr.json';
import el from '../../locales/el.json';
import ar from '../../locales/ar.json';

import { ZeitkartePanel } from '../../components/analytics/ZeitkartePanel';
import { STANDARD_BAUAKTE_ORDNER } from '../../services/bauakteService';
import { AuftragAktePage } from '../AuftragAktePage';
import { MonatsabschlussPage } from '../MonatsabschlussPage';

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAuth: () => ({
      user: {
        id: '11111111-1111-1111-1111-111111111111',
        email: 'admin@demo.timestamps.local',
        vorname: 'Sabine',
        nachname: 'Mustermann',
        name: 'Sabine Mustermann',
        rolle: 'admin',
        tenant_id: '22222222-2222-2222-2222-222222222222',
        erfasst_eigene_zeit: false,
        preferred_locale: 'de',
      },
      isAdmin: true,
      isKolonnenführer: false,
      isBackoffice: true,
      isReadOnly: false,
      canStampTime: false,
      isAuthenticated: true,
      isLoading: false,
      logout: vi.fn(),
      checkAuth: vi.fn(),
    }),
  };
});

describe('Wave 3A i18n, Zeitkarte, Monatsabschluss & Bauakte UI', () => {
  it('hat vollstaendige D1-Status-/Metrik-Keys in allen 6 Sprachen inkl. Arabisch RTL', () => {
    const locales = [de, en, pl, tr, el, ar] as Array<{
      d1?: {
        rawGross?: string;
        recordedBreak?: string;
        autoDeduction?: string;
        minutesUnit?: string;
        state?: Record<string, string>;
      };
    }>;
    for (const loc of locales) {
      expect(loc.d1?.rawGross).toBeTruthy();
      expect(loc.d1?.recordedBreak).toBeTruthy();
      expect(loc.d1?.autoDeduction).toBeTruthy();
      expect(loc.d1?.minutesUnit).toBeTruthy();
      expect(loc.d1?.state?.AUTO_BREAK_UNREVIEWED).toBeTruthy();
      expect(loc.d1?.state?.REMINDED_EMPLOYEE).toBeTruthy();
      expect(loc.d1?.state?.RESOLVED_REAL_BREAK).toBeTruthy();
      expect(loc.d1?.state?.OVERRIDDEN_WORKED_THROUGH).toBeTruthy();
    }
    expect(ar.d1?.rawGross).not.toBe(de.d1?.rawGross);
  });

  it('rendert ZeitkartePanel mit 1-Klick-Umschalter Bewertet <-> Rohstempel (GoBD) & Zeitkarte PDF', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <ZeitkartePanel
          zeitraum="monat"
          onZeitraumChange={vi.fn()}
          stichtag="2026-12-12"
          onStichtagChange={vi.fn()}
          canExport
          exporting={null}
          onExport={vi.fn()}
        />
      </MemoryRouter>
    );
    expect(html).toContain('data-testid="d4-mode-switch"');
    expect(html).toContain('Bewertet');
    expect(html).toContain('Rohstempel (GoBD)');
    expect(html).toContain('Zeitkarte PDF');
  });

  it('rendert MonatsabschlussPage & AuftragAktePage ohne rohe Blueprint-Codes', () => {
    const d6Html = renderToStaticMarkup(
      <MemoryRouter>
        <MonatsabschlussPage />
      </MemoryRouter>
    );
    expect(d6Html).toContain('Monatsabschluss');
    expect(d6Html).not.toContain('§ 12.');

    const akteHtml = renderToStaticMarkup(
      <MemoryRouter>
        <AuftragAktePage />
      </MemoryRouter>
    );
    expect(akteHtml).not.toContain('§ 5.4');
    expect(STANDARD_BAUAKTE_ORDNER).toEqual([
      'Allgemein',
      'Pläne & Statik',
      'Aufmaß & Fotos',
      'Regie & Protokolle',
      'Abnahme',
    ]);
  });
});
