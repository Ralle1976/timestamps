/**
 * Definitionen der VR-Leitstand-Flächen (S-VR-Planer): die sechs In-World-Panels,
 * der Nav-Streifen und die fünf interaktiven Sculta-Stationen.
 */

/** Die sechs Schaltzentrale-Panels, die in VR als Flächen im Raum umschaltbar sind. */
export type VrPanelId = 'planer' | 'inbox' | 'auswertung' | 'audit' | 'integrationen' | 'hilfe';

export interface PortalDefinition {
  id: VrPanelId;
  label: string;
  sublabel: string;
  route: string;
}

export const VR_QUICK_PORTALS: readonly PortalDefinition[] = [
  {
    id: 'planer',
    label: 'Ressourcenplaner Pro',
    sublabel: 'Auslastung & Aufträge',
    route: '/planer',
  },
  {
    id: 'inbox',
    label: 'Konflikt-Inbox (D1)',
    sublabel: 'Pausen & Nachbearbeitung',
    route: '/inbox',
  },
  {
    id: 'auswertung',
    label: 'Auswertung & DATEV',
    sublabel: 'Arbeits- & Leistungsnachweise',
    route: '/auswertung',
  },
  {
    id: 'audit',
    label: 'GoBD-Audit & Doku',
    sublabel: 'Hash-Chain & Verfahren',
    route: '/audit',
  },
  {
    id: 'integrationen',
    label: 'API & Integrationen',
    sublabel: 'X-API-Key & Lohnexport',
    route: '/integrationen',
  },
  {
    id: 'hilfe',
    label: 'Hilfe & Rechtskompass',
    sublabel: 'EuGH / BAG / ArbZG',
    route: '/hilfe',
  },
];

export function portalFuerPanel(id: VrPanelId): PortalDefinition {
  return VR_QUICK_PORTALS.find((p) => p.id === id) ?? VR_QUICK_PORTALS[0];
}

export type StationKey = 'worker' | 'crew' | 'vehicle' | 'machine' | 'site';

export interface VrStation {
  key: StationKey;
  /** Titel des Fokus, den ein Klick auf die Station setzt. */
  label: string;
  url: string;
  /** Winkel der Station auf der Konsole in Grad, 0 = geradeaus. */
  winkel: number;
}

export const VR_STATIONS: readonly VrStation[] = [
  { key: 'worker', label: 'Mitarbeiter', url: '/models/sculta/worker.glb', winkel: -34 },
  { key: 'crew', label: 'Kolonnen', url: '/models/sculta/crew.glb', winkel: -17 },
  { key: 'vehicle', label: 'Fahrzeuge', url: '/models/sculta/vehicle.glb', winkel: 0 },
  { key: 'machine', label: 'Maschinen', url: '/models/sculta/machine.glb', winkel: 17 },
  { key: 'site', label: 'Baustellen & Aufträge', url: '/models/sculta/site.glb', winkel: 34 },
];
