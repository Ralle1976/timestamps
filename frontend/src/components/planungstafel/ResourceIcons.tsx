/**
 * Eigenerstellte Original-Vektor-Icons (ohne Drittanbieter-Iconsets),
 * abgeleitet aus den TimeStamps Sculta-3D-Modellen (worker, crew, vehicle, machine, site).
 */
import React from 'react';
import { isVehicleResource } from './resourceIconUtils';

export interface ResourceIconProps {
  className?: string;
  title?: string;
}

/** Mitarbeiter-Figur mit Schutzhelm & Warnweste (Sculta-Design). */
export const WorkerIcon: React.FC<ResourceIconProps> = ({ className = 'h-4 w-4', title }) => (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.8"
    strokeLinecap="round"
    strokeLinejoin="round"
    className={className}
    aria-hidden={title ? undefined : true}
    role={title ? 'img' : undefined}
  >
    {title ? <title>{title}</title> : null}
    <path d="M12 3v2" />
    <path d="M7.5 8a4.5 4.5 0 0 1 9 0" />
    <path d="M6 8h12" />
    <circle cx="12" cy="10.2" r="2.2" />
    <path d="M6.5 20.5v-3.2a3.3 3.3 0 0 1 3.3-3.3h4.4a3.3 3.3 0 0 1 3.3 3.3v3.2" />
    <path d="M7 17.5h10" />
  </svg>
);

/** Kolonne / Team mit zwei Schutzhelmen (Sculta Crew-Design). */
export const CrewIcon: React.FC<ResourceIconProps> = ({ className = 'h-4 w-4', title }) => (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.8"
    strokeLinecap="round"
    strokeLinejoin="round"
    className={className}
    aria-hidden={title ? undefined : true}
    role={title ? 'img' : undefined}
  >
    {title ? <title>{title}</title> : null}
    <path d="M4 9.5h7" />
    <path d="M5 9.5a2.5 2.5 0 0 1 5 0" />
    <circle cx="7.5" cy="11.2" r="1.7" />
    <path d="M3.5 19.5v-2.2A2.8 2.8 0 0 1 6.3 14.5h2.4a2.8 2.8 0 0 1 2.8 2.8v2.2" />
    <path d="M13 10.5h7" />
    <path d="M14 10.5a2.5 2.5 0 0 1 5 0" />
    <circle cx="16.5" cy="12.2" r="1.7" />
    <path d="M13 19.5v-2a2.5 2.5 0 0 1 2.5-2.5h2.2a2.5 2.5 0 0 1 2.5 2.5v2" />
  </svg>
);

/** Einsatzfahrzeug / Pritschenwagen mit Rundumleuchte (Sculta Vehicle-Design). */
export const VehicleIcon: React.FC<ResourceIconProps> = ({ className = 'h-4 w-4', title }) => (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.8"
    strokeLinecap="round"
    strokeLinejoin="round"
    className={className}
    aria-hidden={title ? undefined : true}
    role={title ? 'img' : undefined}
  >
    {title ? <title>{title}</title> : null}
    <rect x="2.5" y="11" width="9" height="5.5" rx="1" />
    <path d="M11.5 16.5V7.5h4.8l3.2 3.8v5.2H11.5Z" />
    <path d="M13.5 9.5h2.2l1.8 2h-4V9.5Z" />
    <path d="M14.5 5.5v2" />
    <circle cx="7" cy="18" r="2" />
    <circle cx="16.5" cy="18" r="2" />
  </svg>
);

/** Baumaschine / Kompaktbagger mit Ausleger (Sculta Machine-Design). */
export const MachineIcon: React.FC<ResourceIconProps> = ({ className = 'h-4 w-4', title }) => (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.8"
    strokeLinecap="round"
    strokeLinejoin="round"
    className={className}
    aria-hidden={title ? undefined : true}
    role={title ? 'img' : undefined}
  >
    {title ? <title>{title}</title> : null}
    <rect x="3" y="15.5" width="12" height="4" rx="2" />
    <path d="M4.5 15.5v-3.5h7v3.5" />
    <path d="M5.5 12V7.5h4.5l1.2 4.5" />
    <path d="M11.5 11.5l5-5 3.5 4-1.5 3.5" />
    <path d="M17.5 14h3l-1 3h-2.5Z" />
  </svg>
);

/** Auftrag / Baustelle mit Portalrahmen & Pylon (Sculta Site-Design). */
export const OrderSiteIcon: React.FC<ResourceIconProps> = ({ className = 'h-4 w-4', title }) => (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.8"
    strokeLinecap="round"
    strokeLinejoin="round"
    className={className}
    aria-hidden={title ? undefined : true}
    role={title ? 'img' : undefined}
  >
    {title ? <title>{title}</title> : null}
    <path d="M3 20h18" />
    <path d="M5 20V6h10v14" />
    <path d="M4 6h12" />
    <path d="M7.5 10h5" />
    <path d="M7.5 13.5h5" />
    <path d="M16.5 20l1.5-5.5h2L21.5 20" />
  </svg>
);

/** VR/AR Schaltzentrale Headset-Icon (TimeStamps Admin XR). */
export const VrHeadsetIcon: React.FC<ResourceIconProps> = ({ className = 'h-4 w-4', title }) => (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.8"
    strokeLinecap="round"
    strokeLinejoin="round"
    className={className}
    aria-hidden={title ? undefined : true}
    role={title ? 'img' : undefined}
  >
    {title ? <title>{title}</title> : null}
    <rect x="2.5" y="7" width="19" height="10" rx="3" />
    <path d="M9 17c1-2.5 5-2.5 6 0" />
    <circle cx="8" cy="11.5" r="1.5" />
    <circle cx="16" cy="11.5" r="1.5" />
  </svg>
);

export const ResourceTypeIcon: React.FC<{
  typ: 'mitarbeiter' | 'fahrzeug' | 'maschine' | 'extern' | 'kolonne' | 'auftrag';
  name?: string;
  kennzeichen?: string | null;
  className?: string;
}> = ({ typ, name = '', kennzeichen, className = 'h-4 w-4' }) => {
  if (typ === 'auftrag') return <OrderSiteIcon className={className} />;
  if (typ === 'kolonne') return <CrewIcon className={className} />;
  if (typ === 'fahrzeug') return <VehicleIcon className={className} />;
  if (typ === 'maschine') {
    return isVehicleResource(name, kennzeichen) ? (
      <VehicleIcon className={className} />
    ) : (
      <MachineIcon className={className} />
    );
  }
  if (typ === 'extern') return <CrewIcon className={className} />;
  return <WorkerIcon className={className} />;
};
