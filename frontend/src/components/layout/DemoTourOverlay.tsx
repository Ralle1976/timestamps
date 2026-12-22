import React, { useCallback, useEffect, useId, useMemo, useState } from 'react';
import { ArrowLeft, ArrowRight, Compass, X } from 'lucide-react';
import { useI18n } from '../../i18n';
import type { UserRole } from '../../types';
import { DEMO_TOUR_DISMISS_EVENT, DEMO_TOUR_EVENT } from './demoUtils';

const SEEN_STORAGE_PREFIX = 'timestamps_demo_tour_seen_';

interface TourStepDef {
  id: string;
  selectors: string[];
  titleKey: string;
  titleFallback: string;
  bodyKey: string;
  bodyFallback: string;
}

interface SpotlightRect {
  top: number;
  left: number;
  width: number;
  height: number;
  viewportW: number;
  viewportH: number;
}

function findVisibleTarget(selectors: string[]): HTMLElement | null {
  if (typeof document === 'undefined') return null;
  for (const selector of selectors) {
    const candidates = document.querySelectorAll<HTMLElement>(selector);
    for (const el of candidates) {
      const rect = el.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        return el;
      }
    }
  }
  return null;
}

function buildSteps(scope: 'login' | 'app', role?: UserRole | null): TourStepDef[] {
  if (scope === 'login') {
    return [
      {
        id: 'login-roles',
        selectors: ['[data-tour="demo-roles"]'],
        titleKey: 'demoTour.loginRolesTitle',
        titleFallback: '1-Klick-Demo-Rollen',
        bodyKey: 'demoTour.loginRolesBody',
        bodyFallback:
          'Wechseln Sie direkt zwischen Admin, Kolonnenführer und Mitarbeiter, um Ansichten und Rechte ohne Passwort zu testen.',
      },
      {
        id: 'login-sandbox',
        selectors: ['[data-tour="demo-sandbox"]'],
        titleKey: 'demoTour.loginSandboxTitle',
        titleFallback: 'Eigene 60-Min.-Sandbox',
        bodyKey: 'demoTour.loginSandboxBody',
        bodyFallback:
          'Eigene isolierte Test-Firma für 60 Min. — niemand sonst sieht Ihre Änderungen oder Teststempel.',
      },
      {
        id: 'login-wiki',
        selectors: ['[data-tour="demo-wiki"]'],
        titleKey: 'demoTour.loginWikiTitle',
        titleFallback: 'Illustriertes Handbuch & Wiki',
        bodyKey: 'demoTour.loginWikiBody',
        bodyFallback:
          'Alle Abläufe, Rollen und Funktionen mit Screenshots zum schnellen Nachschlagen im Wiki.',
      },
    ];
  }

  const steps: TourStepDef[] = [];
  const isBackofficeOnly = role === 'admin' || role === 'pruefer_readonly';

  if (!isBackofficeOnly) {
    steps.push({
      id: 'app-stamp',
      selectors: [
        '[data-tour="stamp-panel"]',
        '[data-tour="auftrag-panel"]',
        '[data-tour="header-stempeln"]',
        '[data-tour="nav-stempeln"]',
      ],
      titleKey: 'demoTour.appStampTitle',
      titleFallback: 'Stempeluhr & GPS-Check',
      bodyKey: 'demoTour.appStampBody',
      bodyFallback:
        'Starten und beenden Sie Schichten und Pausen mit automatischem Geräte-Zeitzonenschutz und optionalem Baustellen-GPS.',
    });
  }

  steps.push({
    id: 'app-orders',
    selectors: ['[data-tour="nav-auftraege"]', '[data-tour="auftrag-modus"]'],
    titleKey: 'demoTour.appOrdersTitle',
    titleFallback: 'Aufträge & Bauakte',
    bodyKey: 'demoTour.appOrdersBody',
    bodyFallback:
      'Verwalten Sie Baustellen-Aufträge, Standorte, Regieberichte und Dokumente der digitalen Bauakte.',
  });

  if (
    role === 'admin' ||
    role === 'kolonnenführer' ||
    role === 'disponent' ||
    role === 'projektleiter'
  ) {
    steps.push({
      id: 'app-planer',
      selectors: ['[data-tour="nav-planer"]'],
      titleKey: 'demoTour.appPlanerTitle',
      titleFallback: 'Kolonnen & Einsatzplaner',
      bodyKey: 'demoTour.appPlanerBody',
      bodyFallback:
        'Planen Sie Teams und Schichten kalenderbasiert und prüfen Sie Abwesenheiten und Tagesstatistiken.',
    });
  }

  if (
    role === 'admin' ||
    role === 'disponent' ||
    role === 'projektleiter' ||
    role === 'sachbearbeiter_lohn' ||
    role === 'pruefer_readonly'
  ) {
    steps.push({
      id: 'app-admin',
      selectors: ['[data-tour="nav-cockpit"]', '[data-tour="nav-admin-settings"]'],
      titleKey: 'demoTour.appAdminTitle',
      titleFallback: 'Admin-Cockpit & Einstellungen',
      bodyKey: 'demoTour.appAdminBody',
      bodyFallback:
        'Prüfen Sie Korrektur-Freigaben, DATEV-Exporte, Branchen-Presets und Mandanten-Einstellungen.',
    });
  }

  steps.push({
    id: 'app-wiki',
    selectors: ['[data-tour="banner-wiki"]', '[data-tour="banner-tour"]'],
    titleKey: 'demoTour.appWikiTitle',
    titleFallback: 'Handbuch & Wiki jederzeit griffbereit',
    bodyKey: 'demoTour.appWikiBody',
    bodyFallback:
      'Über das Demo-Banner öffnen Sie jederzeit das Wiki oder starten diese Spotlight-Tour erneut.',
  });

  return steps;
}

