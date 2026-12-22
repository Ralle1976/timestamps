/**
 * VrQuickPortals — the 2D twins of the 3D portals: same targets, reachable without
 * WebGL or a headset (accessible fallback next to the VR stage).
 */
import React from 'react';
import { Link } from 'react-router-dom';
import { VR_QUICK_PORTALS } from './vrPanels';

export const VrQuickPortals: React.FC = () => (
  <section aria-labelledby="vr-quick-portals-titel" data-testid="vr-quick-portals">
    <h2 id="vr-quick-portals-titel" className="mb-2 text-sm font-bold text-ink">
      In 2D öffnen
    </h2>
    <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
      {VR_QUICK_PORTALS.map((portal) => (
        <Link
          key={portal.id}
          to={portal.route}
          className="min-h-[44px] rounded-lg border border-ink-border bg-surface p-3 text-xs transition-colors hover:border-primary-600 hover:bg-primary-50/40"
        >
          <div className="font-bold text-ink">{portal.label}</div>
          <div className="mt-0.5 text-[11px] text-ink-muted">{portal.sublabel}</div>
        </Link>
      ))}
    </div>
  </section>
);
