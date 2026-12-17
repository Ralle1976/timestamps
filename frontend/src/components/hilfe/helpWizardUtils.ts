/**
 * Help Wizard Utilities (Pillar 4):
 * Event-Bus, Kontext-Erkennung, DOM-Zielsuche mit Sticky-Header-Kompensation
 * sowie reine Geometrie-Berechnung fuer Callout-Karte und SVG-Richtungspfeil.
 */
import type { HelpArrowPlacement } from '../../services/helpScenarioService';

export const HELP_WIZARD_START_EVENT = 'timestamps:start-help-wizard';
export const HELP_WIZARD_DISMISS_EVENT = 'timestamps:dismiss-help-wizard';
const DEMO_TOUR_DISMISS_EVENT = 'timestamps:dismiss-demo-tour';

export interface HelpWizardStartDetail {
  idOrSlug: string;
  stepIndex?: number;
}

export interface SpotlightRect {
  top: number;
  left: number;
  width: number;
  height: number;
  viewportW: number;
  viewportH: number;
}

export interface WizardCalloutLayout {
  cardTop: number;
  cardLeft: number;
  cardWidth: number;
  resolvedPlacement: 'top' | 'bottom' | 'left' | 'right' | 'center';
  arrow: {
    startX: number;
    startY: number;
    endX: number;
    endY: number;
    pathD: string;
  } | null;
}

export const CATEGORY_LABELS: Record<string, string> = {
  planer: 'Planer 2.0',
  zeiterfassung: 'Zeiterfassung & Stempeln',
  lohn_datev: 'Lohn & DATEV',
  auftraege: 'Aufträge & Bauakte',
  admin: 'Admin & Einrichtung',
  allgemein: 'Allgemein',
};

export function categoryLabel(category: string): string {
  return CATEGORY_LABELS[category] ?? category;
}

export function startHelpWizard(idOrSlug: string, stepIndex = 0): void {
  if (typeof window === 'undefined') return;
  window.dispatchEvent(new CustomEvent(DEMO_TOUR_DISMISS_EVENT));
  window.dispatchEvent(
    new CustomEvent<HelpWizardStartDetail>(HELP_WIZARD_START_EVENT, {
      detail: { idOrSlug, stepIndex },
    })
  );
}

export function dismissHelpWizard(): void {
  if (typeof window === 'undefined') return;
  window.dispatchEvent(new CustomEvent(HELP_WIZARD_DISMISS_EVENT));
}

export function suggestCategoryForPath(pathname: string): string | null {
  if (pathname.startsWith('/planer') || pathname.startsWith('/schichtplan')) {
    return 'planer';
  }
  if (
    pathname.startsWith('/dashboard') ||
    pathname.startsWith('/time-tracking') ||
    pathname.startsWith('/m/') ||
    pathname.startsWith('/korrekturen') ||
    pathname.startsWith('/antraege') ||
    pathname.startsWith('/abwesenheiten') ||
    pathname.startsWith('/urlaubskonto') ||
    pathname.startsWith('/stundenzettel') ||
    pathname.startsWith('/teams')
  ) {
    return 'zeiterfassung';
  }
  if (
    pathname.startsWith('/monatsabschluss') ||
    pathname.startsWith('/auswertung') ||
    pathname.startsWith('/zeitkarten') ||
    pathname.startsWith('/saetze')
  ) {
    return 'lohn_datev';
  }
  if (pathname.startsWith('/auftraege') || pathname.startsWith('/regieberichte')) {
    return 'auftraege';
  }
  if (
    pathname.startsWith('/einstellungen') ||
    pathname.startsWith('/mitarbeiter') ||
    pathname.startsWith('/zeitmodelle') ||
    pathname.startsWith('/merkmale') ||
    pathname.startsWith('/integrationen') ||
    pathname.startsWith('/audit')
  ) {
    return 'admin';
  }
  return null;
}

export function routesMatch(currentPath: string, currentSearch: string, targetRoute: string): boolean {
  try {
    const target = new URL(targetRoute, 'http://localhost');
    if (currentPath !== target.pathname) return false;
    if (target.search && currentSearch !== target.search) return false;
    return true;
  } catch {
    return currentPath === targetRoute;
  }
}

export function findVisibleTarget(selectors: string[]): HTMLElement | null {
  if (typeof document === 'undefined') return null;
  for (const selector of selectors) {
    try {
      const candidates = document.querySelectorAll<HTMLElement>(selector);
      for (const el of candidates) {
        const rect = el.getBoundingClientRect();
        if (rect.width > 0 && rect.height > 0) {
          return el;
        }
      }
    } catch {
      // Ignore malformed custom CSS selector from DB gracefully
    }
  }
  return null;
}

