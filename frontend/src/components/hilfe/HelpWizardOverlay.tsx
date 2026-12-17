/**
 * HelpWizardOverlay (Pillar 4)
 * Globaler interaktiver Spotlight- & SVG-Pfeil-Assistent:
 * - Lädt Szenarien & Schritte dynamisch aus `/api/v1/help/scenarios/{id}` (inkl. Offline-Fallback)
 * - Navigiert automatisch über Routen (`useNavigate`) und wartet sauber auf DOM-Ziele
 * - Scrollt unter Kompensation von Sticky-Headern
 * - Zeichnet abgedunkelte Spotlight-Maske + animierten SVG-Richtungspfeil (<marker id="wizard-arrow">)
 * - Zeigt Smartphone-Hinweis-Badge (< 768 px)
 */
import React, { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Compass,
  Loader2,
  MousePointerClick,
  RefreshCw,
  Smartphone,
  X,
} from 'lucide-react';
import {
  fetchHelpScenario,
  type HelpActionType,
  type HelpScenarioDetail,
  type HelpWizardStep,
} from '../../services/helpScenarioService';
import {
  HELP_WIZARD_DISMISS_EVENT,
  HELP_WIZARD_START_EVENT,
  categoryLabel,
  computeWizardCalloutAndArrow,
  findVisibleTarget,
  routesMatch,
  scrollTargetIntoViewWithHeaderOffset,
  type HelpWizardStartDetail,
  type SpotlightRect,
} from './helpWizardUtils';

const ACTION_BADGE_LABELS: Record<HelpActionType, string> = {
  observe: 'Ansehen',
  click: 'Klicken',
  fill: 'Ausfüllen',
  navigate: 'Bereich',
};

export interface HelpWizardOverlayProps {
  /** Optionaler Direktstart fuer Unit-Tests oder eingebettete Nutzung. */
  initialScenario?: HelpScenarioDetail | null;
  initialStepIndex?: number;
  initialSpot?: SpotlightRect | null;
}

