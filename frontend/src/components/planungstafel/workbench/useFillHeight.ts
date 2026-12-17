import { useLayoutEffect, useState, type RefObject } from 'react';
import { useCanvasLayout } from '../../common/resizableCanvasUtils';

/** Platz, der unter der Tafel bleiben muss: Legende, Seitenrand, Fußerholung. */
const RESERVE_UNTEN = 120;
const MIN_HOEHE = 320;

/**
 * Fuellt die Tafel auf dem Desktop bis zum unteren Rand des Fensters aus,
 * damit sie eigene Bildlaeufe bekommt. Auf kleineren Geraeten fließt die
 * Seite normal. Innerhalb eines vergroesserten oder manuell skalierten
 * ResizableMaximizeCanvas übernimmt der Canvas die Hoehensteuerung.
 */
export function useFillHeight(
  ref: RefObject<HTMLElement>, ausloeser: string,
): number | undefined {
  const { isInsideCanvas, isMaximized, customHeightPx } = useCanvasLayout();
  const autoHoehe = useWindowFillHeight(ref, ausloeser);
  return isInsideCanvas && (isMaximized || customHeightPx !== null) ? undefined : autoHoehe;
}

function useWindowFillHeight(
  ref: RefObject<HTMLElement>, ausloeser: string,
): number | undefined {
  const [hoehe, setHoehe] = useState<number | undefined>(undefined);

  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const messen = () => {
      if (!window.matchMedia('(min-width: 1024px)').matches) {
        setHoehe(undefined);
        return;
      }
      const oben = el.getBoundingClientRect().top + window.scrollY;
      setHoehe(Math.max(MIN_HOEHE, window.innerHeight - oben - RESERVE_UNTEN));
    };
    messen();
    window.addEventListener('resize', messen);
    const beobachter = new ResizeObserver(messen);
    if (el.parentElement) beobachter.observe(el.parentElement);
    document.fonts?.ready.then(messen).catch(() => undefined);
    return () => {
      window.removeEventListener('resize', messen);
      beobachter.disconnect();
    };
  }, [ref, ausloeser]);

  return hoehe;
}
