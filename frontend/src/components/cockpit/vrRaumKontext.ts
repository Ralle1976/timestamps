/**
 * Kontext des VR-Leitstands (S-VR-Planer): die 2D-Zwillinge der In-World-Flächen
 * lesen den Stand und rufen dieselben Controller-Aktionen auf wie Maus und Laser.
 */
import { createContext, useContext } from 'react';
import type { VrRoomController } from './vrRoomController';
import type { VrRoomStand } from './vrRoomTypen';

export interface VrRaumBindung {
  stand: VrRoomStand;
  raum: VrRoomController;
  in2dOeffnen: () => Promise<void>;
  vrVerlassen: () => Promise<void>;
  /** „desktop" oder der laufende XR-Modus. */
  modus: string;
}

export const VrRaumKontext = createContext<VrRaumBindung | null>(null);

export function useVrRaum(): VrRaumBindung {
  const bindung = useContext(VrRaumKontext);
  if (!bindung) throw new Error('useVrRaum braucht einen VrRaumKontext.Provider');
  return bindung;
}
