/**
 * ThemeModeToggle — Light/Dark switch shared by every header.
 * The accessible name ("Hell / Dunkel") never changes; aria-pressed reports the
 * dark mode. The icon shows the mode a click switches to, the action lives in
 * the title. The active word is bold and carries an edge, like a tab, so the
 * state also reads where the icon is small. Below 640px the words are hidden,
 * since most headers are full there.
 */

import React from 'react';
import { Moon, Sun } from 'lucide-react';
import { useI18n } from '../../i18n';
import { useTenantTheme } from '../../theme';
import { cn } from '../../utils';

interface ThemeModeToggleProps {
  className?: string;
  showLabelOnMobile?: boolean;
}

export const ThemeModeToggle: React.FC<ThemeModeToggleProps> = ({ className, showLabelOnMobile = false }) => {
  const { colorMode, toggleColorMode } = useTenantTheme();
  const { t } = useI18n();

  const isDark = colorMode === 'dark';
  const light = t('theme.light');
  const dark = t('theme.dark');
  const title = isDark ? t('brand.lightModeTooltip') : t('brand.darkModeTooltip');

  return (
    <button
      type="button"
      onClick={toggleColorMode}
      aria-label={`${light} / ${dark}`}
      aria-pressed={isDark}
      title={title}
      data-testid="color-mode-toggle"
      className={cn(
        'inline-flex min-h-[44px] min-w-[44px] shrink-0 items-center justify-center gap-2 rounded-md',
        'border border-ink-strong bg-surface-canvas px-2.5 text-sm text-ink',
        'transition-colors duration-150 hover:bg-surface-sunken',
        'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--zr-focus)]',
        className
      )}
    >
      {isDark ? (
        <Sun className="h-4 w-4 shrink-0" aria-hidden="true" />
      ) : (
        <Moon className="h-4 w-4 shrink-0" aria-hidden="true" />
      )}
      <span className={showLabelOnMobile ? 'inline' : 'hidden sm:inline'}>
        <span className={cn('border-b-2 pb-0.5', isDark ? 'border-transparent text-ink-muted' : 'border-current font-bold')}>{light}</span>
        {' / '}
        <span className={cn('border-b-2 pb-0.5', isDark ? 'border-current font-bold' : 'border-transparent text-ink-muted')}>{dark}</span>
      </span>
    </button>
  );
};

ThemeModeToggle.displayName = 'ThemeModeToggle';