/**
 * Scrollt das Ziel-Element sichtbar und kompensiert dabei Sticky-Header,
 * Demo-Banner und mobile Bottom-Nav, damit nichts verdeckt wird.
 */
export function scrollTargetIntoViewWithHeaderOffset(el: HTMLElement): void {
  if (typeof window === 'undefined') return;
  const headerRect = document.querySelector('header')?.getBoundingClientRect();
  const demoRect = document
    .querySelector('[data-testid="demo-sandbox-banner"]')
    ?.getBoundingClientRect();
  const stickyBar = document.querySelector('[data-testid="planer-aktionsleiste"]');
  const stickyBarRect =
    stickyBar && !stickyBar.contains(el) && !el.contains(stickyBar)
      ? stickyBar.getBoundingClientRect()
      : null;

  const topOffset =
    Math.max(headerRect?.bottom ?? 64, demoRect?.bottom ?? 0, stickyBarRect?.bottom ?? 0) + 20;
  const bottomReserve = window.innerWidth < 768 ? 84 : 24;
  const rect = el.getBoundingClientRect();

  if (rect.top >= topOffset && rect.bottom <= window.innerHeight - bottomReserve) {
    return;
  }

  if (typeof el.scrollIntoView === 'function') {
    el.scrollIntoView({ behavior: 'smooth', block: 'center', inline: 'nearest' });
  }

  const afterRect = el.getBoundingClientRect();
  if (afterRect.top < topOffset && typeof window.scrollBy === 'function') {
    window.scrollBy({ top: afterRect.top - topOffset, behavior: 'smooth' });
  }
}

function clamp(n: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, n));
}

