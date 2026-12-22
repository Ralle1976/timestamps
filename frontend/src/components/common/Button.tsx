/**
 * Button Component — DESIGN.md v2
 * Safety-Orange Primäraktion, ruhige Graphit-/Papier-Sekundäraktionen, >= 44px Touch-Ziel.
 */

import React from 'react';
import { useI18n } from '../../i18n';
import { cn, wrapBidiTextRuns } from '../../utils';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'success' | 'danger' | 'ghost';
  size?: 'sm' | 'md' | 'lg' | 'xl';
  isLoading?: boolean;
  fullWidth?: boolean;
}

const SPINNER_LAYOUT_TOKEN = /^(?:(?:sm|md|lg|xl|2xl):)?-?(?:m|ms|me|ml|mr|mx|my|h|w|size)-|^shrink(?:-0)?$/;
const HAS_SIZE_TOKEN = /^(?:(?:sm|md|lg|xl|2xl):)?(?:h|w|size)-/;

function isIconElement(
  node: React.ReactNode
): node is React.ReactElement<{ className?: string; children?: React.ReactNode }> {
  if (!React.isValidElement(node)) return false;
  if (node.type === React.Fragment) return false;
  if (node.type === 'svg') return true;
  const props = node.props as { children?: React.ReactNode };
  return typeof node.type !== 'string' && props.children === undefined;
}

function spinnerClassesFromIcon(iconClassName?: string): string {
  const tokens = (iconClassName ?? '').split(/\s+/).filter((t) => SPINNER_LAYOUT_TOKEN.test(t));
  if (!tokens.some((t) => HAS_SIZE_TOKEN.test(t))) {
    tokens.push('h-4', 'w-4');
  }
  return cn('animate-spin', ...tokens);
}

function LoadingSpinner({ className }: { className: string }) {
  return (
    <svg
      className={className}
      xmlns="http://www.w3.org/2000/svg"
      fill="none"
      viewBox="0 0 24 24"
      aria-hidden="true"
    >
      <circle
        className="opacity-25"
        cx="12"
        cy="12"
        r="10"
        stroke="currentColor"
        strokeWidth="4"
      />
      <path
        className="opacity-75"
        fill="currentColor"
        d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
      />
    </svg>
  );
}

function swapLeadingIconWithSpinner(children: React.ReactNode): {
  nodes: React.ReactNode[];
  swapped: boolean;
} {
  let swapped = false;
  const nodes = React.Children.toArray(children).map((child) => {
    if (swapped) return child;
    if (isIconElement(child)) {
      swapped = true;
      return (
        <LoadingSpinner
          key={child.key ?? '__button-loading-spinner'}
          className={spinnerClassesFromIcon(child.props.className)}
        />
      );
    }
    if (React.isValidElement<{ children?: React.ReactNode }>(child) && child.type === React.Fragment) {
      const nested = swapLeadingIconWithSpinner(child.props.children);
      if (nested.swapped) {
        swapped = true;
        return <React.Fragment key={child.key}>{nested.nodes}</React.Fragment>;
      }
    }
    return child;
  });
  return { nodes, swapped };
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className,
      variant = 'primary',
      size = 'md',
      isLoading = false,
      fullWidth = false,
      disabled,
      children,
      ...props
    },
    ref
  ) => {
    const { isRtl } = useI18n();
    // Bewusst ohne `gap`: fast jede Aufrufstelle trägt den Abstand am Symbol (me-1.5 / ms-1.5),
    // ein gap würde ihn dort verdoppeln. Fehlt er, meldet es buttonSymbolAbstand.test.ts (#219).
    const baseStyles =
      'inline-flex items-center justify-center rounded-md font-medium transition-colors duration-150 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--zr-focus)] disabled:opacity-50 disabled:cursor-not-allowed';

    const variants = {
      primary: 'bg-primary-600 text-primary-contrast hover:bg-primary-700',
      secondary: 'border border-ink-strong bg-surface text-ink hover:bg-surface-sunken',
      success: 'bg-success-600 text-[var(--zr-success-contrast)] hover:bg-green-800',
      danger: 'bg-danger-600 text-[var(--zr-danger-contrast)] hover:bg-red-800',
      ghost: 'bg-transparent text-ink hover:bg-surface-sunken',
    };

    const sizes = {
      // Touch-Ziele >= 44px (WCAG 2.5.8 / DESIGN.md) in allen Groessen
      sm: 'min-h-[44px] px-3 py-2 text-sm',
      md: 'min-h-[44px] px-4 py-2 text-sm',
      lg: 'min-h-[48px] px-5 py-2.5 text-base',
      xl: 'min-h-[52px] px-6 py-3 text-lg',
    };

    const loadingContent = isLoading ? swapLeadingIconWithSpinner(children) : null;
    const renderNodes = (nodes: React.ReactNode) => (isRtl ? wrapBidiTextRuns(nodes) : nodes);

    return (
      <button
        ref={ref}
        className={cn(
          baseStyles,
          variants[variant],
          sizes[size],
          fullWidth && 'w-full',
          className
        )}
        disabled={disabled || isLoading}
        {...props}
      >
        {loadingContent ? (
          <>
            {!loadingContent.swapped && (
              <LoadingSpinner className="animate-spin -ms-1 me-2 h-4 w-4" />
            )}
            {renderNodes(loadingContent.nodes)}
          </>
        ) : (
          renderNodes(children)
        )}
      </button>
    );
  }
);

Button.displayName = 'Button';
