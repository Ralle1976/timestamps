/**
 * useQuickStampDialDock — where the QuickStampDial sits: left or right, and
 * whether the viewport is too flat for the arc (landscape dock instead). A
 * maximized canvas hides the dial entirely.
 *
 * While active, the position is re-evaluated on resize, scroll, the canvas
 * toggle and layout changes in <main> - one measurement per animation frame.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import type { DockSide } from './quickStampDialLayout';

export function useQuickStampDialDock(active: boolean) {
  const [side, setSide] = useState<DockSide>('end');
  const [landscapeCompact, setLandscapeCompact] = useState(false);
  const [canvasMaximized, setCanvasMaximized] = useState(false);
  const rafRef = useRef<number | null>(null);

  const evaluate = useCallback(() => {
    if (typeof window === 'undefined' || typeof document === 'undefined') return;
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    setLandscapeCompact(vh <= 500);

    const maxCanvasOpen = Boolean(
      document.querySelector('[data-canvas-id][data-maximized="true"]'),
    );
    setCanvasMaximized(maxCanvasOpen);
    if (maxCanvasOpen) return;

    const size = vh <= 500 ? 44 : vw >= 640 ? 54 : 48;
    const bottomGap = vh <= 500 ? (vw >= 768 ? 12 : 56) : vw >= 768 ? 24 : 80;
    const sideGap = vh <= 500 ? 12 : vw >= 768 ? 24 : 16;

    const endRect = {
      left: vw - sideGap - size,
      right: vw - sideGap,
      top: vh - bottomGap - size,
      bottom: vh - bottomGap,
    };
    const startRect = {
      left: sideGap,
      right: sideGap + size,
      top: vh - bottomGap - size,
      bottom: vh - bottomGap,
    };

    const targets = document.querySelectorAll<HTMLElement>(
      'main button, main a[href], main [role="button"], main input, main select',
    );
    const pad = 6;
    let endHits = 0;
    let startHits = 0;
    for (const el of targets) {
      const r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      if (r.bottom < 0 || r.top > vh || r.right < 0 || r.left > vw) continue;
      if (
        !(
          endRect.right + pad < r.left ||
          endRect.left - pad > r.right ||
          endRect.bottom + pad < r.top ||
          endRect.top - pad > r.bottom
        )
      ) {
        endHits += 1;
      }
      if (
        !(
          startRect.right + pad < r.left ||
          startRect.left - pad > r.right ||
          startRect.bottom + pad < r.top ||
          startRect.top - pad > r.bottom
        )
      ) {
        startHits += 1;
      }
    }
    setSide(endHits > 0 && startHits < endHits ? 'start' : 'end');
  }, []);

  useEffect(() => {
    if (!active || typeof window === 'undefined') return;
    const scheduleEval = () => {
      if (rafRef.current !== null) return;
      rafRef.current = window.requestAnimationFrame(() => {
        rafRef.current = null;
        evaluate();
      });
    };

    evaluate();
    window.addEventListener('resize', scheduleEval);
    window.addEventListener('scroll', scheduleEval, true);
    window.addEventListener('zr:canvas-maximized', scheduleEval);
    const mainEl = document.querySelector('main');
    const observer =
      typeof MutationObserver !== 'undefined' && mainEl
        ? new MutationObserver(scheduleEval)
        : null;
    observer?.observe(mainEl!, { childList: true, subtree: true, attributes: true });

    return () => {
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }
      window.removeEventListener('resize', scheduleEval);
      window.removeEventListener('scroll', scheduleEval, true);
      window.removeEventListener('zr:canvas-maximized', scheduleEval);
      observer?.disconnect();
    };
  }, [active, evaluate]);

  return { side, landscapeCompact, canvasMaximized };
}
