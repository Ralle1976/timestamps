import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';
import { ArrowRight, Compass, HelpCircle, Moon, Palette, Sun } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '../common';
import {
  DEFAULT_UI_VARIANT,
  THEME_PRESET_LIST,
  UI_VARIANT_LIST,
  isDarkBase,
  useTenantTheme,
} from '../../theme';
import { openDemoFeatureRoute, useIsDemoMode } from './demoUtils';
import { DEMO_ROLE_CARDS } from './demoLandingData';
import { DemoLandingInfraSection } from './DemoLandingInfraSection';
import { useAuth } from '../../hooks';
import { getErrorMessage, type DemoRolle } from '../../services';

export const DemoLandingGuide: React.FC = () => {
  const demoMode = useIsDemoMode();
  const navigate = useNavigate();
  const { user, isAuthenticated, canStampTime, demoLogin } = useAuth();
  const [openingId, setOpeningId] = useState<string | null>(null);
  const { activeBranding, colorMode, setColorMode, previewBranding } = useTenantTheme();
  if (!demoMode) return null;

  const handleOpenRole = async (testId: string, demoRolle: DemoRolle, targetRoute: string) => {
    if (openingId) return;
    setOpeningId(testId);
    try {
      await openDemoFeatureRoute({
        demoMode,
        isAuthenticated,
        user,
        canStampTime,
        targetRolle: demoRolle,
        targetRoute,
        demoLogin,
        navigate,
      });
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setOpeningId(null);
    }
  };

  const currentVariant = activeBranding.ui_variant ?? DEFAULT_UI_VARIANT;

  return (
    <section
      aria-labelledby="demo-landing-guide-heading"
      data-testid="demo-landing-guide"
      className="mx-auto w-full max-w-6xl space-y-6 pb-10"
    >
      {/* 1. Demo-Einstieg & Rollen-Wegweiser */}
      <div className="rounded-xl border border-ink-border bg-surface p-5 shadow-sm sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-ink-border pb-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-ink">
              <Compass className="h-4 w-4" aria-hidden="true" />
              <span>Praxis-Einstieg &amp; Rollen-Wegweiser</span>
            </div>
            <h2 id="demo-landing-guide-heading" className="text-lg font-bold text-ink sm:text-xl">
              In 3 Rollen direkt durch den Betriebsalltag testen
            </h2>
            <p className="text-sm text-ink-muted">
              Starte optional eine isolierte <strong className="text-ink">60-Minuten-Sandbox</strong>{' '}
              und klicke auf eine der drei Demo-Rollen. Alle Schritt-für-Schritt-Hilfen bleiben
              zusätzlich jederzeit nach dem Login über{' '}
              <strong className="text-ink">Menü → „Hilfe &amp; Videos“ (/hilfe)</strong> und im
              Demo-Banner abrufbar.
            </p>
          </div>
          <div className="inline-flex items-center gap-2 rounded-lg border border-primary-600/30 bg-primary-50/60 px-3 py-2 text-xs font-medium text-primary-ink">
            <HelpCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Hilfe hier auf der Startseite &amp; dauerhaft in der App</span>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
          {DEMO_ROLE_CARDS.map((role) => {
            const Icon = role.icon;
            return (
              <Card key={role.title} className="flex flex-col border border-ink-border bg-surface-canvas">
                <CardHeader className="pb-2">
                  <div className="flex items-center gap-2 text-primary-ink">
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span className="text-[11px] font-semibold uppercase tracking-wide">
                      {role.routeHint}
                    </span>
                  </div>
                  <CardTitle className="text-sm font-bold text-ink">{role.title}</CardTitle>
                </CardHeader>
                <CardContent className="flex flex-1 flex-col justify-between gap-3">
                  <ul className="space-y-1.5 text-xs text-ink-muted">
                    {role.points.map((pt) => (
                      <li key={pt} className="flex items-start gap-1.5">
                        <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary-600" />
                        <span>{pt}</span>
                      </li>
                    ))}
                  </ul>
                  <div className="flex flex-wrap gap-1.5 border-t border-ink-border pt-2.5">
                    {role.actions.map((action) => (
                      <button
                        key={action.testId}
                        type="button"
                        data-testid={action.testId}
                        disabled={openingId !== null}
                        onClick={() =>
                          void handleOpenRole(action.testId, action.demoRolle, action.targetRoute)
                        }
                        className="inline-flex min-h-[34px] items-center gap-1 rounded-md border border-ink-border bg-surface px-2.5 py-1 text-xs font-semibold text-primary-ink transition-colors hover:border-primary-600 hover:bg-primary-50 disabled:opacity-60"
                      >
                        <span>{openingId === action.testId ? 'Öffnet…' : action.label}</span>
                        <ArrowRight className="h-3 w-3" aria-hidden="true" />
                      </button>
                    ))}
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </div>

      {/* 2. Interaktiver Optik- & Varianten-Umschalter */}
      <div
        data-testid="landing-design-showcase"
        className="rounded-xl border border-ink-border bg-surface p-5 shadow-sm sm:p-6"
      >
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-ink-border pb-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-ink">
              <Palette className="h-4 w-4" aria-hidden="true" />
              <span>Individuelle Oberfläche nach Maß</span>
            </div>
            <h3 className="text-base font-bold text-ink sm:text-lg">
              5 optische Stil-Varianten × 5 Branchen-Farbwelten × Hell/Dunkel live testen
            </h3>
            <p className="text-xs text-ink-muted sm:text-sm">
              Wähle direkt hier auf der Startseite deinen Look — nach dem Admin-Login speicherst du
              das Design unter „Einstellungen → Design &amp; Branding“ mandantenweit.
            </p>
          </div>
          <div className="inline-flex rounded-md border border-ink-strong bg-surface-canvas p-1">
            <button
              type="button"
              onClick={() => setColorMode('light')}
              className={`inline-flex min-h-[38px] items-center gap-1.5 rounded px-2.5 text-xs font-semibold ${
                colorMode === 'light' ? 'bg-primary-600 text-primary-contrast' : 'text-ink hover:bg-surface-sunken'
              }`}
            >
              <Sun className="h-3.5 w-3.5" aria-hidden="true" />
              Hell
            </button>
            <button
              type="button"
              onClick={() => setColorMode('dark')}
              className={`inline-flex min-h-[38px] items-center gap-1.5 rounded px-2.5 text-xs font-semibold ${
                colorMode === 'dark' ? 'bg-primary-600 text-primary-contrast' : 'text-ink hover:bg-surface-sunken'
              }`}
            >
              <Moon className="h-3.5 w-3.5" aria-hidden="true" />
              Dunkel
            </button>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
          {UI_VARIANT_LIST.map((v) => {
            const active = currentVariant === v.key;
            return (
              <button
                key={v.key}
                type="button"
                data-testid={`landing-variant-${v.key}`}
                aria-pressed={active}
                onClick={() =>
                  previewBranding({
                    theme_preset: activeBranding.theme_preset,
                    brand_accent_hex: activeBranding.brand_accent_hex,
                    brand_name_override: activeBranding.brand_name_override,
                    ui_variant: v.key,
                  })
                }
                className={`flex flex-col justify-between gap-2 rounded-lg p-3 text-left transition-colors ${
                  active
                    ? 'border-2 border-primary-600 bg-primary-50'
                    : 'border border-ink-border bg-surface-canvas hover:border-ink-strong'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-ink">{v.label}</span>
                  <span className="rounded border border-ink-border bg-surface px-1.5 py-0.5 text-[10px] font-semibold text-primary-ink">
                    {v.badge}
                  </span>
                </div>
                <p className="text-[11px] leading-snug text-ink-muted">{v.description}</p>
              </button>
            );
          })}
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-ink-border pt-2">
          <span className="text-xs font-semibold text-ink">Farbschema:</span>
          {THEME_PRESET_LIST.map((p) => {
            const active = activeBranding.theme_preset === p.key;
            const pal = isDarkBase(currentVariant, colorMode) ? p.dark : p.light;
            return (
              <button
                key={p.key}
                type="button"
                data-testid={`landing-preset-${p.key}`}
                aria-pressed={active}
                onClick={() =>
                  previewBranding({
                    theme_preset: p.key,
                    brand_accent_hex: null,
                    brand_name_override: activeBranding.brand_name_override,
                    ui_variant: currentVariant,
                  })
                }
                className={`inline-flex min-h-[36px] items-center gap-1.5 rounded-md px-2.5 text-xs font-medium transition-colors ${
                  active
                    ? 'border-2 border-primary-600 bg-primary-50 font-semibold text-ink'
                    : 'border border-ink-border bg-surface-canvas text-ink hover:border-ink-strong'
                }`}
              >
                <span
                  className="h-3 w-3 rounded-full border border-ink-strong"
                  style={{ backgroundColor: pal.accent }}
                  aria-hidden="true"
                />
                <span>{p.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      <DemoLandingInfraSection />
    </section>
  );
};
