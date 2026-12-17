/**
 * BrandMark — the "TS" tile with the brand name, shared by the public header
 * and the landing page. Colors come from the tenant tokens only.
 */

import React from 'react';
import { useTenantTheme } from '../../theme';
import { cn } from '../../utils';

export const BrandMark: React.FC<{ tagline?: string; className?: string }> = ({
  tagline,
  className,
}) => {
  const { brandName } = useTenantTheme();

  return (
    <span className={cn('flex items-center gap-2.5 text-ink', className)}>
      <span
        aria-hidden="true"
        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary-600 text-xs font-extrabold tracking-tight text-primary-contrast"
      >
        TS
      </span>
      <span>
        <span className="block text-sm font-bold leading-none">{brandName}</span>
        {tagline && <span className="block text-[11px] text-ink-muted">{tagline}</span>}
      </span>
    </span>
  );
};

BrandMark.displayName = 'BrandMark';
