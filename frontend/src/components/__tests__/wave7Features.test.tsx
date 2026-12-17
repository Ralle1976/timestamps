import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../../i18n';

const { mockAuth } = vi.hoisted(() => ({
  mockAuth: {
    user: {
      id: 'u-adm',
      email: 'admin@example.com',
      vorname: 'Sabine',
      nachname: 'Mustermann',
      rolle: 'admin',
      tenant_id: 't-1',
      erfasst_eigene_zeit: false,
    },
    isAuthenticated: true,
    isAdmin: true,
    isKolonnenführer: false,
    canStampTime: false,
  },
}));

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAuth: () => mockAuth,
    useModuleFlags: () => ({ geladen: true, istAktiv: () => true }),
  };
});

import { DesignBrandingCard } from '../settings/DesignBrandingCard';
import { DemoLandingGuide } from '../layout/DemoLandingGuide';
import { setCachedDemoMode } from '../layout/demoUtils';
import { EmployeeAvatar } from '../common/EmployeeAvatar';
import { KioskTerminal } from '../kiosk/KioskTerminal';
import { VideoGuidesSection } from '../common/VideoGuidesSection';
import { needsDemoRoleSwitch } from '../layout/demoUtils';
import { DEMO_STEP_VIDEOS } from '../../data/videoGuides';
import {
  applyTenantThemeToDom,
  sanitizeBranding,
  THEME_PRESET_LIST,
  UI_VARIANT_LIST,
} from '../../theme';

