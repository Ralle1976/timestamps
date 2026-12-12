/**
 * useCockpitKpi — Live-Kennzahlen des Verwaltungs-Cockpits.
 *
 * Laedt beim Mount, pollt danach im Minutentakt und beendet das Intervall
 * beim Unmount. Der letzte gueltige Stand liegt im Cockpit-Store und bleibt
 * damit auch beim Seitenwechsel erhalten.
 */

import { useEffect } from 'react';
import { useCockpitStore } from '../store';

export function useCockpitKpi() {
  const { kpi, laedt, fehler, veraltet, laden, pollingStarten } = useCockpitStore();

  useEffect(() => {
    void laden();
    return pollingStarten();
  }, [laden, pollingStarten]);

  return {
    kpi,
    laedt,
    fehler,
    veraltet,
    neuLaden: laden,
  };
}
