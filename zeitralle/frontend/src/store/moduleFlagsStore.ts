/**
 * Module-Flags Store (MS 13)
 * Wirksame Modul-Flags des Mandanten (Branchen-Preset plus Ueberschreibungen)
 * fuer Navigation, Routen-Schutz und Hilfe. Bewusst nicht persistiert: Die
 * Flags gehoeren zum Mandanten und werden nach jeder Anmeldung frisch geladen.
 *
 * Fail-open: Bis sie geladen sind - und dauerhaft, falls das Laden scheitert -
 * gilt jedes Modul als aktiv. Ein abgeschaltetes Modul ist keine
 * Sicherheitsgrenze, also darf ein Netzwerkfehler niemanden seine Navigation nehmen.
 */
import { create } from 'zustand';
import { fetchBranchenEinstellungen } from '../services/branchenService';
import { useAuthStore } from './authStore';
import { ALLE_MODULE_AKTIV, type BranchenEinstellungen, type ModuleFlags } from '../types';

interface ModuleFlagsState {
  flags: ModuleFlags;
  /** true, sobald der Mandantenstand da ist (oder der Versuch gescheitert ist). */
  geladen: boolean;
  einstellungen: BranchenEinstellungen | null;
  anwenden: (einstellungen: BranchenEinstellungen) => void;
  laden: () => Promise<void>;
  zuruecksetzen: () => void;
}

// Zaehler je Anmeldung. Eine Antwort, die erst nach dem Abmelden eintrifft,
// gehoert zu einem abgelaufenen Zaehler und wird verworfen.
let epoche = 0;
let laufendeEpoche = -1;

export const useModuleFlagsStore = create<ModuleFlagsState>()((set, get) => ({
  flags: ALLE_MODULE_AKTIV,
  geladen: false,
  einstellungen: null,

  anwenden: (einstellungen) =>
    // Degenerierte Antwort ohne Flags-Objekt (z.B. leeres 200) darf die
    // Navigation nicht nehmen - Fail-open gilt fuer den ganzen Pfad.
    set({ flags: einstellungen.flags ?? ALLE_MODULE_AKTIV, geladen: true, einstellungen }),

  laden: async () => {
    // Navigation, Header und Route mounten gleichzeitig - ein Request je Session genuegt.
    if (get().geladen || laufendeEpoche === epoche) return;
    laufendeEpoche = epoche;
    const eigeneEpoche = epoche;
    try {
      const einstellungen = await fetchBranchenEinstellungen();
      if (eigeneEpoche === epoche) useModuleFlagsStore.getState().anwenden(einstellungen);
    } catch {
      if (eigeneEpoche === epoche) set({ geladen: true });
    } finally {
      if (laufendeEpoche === eigeneEpoche) laufendeEpoche = -1;
    }
  },

  zuruecksetzen: () => {
    epoche += 1;
    set({ flags: ALLE_MODULE_AKTIV, geladen: false, einstellungen: null });
  },
}));

// Der naechste Nutzer dieses Browsers kann in einem anderen Mandanten arbeiten.
useAuthStore.subscribe((state, vorher) => {
  if (vorher.isAuthenticated && !state.isAuthenticated) {
    useModuleFlagsStore.getState().zuruecksetzen();
  }
});
