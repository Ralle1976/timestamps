/**
 * useModuleFlags (MS 13)
 * Wirksame Modul-Flags des Mandanten fuer Navigation, Routen und Felder.
 * Laedt den Stand einmal je Anmeldung; istAktiv() bleibt true, bis er da ist.
 */
import { useEffect, useMemo } from 'react';
import { useAuthStore, useModuleFlagsStore } from '../store';
import type { ModuleFlag, ModuleFlags } from '../types';

export interface ModuleFlagsHook {
  flags: ModuleFlags;
  geladen: boolean;
  istAktiv: (flag: ModuleFlag) => boolean;
}

export function useModuleFlags(): ModuleFlagsHook {
  const flags = useModuleFlagsStore((state) => state.flags);
  const geladen = useModuleFlagsStore((state) => state.geladen);
  const laden = useModuleFlagsStore((state) => state.laden);
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);

  useEffect(() => {
    if (isAuthenticated && !geladen) void laden();
  }, [isAuthenticated, geladen, laden]);

  return useMemo(
    () => ({ flags, geladen, istAktiv: (flag: ModuleFlag) => flags[flag] !== false }),
    [flags, geladen],
  );
}