export interface DemoTourOverlayProps {
  scope: 'login' | 'app';
  active: boolean;
  role?: UserRole | null;
  /** Verzögert den Auto-Start, solange ein vorrangiger Onboarding-Dialog offen ist oder geprüft wird (#301). */
  deferAutoStart?: boolean;
}

export const DemoTourOverlay: React.FC<DemoTourOverlayProps> = ({
  scope,
  active,
  role,
  deferAutoStart = false,
}) => {
  const { t } = useI18n();
  const maskId = useId().replace(/:/g, '_');
  const seenStorageKey = `${SEEN_STORAGE_PREFIX}${scope}_v1`;

  const [isOpen, setIsOpen] = useState(false);
  const [stepIndex, setStepIndex] = useState(0);
  const [spot, setSpot] = useState<SpotlightRect | null>(null);

  const steps = useMemo(() => buildSteps(scope, role), [scope, role]);

  const tr = useCallback(
    (key: string, fallback: string, params?: Record<string, string | number>): string => {
      const resolved = params ? t(key, params) : t(key);
      return resolved && resolved !== key ? resolved : fallback;
    },
    [t]
  );

  const finishTour = useCallback(() => {
    setIsOpen(false);
    try {
      window.localStorage.setItem(seenStorageKey, '1');
    } catch {
      // ignore storage errors
    }
  }, [seenStorageKey]);

  // Auto-start nur auf der Startseite (/dashboard oder /cockpit)
  useEffect(() => {
    if (!active || scope === 'login' || typeof window === 'undefined') {
      setIsOpen(false);
      return;
    }
    if (deferAutoStart) {
      return;
    }
    const isStartPage = /^\/(?:dashboard|cockpit)\/?$/.test(window.location.pathname);
    if (!isStartPage) {
      setIsOpen(false);
      return;
    }
    try {
      const alreadySeen = window.localStorage.getItem(seenStorageKey) === '1';
      if (!alreadySeen) {
        const timer = window.setTimeout(() => {
          setStepIndex(0);
          setIsOpen(true);
        }, 120);
        return () => window.clearTimeout(timer);
      }
    } catch {
      // ignore storage errors
    }
  }, [active, scope, seenStorageKey, deferAutoStart]);

  // Listen to replay & dismiss events from LoginForm / DemoBanner / DemoScenarioGuide
  useEffect(() => {
    if (!active || typeof window === 'undefined') return;
    const handler = (event: Event) => {
      const custom = event as CustomEvent<{ scope?: 'login' | 'app' }>;
      if (!custom.detail?.scope || custom.detail.scope === scope) {
        setStepIndex(0);
        setIsOpen(true);
      }
    };
    const dismissHandler = () => {
      finishTour();
    };
    window.addEventListener(DEMO_TOUR_EVENT, handler);
    window.addEventListener(DEMO_TOUR_DISMISS_EVENT, dismissHandler);
    return () => {
      window.removeEventListener(DEMO_TOUR_EVENT, handler);
      window.removeEventListener(DEMO_TOUR_DISMISS_EVENT, dismissHandler);
    };
  }, [active, scope, finishTour]);

  const currentStep = steps[Math.min(stepIndex, Math.max(0, steps.length - 1))];

  const measureCurrentTarget = useCallback(() => {
    if (!isOpen || !currentStep || typeof window === 'undefined') {
      setSpot(null);
      return;
    }
    const el = findVisibleTarget(currentStep.selectors);
    if (!el) {
      setSpot({
        top: 0,
        left: 0,
        width: 0,
        height: 0,
        viewportW: window.innerWidth,
        viewportH: window.innerHeight,
      });
      return;
    }
    const r = el.getBoundingClientRect();
    setSpot({
      top: r.top,
      left: r.left,
      width: r.width,
      height: r.height,
      viewportW: window.innerWidth,
      viewportH: window.innerHeight,
    });
  }, [isOpen, currentStep]);

  useEffect(() => {
    if (!isOpen || !currentStep || typeof window === 'undefined') return;
    const el = findVisibleTarget(currentStep.selectors);
    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ behavior: 'smooth', block: 'center', inline: 'nearest' });
    }
    measureCurrentTarget();
    const rafTimer = window.setTimeout(measureCurrentTarget, 180);
    window.addEventListener('resize', measureCurrentTarget);
    window.addEventListener('scroll', measureCurrentTarget, true);
    return () => {
      window.clearTimeout(rafTimer);
      window.removeEventListener('resize', measureCurrentTarget);
      window.removeEventListener('scroll', measureCurrentTarget, true);
    };
  }, [isOpen, currentStep, measureCurrentTarget]);

  const goNext = useCallback(() => {
    if (stepIndex + 1 >= steps.length) {
      finishTour();
    } else {
      setStepIndex((idx) => idx + 1);
    }
  }, [stepIndex, steps.length, finishTour]);

  const goBack = useCallback(() => {
    setStepIndex((idx) => Math.max(0, idx - 1));
  }, []);

  useEffect(() => {
    if (!isOpen || typeof window === 'undefined') return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        finishTour();
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        goNext();
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        goBack();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, finishTour, goNext, goBack]);

  if (!active || !isOpen || !currentStep) return null;

  const hasTargetRect = Boolean(spot && spot.width > 0 && spot.height > 0);
  const vw = spot?.viewportW ?? 1280;
  const vh = spot?.viewportH ?? 800;
  const cardWidth = Math.min(360, vw - 24);

  let cardTop = Math.max(24, Math.round((vh - 230) / 2));
  let cardLeft = Math.max(12, Math.round((vw - cardWidth) / 2));
  let arrowSide: 'top' | 'bottom' | 'none' = 'none';
  let arrowOffsetX = Math.round(cardWidth / 2);

  if (hasTargetRect && spot) {
    const pad = 16;
    const estHeight = 235;
    const spaceBelow = vh - (spot.top + spot.height + pad);
    const spaceAbove = spot.top - pad;
    const targetCenterX = spot.left + spot.width / 2;

    cardLeft = Math.max(12, Math.min(vw - cardWidth - 12, Math.round(targetCenterX - cardWidth / 2)));
    arrowOffsetX = Math.max(24, Math.min(cardWidth - 24, Math.round(targetCenterX - cardLeft)));

    if (spaceBelow >= estHeight || spaceBelow >= spaceAbove) {
      cardTop = Math.min(vh - estHeight - 12, Math.max(12, Math.round(spot.top + spot.height + pad)));
      arrowSide = 'top';
    } else {
      cardTop = Math.max(12, Math.round(spot.top - estHeight - pad));
      arrowSide = 'bottom';
    }
  }

  const isLastStep = stepIndex + 1 >= steps.length;
  const stepOfText = tr(
    'demoTour.stepOf',
    `Schritt ${stepIndex + 1} von ${steps.length}`,
    { current: stepIndex + 1, total: steps.length }
  );

  return (
    <div
      data-testid="demo-tour-overlay"
      data-tour-scope={scope}
      data-tour-step={currentStep.id}
      className="pointer-events-none fixed inset-0 z-[1390]"
    >
      {/* SVG Spotlight Mask (non-blocking: target remains directly clickable) */}
      <svg
        className="pointer-events-none fixed inset-0 h-full w-full"
        width={vw}
        height={vh}
        viewBox={`0 0 ${vw} ${vh}`}
        aria-hidden="true"
      >
        <defs>
          <mask id={maskId}>
            <rect x="0" y="0" width={vw} height={vh} fill="white" />
            {hasTargetRect && spot && (
              <rect
                x={Math.max(4, spot.left - 8)}
                y={Math.max(4, spot.top - 8)}
                width={spot.width + 16}
                height={spot.height + 16}
                rx="12"
                fill="black"
              />
            )}
          </mask>
        </defs>
        <rect
          x="0"
          y="0"
          width={vw}
          height={vh}
          fill="rgba(15, 23, 42, 0.45)"
          mask={`url(#${maskId})`}
        />
      </svg>

      {/* Glowing Target Ring */}
      {hasTargetRect && spot && (
        <div
          data-testid="demo-tour-spotlight"
          aria-hidden="true"
          style={{
            top: Math.max(4, spot.top - 8),
            left: Math.max(4, spot.left - 8),
            width: spot.width + 16,
            height: spot.height + 16,
          }}
          className="pointer-events-none fixed z-[1395] rounded-xl border-2 border-primary-500 shadow-[0_0_0_4px_rgba(37,99,235,0.28)] transition-all duration-200"
        />
      )}

      {/* Step Dialog Card with Directional Pointer Arrow */}
      <div
        role="dialog"
        aria-labelledby="demo-tour-title"
        data-testid="demo-tour-card"
        style={{
          top: cardTop,
          left: cardLeft,
          width: cardWidth,
        }}
        className="pointer-events-auto fixed z-[1400] rounded-xl border border-ink-strong bg-surface p-4 text-ink shadow-lg transition-all duration-200"
      >
        {arrowSide === 'top' && (
          <div
            aria-hidden="true"
            style={{ left: arrowOffsetX - 8 }}
            className="absolute -top-2 h-4 w-4 rotate-45 border-s border-t border-ink-strong bg-surface"
          />
        )}
        {arrowSide === 'bottom' && (
          <div
            aria-hidden="true"
            style={{ left: arrowOffsetX - 8 }}
            className="absolute -bottom-2 h-4 w-4 rotate-45 border-b border-e border-ink-strong bg-surface"
          />
        )}

        <div className="flex items-center justify-between gap-2">
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-ink">
            <Compass className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{tr('demoTour.badge', 'Geführte Tour')}</span>
            <span className="text-ink-muted">· {stepOfText}</span>
          </div>
          <button
            type="button"
            onClick={finishTour}
            aria-label={tr('demoTour.skip', 'Überspringen')}
            data-testid="demo-tour-close-x"
            className="inline-flex h-8 w-8 items-center justify-center rounded-md text-ink-muted hover:bg-surface-sunken hover:text-ink"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <h3 id="demo-tour-title" className="mt-2 text-base font-semibold text-ink">
          {tr(currentStep.titleKey, currentStep.titleFallback)}
        </h3>
        <p className="mt-1.5 text-xs leading-relaxed text-ink-muted sm:text-sm">
          {tr(currentStep.bodyKey, currentStep.bodyFallback)}
        </p>

        {!hasTargetRect && (
          <p className="mt-2 rounded border border-ink-border bg-surface-sunken px-2.5 py-1.5 text-[11px] text-ink-muted">
            {tr('demoTour.targetHint', 'Dieses Element befindet sich im Menü oder weiter unten auf der Seite.')}
          </p>
        )}

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            onClick={finishTour}
            data-testid="demo-tour-skip-btn"
            className="inline-flex min-h-[40px] items-center rounded-md px-2.5 py-1.5 text-xs font-medium text-ink-muted hover:bg-surface-sunken hover:text-ink"
          >
            {tr('demoTour.skip', 'Überspringen')}
          </button>

          <div className="flex items-center gap-2">
            {stepIndex > 0 && (
              <button
                type="button"
                onClick={goBack}
                data-testid="demo-tour-back-btn"
                className="inline-flex min-h-[40px] items-center gap-1 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surface-sunken"
              >
                <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{tr('demoTour.back', 'Zurück')}</span>
              </button>
            )}
            <button
              type="button"
              onClick={goNext}
              data-testid="demo-tour-next-btn"
              className="inline-flex min-h-[40px] items-center gap-1 rounded-md bg-primary-600 px-3.5 py-1.5 text-xs font-semibold text-primary-contrast hover:bg-primary-700"
            >
              <span>
                {isLastStep
                  ? tr('demoTour.done', 'Fertig')
                  : tr('demoTour.next', 'Weiter')}
              </span>
              {!isLastStep && <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
