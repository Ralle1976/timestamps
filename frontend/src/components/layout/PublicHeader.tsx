/**
 * PublicHeader — sticky top bar for pages outside the logged-in app: brand mark
 * on the left, theme switch on the right, at the same spot on every page.
 */

import React from 'react';
import { Link } from 'react-router-dom';
import { ThemeModeToggle } from '../common/ThemeModeToggle';
import { BrandMark } from './BrandMark';

export const PublicHeader: React.FC<{ tagline?: string }> = ({ tagline }) => (
  <header className="sticky top-0 z-20 border-b border-ink-border bg-surface">
    <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
      <Link to="/landing" className="rounded-md">
        <BrandMark tagline={tagline} />
      </Link>
      <ThemeModeToggle showLabelOnMobile />
    </div>
  </header>
);

PublicHeader.displayName = 'PublicHeader';