export const HelpWizardOverlay: React.FC<HelpWizardOverlayProps> = ({
  initialScenario = null,
  initialStepIndex = 0,
  initialSpot = null,
}) => {
  const navigate = useNavigate();
  const location = useLocation();
  const maskId = useId().replace(/:/g, '_');
  const cardRef = useRef<HTMLDivElement>(null);
  const lastQueryWizardRef = useRef<string | null>(null);

  const [scenario, setScenario] = useState<HelpScenarioDetail | null>(initialScenario);
  const [stepIndex, setStepIndex] = useState<number>(initialStepIndex);
  const [loading, setLoading] = useState(false);
  const [waitingTarget, setWaitingTarget] = useState(false);
  const [spot, setSpot] = useState<SpotlightRect | null>(initialSpot);
  const [cardHeight, setCardHeight] = useState<number | undefined>(undefined);

  const closeWizard = useCallback(() => {
    setScenario(null);
    setStepIndex(0);
    setSpot(null);
    setWaitingTarget(false);
  }, []);

  const launchScenario = useCallback(async (idOrSlug: string, startStep = 0) => {
    setLoading(true);
    try {
      const { scenario: loaded } = await fetchHelpScenario(idOrSlug);
      if (loaded && loaded.steps.length > 0) {
        setScenario(loaded);
        setStepIndex(Math.min(Math.max(0, startStep), loaded.steps.length - 1));
      } else {
        setScenario(null);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  // Deeplink: /hilfe?wizard=<id_or_slug>
  useEffect(() => {
    if (location.pathname !== '/hilfe') {
      lastQueryWizardRef.current = null;
      return;
    }
    const params = new URLSearchParams(location.search);
    const wizardParam = params.get('wizard')?.trim();
    if (!wizardParam || lastQueryWizardRef.current === wizardParam) return;
    lastQueryWizardRef.current = wizardParam;
    void launchScenario(wizardParam, 0);
  }, [location.pathname, location.search, launchScenario]);

  // Globale Event-Listener
  useEffect(() => {
    if (typeof window === 'undefined') return;
    const onStart = (ev: Event) => {
      const custom = ev as CustomEvent<HelpWizardStartDetail>;
      const idOrSlug = custom.detail?.idOrSlug;
      if (!idOrSlug) return;
      void launchScenario(idOrSlug, custom.detail?.stepIndex ?? 0);
    };
    const onDismiss = () => closeWizard();
    window.addEventListener(HELP_WIZARD_START_EVENT, onStart);
    window.addEventListener(HELP_WIZARD_DISMISS_EVENT, onDismiss);
    return () => {
      window.removeEventListener(HELP_WIZARD_START_EVENT, onStart);
      window.removeEventListener(HELP_WIZARD_DISMISS_EVENT, onDismiss);
    };
  }, [launchScenario, closeWizard]);

  const steps = useMemo(
    () =>
      scenario
        ? [...scenario.steps].sort((a, b) => a.step_order - b.step_order)
        : [],
    [scenario]
  );
  const currentStep: HelpWizardStep | null =
    steps.length > 0 ? steps[Math.min(stepIndex, steps.length - 1)] : null;

  // Automatischer Routenwechsel bei Bedarf
  useEffect(() => {
    if (!scenario || !currentStep) return;
    if (!routesMatch(location.pathname, location.search, currentStep.route)) {
      setSpot(null);
      setWaitingTarget(true);
      navigate(currentStep.route);
    }
  }, [scenario, currentStep, location.pathname, location.search, navigate]);

  const measureCurrentTarget = useCallback(() => {
    if (!scenario || !currentStep || typeof window === 'undefined') return false;
    const el = findVisibleTarget(currentStep.target_selectors);
    if (!el) {
      setSpot({
        top: 0,
        left: 0,
        width: 0,
        height: 0,
        viewportW: window.innerWidth,
        viewportH: window.innerHeight,
      });
      return false;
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
    return true;
  }, [scenario, currentStep]);

  // Warten auf DOM-Ziel, Scroll-Kompensation & Resize/Mutation-Tracking
  useEffect(() => {
    if (!scenario || !currentStep || typeof window === 'undefined') return;
    if (initialSpot) return;

    let cancelled = false;
    let scrolledOnce = false;
    let pollCount = 0;

    const tryLocate = () => {
      if (cancelled) return;
      const el = findVisibleTarget(currentStep.target_selectors);
      if (el) {
        setWaitingTarget(false);
        if (!scrolledOnce) {
          scrolledOnce = true;
          scrollTargetIntoViewWithHeaderOffset(el);
        }
        measureCurrentTarget();
      } else {
        pollCount += 1;
        setWaitingTarget(pollCount < 16);
        measureCurrentTarget();
      }
    };

    tryLocate();

    const interval = window.setInterval(() => {
      if (pollCount >= 18) {
        setWaitingTarget(false);
        window.clearInterval(interval);
        return;
      }
      if (!findVisibleTarget(currentStep.target_selectors)) {
        tryLocate();
      } else {
        window.clearInterval(interval);
      }
    }, 140);

    const observer =
      typeof MutationObserver !== 'undefined'
        ? new MutationObserver(() => {
            if (findVisibleTarget(currentStep.target_selectors)) {
              tryLocate();
            }
          })
        : null;
    if (observer && document.body) {
      observer.observe(document.body, { childList: true, subtree: true });
    }

    const onViewportChange = () => {
      measureCurrentTarget();
    };
    window.addEventListener('resize', onViewportChange);
    window.addEventListener('scroll', onViewportChange, true);

    return () => {
      cancelled = true;
      window.clearInterval(interval);
      observer?.disconnect();
      window.removeEventListener('resize', onViewportChange);
      window.removeEventListener('scroll', onViewportChange, true);
    };
  }, [scenario, currentStep, location.pathname, measureCurrentTarget, initialSpot]);

  useEffect(() => {
    if (!cardRef.current || typeof window === 'undefined') return;
    const h = cardRef.current.getBoundingClientRect().height;
    if (h > 0) setCardHeight(h);
  }, [currentStep, spot]);

  const goNext = useCallback(() => {
    if (stepIndex + 1 >= steps.length) {
      closeWizard();
    } else {
      setStepIndex((idx) => idx + 1);
    }
  }, [stepIndex, steps.length, closeWizard]);

  const goBack = useCallback(() => {
    setStepIndex((idx) => Math.max(0, idx - 1));
  }, []);

  // Tastatursteuerung
  useEffect(() => {
    if (!scenario || typeof window === 'undefined') return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        closeWizard();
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
  }, [scenario, closeWizard, goNext, goBack]);

  // Auf dem Kiosk-Terminal niemals einblenden
  if (location.pathname.startsWith('/kiosk')) return null;

  if (loading && !scenario) {
    return (
      <div
        data-testid="help-wizard-loading"
        className="fixed bottom-20 end-4 z-[1450] inline-flex items-center gap-2 rounded-lg border border-ink-strong bg-surface px-4 py-2.5 text-xs font-semibold text-ink shadow-xl md:bottom-6"
      >
        <Loader2 className="h-4 w-4 animate-spin text-primary-ink" aria-hidden="true" />
        <span>Szenario-Assistent wird geladen…</span>
      </div>
    );
  }

  if (!scenario || !currentStep) return null;

  const vw = spot?.viewportW ?? (typeof window !== 'undefined' ? window.innerWidth : 1280);
  const vh = spot?.viewportH ?? (typeof window !== 'undefined' ? window.innerHeight : 800);
  const isMobile = vw < 768;
  const hasTargetRect = Boolean(spot && spot.width > 0 && spot.height > 0);
  const layout = computeWizardCalloutAndArrow(
    spot,
    currentStep.arrow_placement,
    vw,
    vh,
    cardHeight
  );
  const isLastStep = stepIndex + 1 >= steps.length;
  const showMobileHint = isMobile && Boolean(currentStep.mobile_hint);

  return (
    <div
      data-testid="help-wizard-overlay"
      data-wizard-slug={scenario.slug}
      data-wizard-step={currentStep.step_order}
      className="pointer-events-none fixed inset-0 z-[1450]"
    >
      {/* Abgedunkelte SVG-Spotlight-Maske (nicht blockierend, Ziel bleibt klickbar) */}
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
          fill="rgba(15, 23, 42, 0.52)"
          mask={`url(#${maskId})`}
        />
      </svg>

      {/* Leuchtender Spotlight-Rahmen um das Zielelement */}
      {hasTargetRect && spot && (
        <div
          data-testid="help-wizard-spotlight"
          aria-hidden="true"
          style={{
            top: Math.max(4, spot.top - 8),
            left: Math.max(4, spot.left - 8),
            width: spot.width + 16,
            height: spot.height + 16,
          }}
          className="pointer-events-none fixed z-[1455] rounded-xl border-2 border-primary-500 shadow-[0_0_0_4px_rgba(194,65,12,0.32)] transition-all duration-200"
        />
      )}

      {/* Animierter SVG-Richtungspfeil von der Callout-Karte zum Ziel */}
      {layout.arrow && (
        <svg
          data-testid="help-wizard-arrow-svg"
          className="pointer-events-none fixed inset-0 z-[1460] h-full w-full"
          width={vw}
          height={vh}
          viewBox={`0 0 ${vw} ${vh}`}
          aria-hidden="true"
        >
          <defs>
            <marker
              id="wizard-arrow"
              viewBox="0 0 12 12"
              refX="10"
              refY="6"
              markerWidth="9"
              markerHeight="9"
              orient="auto-start-reverse"
            >
              <path d="M 0 1.2 L 11.5 6 L 0 10.8 z" fill="var(--zr-accent, #C2410C)" />
            </marker>
          </defs>
          <path
            d={layout.arrow.pathD}
            fill="none"
            stroke="rgba(255, 255, 255, 0.9)"
            strokeWidth="5.5"
            strokeLinecap="round"
          />
          <path
            data-testid="help-wizard-arrow-path"
            d={layout.arrow.pathD}
            fill="none"
            stroke="var(--zr-accent, #C2410C)"
            strokeWidth="3"
            strokeLinecap="round"
            strokeDasharray="8 5"
            markerEnd="url(#wizard-arrow)"
            className="zr-wizard-arrow-path"
          />
        </svg>
      )}

      {/* Callout-Dialog */}
      <div
        ref={cardRef}
        role="dialog"
        aria-modal="false"
        aria-labelledby="help-wizard-title"
        data-testid="help-wizard-card"
        data-arrow-placement={layout.resolvedPlacement}
        style={{
          top: layout.cardTop,
          left: layout.cardLeft,
          width: layout.cardWidth,
        }}
        className="pointer-events-auto fixed z-[1470] rounded-xl border-2 border-primary-600/70 bg-surface p-4 text-ink shadow-2xl transition-all duration-200"
      >
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-semibold">
              <span className="inline-flex items-center gap-1 text-primary-ink">
                <Compass className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>{categoryLabel(scenario.category)}</span>
              </span>
              <span className="text-ink-muted">
                · Schritt {stepIndex + 1} von {steps.length}
              </span>
              <span className="inline-flex items-center gap-1 rounded border border-ink-border bg-surface-sunken px-1.5 py-0.5 text-[10px] font-semibold text-ink">
                <MousePointerClick className="h-3 w-3 text-primary-ink" aria-hidden="true" />
                {ACTION_BADGE_LABELS[currentStep.action_type]}
              </span>
            </div>
            <div className="truncate text-[11px] font-medium text-ink-muted">{scenario.title}</div>
          </div>

          <button
            type="button"
            onClick={closeWizard}
            aria-label="Assistent beenden"
            data-testid="help-wizard-close-btn"
            className="inline-flex min-h-[36px] min-w-[36px] shrink-0 items-center justify-center rounded-md text-ink-muted hover:bg-surface-sunken hover:text-ink"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <h3 id="help-wizard-title" className="mt-2 text-sm font-bold text-ink sm:text-base">
          {currentStep.title}
        </h3>
        <p className="mt-1.5 text-xs leading-relaxed text-ink-muted sm:text-sm">
          {currentStep.body}
        </p>

        {showMobileHint && (
          <div
            data-testid="help-wizard-mobile-hint"
            className="mt-2.5 flex items-start gap-2 rounded-lg border border-primary-600/30 bg-primary-50/70 px-2.5 py-2 text-[11px] leading-snug text-ink"
          >
            <Smartphone className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary-ink" aria-hidden="true" />
            <span>{currentStep.mobile_hint}</span>
          </div>
        )}

        {!hasTargetRect && (
          <div className="mt-2.5 flex items-center justify-between gap-2 rounded-lg border border-ink-border bg-surface-sunken px-2.5 py-1.5 text-[11px] text-ink-muted">
            <span>
              {waitingTarget
                ? 'Bereich wird geladen und markiert…'
                : 'Zielelement liegt aktuell in einem geschlossenen Dialog oder Bereich.'}
            </span>
            {!waitingTarget && (
              <button
                type="button"
                onClick={() => measureCurrentTarget()}
                className="inline-flex shrink-0 items-center gap-1 font-semibold text-primary-ink hover:underline"
              >
                <RefreshCw className="h-3 w-3" aria-hidden="true" />
                Prüfen
              </button>
            )}
          </div>
        )}

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-ink-border/70 pt-3">
          <button
            type="button"
            onClick={closeWizard}
            data-testid="help-wizard-skip-btn"
            className="inline-flex min-h-[44px] items-center rounded-md px-2.5 py-1.5 text-xs font-medium text-ink-muted hover:bg-surface-sunken hover:text-ink"
          >
            Beenden
          </button>

          <div className="flex items-center gap-2">
            {stepIndex > 0 && (
              <button
                type="button"
                onClick={goBack}
                data-testid="help-wizard-back-btn"
                className="inline-flex min-h-[44px] items-center gap-1 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surface-sunken"
              >
                <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Zurück</span>
              </button>
            )}
            <button
              type="button"
              onClick={goNext}
              data-testid="help-wizard-next-btn"
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md bg-primary-600 px-3.5 py-1.5 text-xs font-semibold text-primary-contrast hover:bg-primary-700"
            >
              {isLastStep ? (
                <>
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Abschließen</span>
                </>
              ) : (
                <>
                  <span>Weiter</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
