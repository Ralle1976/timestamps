import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import {
  CrewIcon,
  MachineIcon,
  OrderSiteIcon,
  ResourceTypeIcon,
  VehicleIcon,
  VrHeadsetIcon,
  WorkerIcon,
} from '../ResourceIcons';
import { isVehicleResource } from '../resourceIconUtils';

describe('Eigenerstellte Sculta-abgeleitete ResourceIcons', () => {
  it('erkennt Fahrzeuge sicher und unterscheidet von Maschinen', () => {
    expect(isVehicleResource('Transporter Sprinter Kasten')).toBe(true);
    expect(isVehicleResource('Bagger 3t', 'B-TS 204')).toBe(true);
    expect(isVehicleResource('Kompaktbagger 2,5t')).toBe(false);
  });

  it('rendert alle Vektor-Icons als barrierefreie SVGs', () => {
    const all = [
      <WorkerIcon key="w" title="Mitarbeiter" />,
      <CrewIcon key="c" title="Kolonne" />,
      <VehicleIcon key="v" title="Fahrzeug" />,
      <MachineIcon key="m" title="Maschine" />,
      <OrderSiteIcon key="o" title="Auftrag" />,
      <VrHeadsetIcon key="x" title="VR" />,
      <ResourceTypeIcon key="r1" typ="maschine" name="Sprinter Pritsche" />,
      <ResourceTypeIcon key="r2" typ="maschine" name="Kettensaege" />,
    ];
    for (const el of all) {
      const html = renderToStaticMarkup(el);
      expect(html).toContain('<svg');
      expect(html).toContain('viewBox="0 0 24 24"');
    }
  });
});