export function computeWizardCalloutAndArrow(
  spot: SpotlightRect | null,
  preferredPlacement: HelpArrowPlacement,
  vw: number,
  vh: number,
  measuredCardHeight?: number
): WizardCalloutLayout {
  const isMobile = vw < 768;
  const cardWidth = isMobile ? Math.min(348, Math.max(260, vw - 24)) : Math.min(392, vw - 32);
  const cardHeight = measuredCardHeight ?? (isMobile ? 256 : 236);
  const padX = 12;
  const topReserve = isMobile ? 12 : 16;
  const bottomReserve = isMobile ? 76 : 16;

  const hasTarget = Boolean(spot && spot.width > 0 && spot.height > 0);
  if (!hasTarget || !spot || preferredPlacement === 'none') {
    return {
      cardTop: clamp(
        isMobile ? vh - bottomReserve - cardHeight : Math.round((vh - cardHeight) / 2),
        topReserve,
        Math.max(topReserve, vh - bottomReserve - cardHeight)
      ),
      cardLeft: clamp(Math.round((vw - cardWidth) / 2), padX, Math.max(padX, vw - cardWidth - padX)),
      cardWidth,
      resolvedPlacement: 'center',
      arrow: null,
    };
  }

  const ringLeft = Math.max(4, spot.left - 8);
  const ringTop = Math.max(4, spot.top - 8);
  const ringWidth = spot.width + 16;
  const ringHeight = spot.height + 16;
  const ringRight = ringLeft + ringWidth;
  const ringBottom = ringTop + ringHeight;
  const targetCx = clamp(ringLeft + ringWidth / 2, 16, vw - 16);
  const targetCy = clamp(ringTop + ringHeight / 2, 16, vh - 16);
  const gap = isMobile ? 22 : 28;

  const canPlace: Record<'bottom' | 'top' | 'right' | 'left', boolean> = {
    bottom: vh - bottomReserve - (ringBottom + gap) >= cardHeight,
    top: ringTop - topReserve - gap >= cardHeight,
    right: !isMobile && vw - padX - (ringRight + gap) >= cardWidth,
    left: !isMobile && ringLeft - padX - gap >= cardWidth,
  };

  const order: Array<'bottom' | 'top' | 'right' | 'left'> =
    preferredPlacement === 'auto'
      ? ['bottom', 'top', 'right', 'left']
      : [
          preferredPlacement,
          ...(['bottom', 'top', 'right', 'left'] as const).filter((s) => s !== preferredPlacement),
        ];

  const chosen = order.find((side) => canPlace[side]) ?? null;

  let cardTop: number;
  let cardLeft: number;
  let resolvedPlacement: WizardCalloutLayout['resolvedPlacement'];

  if (chosen === 'bottom') {
    resolvedPlacement = 'bottom';
    cardTop = clamp(Math.round(ringBottom + gap), topReserve, vh - bottomReserve - cardHeight);
    cardLeft = clamp(Math.round(targetCx - cardWidth / 2), padX, vw - cardWidth - padX);
  } else if (chosen === 'top') {
    resolvedPlacement = 'top';
    cardTop = clamp(Math.round(ringTop - gap - cardHeight), topReserve, vh - bottomReserve - cardHeight);
    cardLeft = clamp(Math.round(targetCx - cardWidth / 2), padX, vw - cardWidth - padX);
  } else if (chosen === 'right') {
    resolvedPlacement = 'right';
    cardLeft = clamp(Math.round(ringRight + gap), padX, vw - cardWidth - padX);
    cardTop = clamp(Math.round(targetCy - cardHeight / 2), topReserve, vh - bottomReserve - cardHeight);
  } else if (chosen === 'left') {
    resolvedPlacement = 'left';
    cardLeft = clamp(Math.round(ringLeft - gap - cardWidth), padX, vw - cardWidth - padX);
    cardTop = clamp(Math.round(targetCy - cardHeight / 2), topReserve, vh - bottomReserve - cardHeight);
  } else {
    // Fallback bei sehr großen Ziel-Flächen (z.B. ganze Planungstafel):
    // Karte sauber unten (bzw. oben, wenn Ziel unten liegt) andocken.
    const preferBottomDock = ringTop < vh * 0.45;
    resolvedPlacement = preferBottomDock ? 'bottom' : 'top';
    cardTop = preferBottomDock
      ? Math.max(topReserve, vh - bottomReserve - cardHeight)
      : topReserve;
    cardLeft = clamp(Math.round(targetCx - cardWidth / 2), padX, vw - cardWidth - padX);
  }

  let startX = clamp(Math.round(cardLeft + cardWidth / 2), 12, vw - 12);
  let startY = clamp(Math.round(cardTop + cardHeight / 2), 12, vh - 12);
  let endX = clamp(Math.round(targetCx), 10, vw - 10);
  let endY = clamp(Math.round(targetCy), 10, vh - 10);

  if (resolvedPlacement === 'bottom') {
    startX = clamp(Math.round(targetCx), cardLeft + 28, cardLeft + cardWidth - 28);
    startY = cardTop - 2;
    endX = clamp(Math.round(targetCx), ringLeft + 12, ringRight - 12);
    const preferredEndY = ringBottom + 4;
    endY =
      preferredEndY <= cardTop - 14
        ? clamp(Math.round(preferredEndY), 10, vh - 10)
        : clamp(Math.round(Math.max(ringTop + 14, cardTop - 36)), 10, cardTop - 16);
  } else if (resolvedPlacement === 'top') {
    startX = clamp(Math.round(targetCx), cardLeft + 28, cardLeft + cardWidth - 28);
    startY = cardTop + cardHeight + 2;
    endX = clamp(Math.round(targetCx), ringLeft + 12, ringRight - 12);
    const preferredEndY = ringTop - 4;
    endY =
      preferredEndY >= cardTop + cardHeight + 14
        ? clamp(Math.round(preferredEndY), 10, vh - 10)
        : clamp(Math.round(Math.min(ringBottom - 14, cardTop + cardHeight + 36)), cardTop + cardHeight + 16, vh - 10);
  } else if (resolvedPlacement === 'right') {
    startX = cardLeft - 2;
    startY = clamp(Math.round(targetCy), cardTop + 28, cardTop + cardHeight - 28);
    endX = clamp(Math.round(ringRight + 4), 10, cardLeft - 10);
    endY = clamp(Math.round(targetCy), ringTop + 12, ringBottom - 12);
  } else if (resolvedPlacement === 'left') {
    startX = cardLeft + cardWidth + 2;
    startY = clamp(Math.round(targetCy), cardTop + 28, cardTop + cardHeight - 28);
    endX = clamp(Math.round(ringLeft - 4), cardLeft + cardWidth + 10, vw - 10);
    endY = clamp(Math.round(targetCy), ringTop + 12, ringBottom - 12);
  }

  const dx = endX - startX;
  const dy = endY - startY;
  const dist = Math.hypot(dx, dy);

  if (dist < 12) {
    return {
      cardTop,
      cardLeft,
      cardWidth,
      resolvedPlacement,
      arrow: null,
    };
  }

  // Leichter Bogen senkrecht zur Pfeilrichtung fuer gute Lesbarkeit
  const bend = Math.min(26, Math.max(8, Math.round(dist * 0.14)));
  const nx = -dy / dist;
  const ny = dx / dist;
  const ctrlX = Math.round((startX + endX) / 2 + nx * bend);
  const ctrlY = Math.round((startY + endY) / 2 + ny * bend);
  const pathD = `M ${startX} ${startY} Q ${ctrlX} ${ctrlY} ${endX} ${endY}`;

  return {
    cardTop,
    cardLeft,
    cardWidth,
    resolvedPlacement,
    arrow: {
      startX,
      startY,
      endX,
      endY,
      pathD,
    },
  };
}
