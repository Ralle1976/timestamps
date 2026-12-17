/**
 * ColorModeSwitch — the Hell/Dunkel switch on the design card.
 *
 * Brushed Graphite always renders dark, so the same switch picks the depth there.
 * The card passes the fitting labels.
 */
import React from 'react';
import { Moon, Sun } from 'lucide-react';
import type { ColorMode } from '../../theme';

interface ColorModeSwitchProps {
  colorMode: ColorMode;
  onChange: (mode: ColorMode) => void;
  label: string;
  lightLabel: string;
  darkLabel: string;
  hint: string;
}

export const ColorModeSwitch: React.FC<ColorModeSwitchProps> = ({
  colorMode,
  onChange,
  label,
  lightLabel,
  darkLabel,
  hint,
}) => {
  const modes = [
    { mode: 'light' as const, testId: 'theme-mode-light', Icon: Sun, text: lightLabel },
    { mode: 'dark' as const, testId: 'theme-mode-dark', Icon: Moon, text: darkLabel },
  ];

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-ink-border bg-surface-sunken px-3.5 py-3">
      <div>
        <p className="text-sm font-medium text-ink">{label}</p>
        <p className="text-xs text-ink-muted">{hint}</p>
      </div>
      <div className="inline-flex rounded-md border border-ink-strong bg-surface p-1">
        {modes.map(({ mode, testId, Icon, text }) => (
          <button
            key={mode}
            type="button"
            data-testid={testId}
            aria-pressed={colorMode === mode}
            onClick={() => onChange(mode)}
            className={`inline-flex min-h-[44px] items-center gap-1.5 rounded px-3 text-xs font-medium transition-colors duration-150 ${
              colorMode === mode ? 'bg-primary-600 text-primary-contrast' : 'text-ink hover:bg-surface-sunken'
            }`}
          >
            <Icon className="h-4 w-4" aria-hidden="true" />
            <span>{text}</span>
          </button>
        ))}
      </div>
    </div>
  );
};
