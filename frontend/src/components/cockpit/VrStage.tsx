/**
 * VrStage — the only dark island of the app (Wave 10A).
 * data-theme="dark" resolves the semantic classes to dark values while the page is
 * light. The inline variables carry the tenant's dark tokens: without them the static
 * default block of index.css would override a non-default preset inside the island.
 */
import React, { type ReactNode, type Ref } from 'react';
import { useTenantTheme } from '../../theme/context';
import { buildThemeVariables } from '../../theme/domTheme';

interface VrStageProps {
  mountRef: Ref<HTMLDivElement>;
  hint: ReactNode;
  status: ReactNode;
}

export const VrStage: React.FC<VrStageProps> = ({ mountRef, hint, status }) => {
  const { activeBranding } = useTenantTheme();
  const { variables } = buildThemeVariables(activeBranding, 'dark');

  return (
    <div
      data-theme="dark"
      style={variables}
      className="relative overflow-hidden rounded-xl border border-ink-strong bg-surface-canvas shadow-sm"
    >
      <div ref={mountRef} data-testid="vr-cockpit-canvas-host" className="h-[520px] w-full" />
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-ink-border bg-surface-sunken px-4 py-2 text-xs text-ink-muted">
        <span className="inline-flex items-center gap-1.5 rounded-md bg-primary-50 px-2 py-0.5 text-[11px] font-semibold text-primary-600">
          3D-Bühne
        </span>
        <span>{hint}</span>
        <span className="font-mono text-[11px] text-warning-600">{status}</span>
      </div>
    </div>
  );
};