describe('Wave 7 UI: 4 Optische Varianten, Mitarbeiterfoto & DACH-Rechtssicherheit', () => {
  it('bietet alle 5 strukturellen UI-Varianten inkl. sanitizeBranding Default-Fallback', () => {
    expect(UI_VARIANT_LIST).toHaveLength(5);
    expect(THEME_PRESET_LIST).toHaveLength(5);
    expect(sanitizeBranding({ theme_preset: 'bau_orange' }).ui_variant).toBe('saas_modern');
    expect(
      sanitizeBranding({ theme_preset: 'industrie_blau', ui_variant: 'saas_modern' }).ui_variant
    ).toBe('saas_modern');

    const attrs: Record<string, string> = {};
    const origDoc = globalThis.document;
    (globalThis as unknown as { document: unknown }).document = {
      documentElement: {
        setAttribute: (k: string, v: string) => {
          attrs[k] = v;
        },
        style: {
          setProperty: () => undefined,
          colorScheme: 'light',
        },
      },
    };
    try {
      applyTenantThemeToDom(
        {
          theme_preset: 'buero_smaragd',
          brand_accent_hex: null,
          brand_name_override: null,
          ui_variant: 'kontrast_barrierefrei',
        },
        'dark'
      );
      expect(attrs['data-theme']).toBe('dark');
      expect(attrs['data-ui-variant']).toBe('kontrast_barrierefrei');
    } finally {
      (globalThis as unknown as { document: unknown }).document = origDoc;
    }
  });

  it('rendert alle 5 optischen Stil-Varianten in DesignBrandingCard', () => {
    const html = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <DesignBrandingCard />
      </I18nProvider>
    );
    expect(html).toContain('data-testid="ui-variant-selector"');
    for (const v of UI_VARIANT_LIST) {
      expect(html).toContain(`data-testid="ui-variant-${v.key}"`);
    }
  });

  it('zeigt optische Varianten & DACH-Rechtssicherheit (EuGH/BAG/MiLoG/DSGVO) auf der Demo-Landingpage', () => {
    setCachedDemoMode(true);
    let html = '';
    try {
      html = renderToStaticMarkup(
        <MemoryRouter>
          <I18nProvider initialLocale="de">
            <DemoLandingGuide />
          </I18nProvider>
        </MemoryRouter>
      );
    } finally {
      setCachedDemoMode(false);
    }

    expect(html).toContain('data-testid="landing-design-showcase"');
    expect(html).toContain('data-testid="landing-variant-saas_modern"');
    expect(html).toContain('data-testid="landing-compliance-benchmark"');
    expect(html).toContain('EuGH C-55/18');
    expect(html).toContain('BAG 1 ABR 22/21');
    expect(html).toContain('Art. 6 Abs. 1 lit. a');
  });

  it('rendert EmployeeAvatar mit Initialen-Fallback und in KioskTerminal', () => {
    const avatarHtml = renderToStaticMarkup(
      <EmployeeAvatar mitarbeiterId="ma-1" name="Lukas Becker" namenskuerzel="LB" hatFoto={false} />
    );
    expect(avatarHtml).toContain('LB');
    expect(avatarHtml).toContain('Initialen Lukas Becker');

    const kioskHtml = renderToStaticMarkup(
      <KioskTerminal
        status={{
          mitarbeiter: { id: 'ma-1', vorname: 'Lukas', nachname: 'Becker', hat_foto: false },
          offene_schicht: null,
          laufende_pause: null,
          letzter_stempel: null,
          naechster_schritt: 'kommen',
          erlaubte_schritte: ['kommen'],
        }}
        kioskToken="k-tok"
        auftraege={[]}
        auftragId=""
        busy={false}
        erfolg={null}
        warnungen={[]}
        onAuftrag={vi.fn()}
        onStempeln={vi.fn()}
        onAbmelden={vi.fn()}
      />
    );
    expect(kioskHtml).toContain('Lukas Becker');
    expect(kioskHtml).toContain('Initialen Lukas Becker');
  });

  it('ordent jedem Video-Guide eine gueltige demoRolle zu und erkennt Demo-Direktsprung ohne Login', () => {
    expect(DEMO_STEP_VIDEOS).toHaveLength(19);
    expect(DEMO_STEP_VIDEOS.find((v) => v.id === '01')?.demoRolle).toBe('mitarbeiter');
    expect(DEMO_STEP_VIDEOS.find((v) => v.id === '02')?.demoRolle).toBe('mitarbeiter_auftrag');
    expect(DEMO_STEP_VIDEOS.find((v) => v.id === '03')?.demoRolle).toBe('kolonnenfuehrer');
    expect(DEMO_STEP_VIDEOS.find((v) => v.id === '13')?.demoRolle).toBe('admin');
    expect(DEMO_STEP_VIDEOS.find((v) => v.id === '14')?.demoRolle).toBe('admin');
    expect(DEMO_STEP_VIDEOS.find((v) => v.id === '15')?.demoRolle).toBe('admin');
    expect(DEMO_STEP_VIDEOS.find((v) => v.id === '16')?.file).toBe('/videos/planer-wochenplan.webm');
    expect(DEMO_STEP_VIDEOS.find((v) => v.id === '17')?.file).toBe('/videos/planer-serien-phasen.webm');
    expect(DEMO_STEP_VIDEOS.find((v) => v.id === '18')?.file).toBe('/videos/ersatz-assistent.webm');
    expect(DEMO_STEP_VIDEOS.find((v) => v.id === '19')?.file).toBe('/videos/schichten-auswertung.webm');

    expect(needsDemoRoleSwitch(null, false, 'admin')).toBe(true);
    expect(needsDemoRoleSwitch({ rolle: 'mitarbeiter', erfassungsmodus: 'kommen_gehen' }, true, 'admin')).toBe(true);
    expect(needsDemoRoleSwitch({ rolle: 'admin' }, false, 'mitarbeiter')).toBe(true);
    expect(needsDemoRoleSwitch({ rolle: 'admin' }, false, 'admin')).toBe(false);
    expect(needsDemoRoleSwitch({ rolle: 'mitarbeiter', erfassungsmodus: 'auftragsbezogen' }, true, 'mitarbeiter_auftrag')).toBe(false);
    expect(needsDemoRoleSwitch({ rolle: 'mitarbeiter', erfassungsmodus: 'kommen_gehen' }, true, 'mitarbeiter_auftrag')).toBe(true);

    setCachedDemoMode(true);
    let videoHtml = '';
    try {
      videoHtml = renderToStaticMarkup(
        <MemoryRouter>
          <VideoGuidesSection />
        </MemoryRouter>
      );
    } finally {
      setCachedDemoMode(false);
    }
    expect(videoHtml).toContain('data-testid="video-open-01"');
    expect(videoHtml).toContain('data-testid="video-open-13"');
    expect(videoHtml).toContain('data-testid="video-open-15"');
    expect(videoHtml).toContain('type="button"');
  });
});
