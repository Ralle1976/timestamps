/**
 * InfoTooltip Component
 * Barrierefreier, kompakter Info-Hinweis (Hover, Fokus & Touch-Tap)
 * im Crisp-Light-Industrial-Stil (DESIGN.md).
 */

import React, { useEffect, useId, useRef, useState } from 'react';
import { HelpCircle } from 'lucide-react';
import { cn } from '../../utils';

export interface InfoTooltipProps {
  /** Kurzer Titel im Tooltip-Header (optional) */
  title?: string;
  /** Erklärender Text in klarer Alltagssprache */
  text: string;
  /** Barrierefreies Label für Screenreader */
  ariaLabel?: string;
  /** Ausrichtung des Popovers */
  align?: 'left' | 'center' | 'right';
  className?: string;
}

export const InfoTooltip: React.FC<InfoTooltipProps> = ({
  title,
  text,
  ariaLabel,
  align = 'center',
  className,
}) => {
  const [open, setOpen] = useState(false);
  const tooltipId = useId();
  const containerRef = useRef<HTMLSpanElement>(null);
  const pointerDownRef = useRef(false);

  useEffect(() => {
    if (!open) return;
    const handleOutside = (event: MouseEvent | TouchEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('touchstart', handleOutside);
    document.addEventListener('keydown', handleKey);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('touchstart', handleOutside);
      document.removeEventListener('keydown', handleKey);
    };
  }, [open]);

  const alignClasses =
    align === 'left'
      ? 'left-0'
      : align === 'right'
        ? 'right-0'
        : 'left-1/2 -translate-x-1/2';

  return (
    <span
      ref={containerRef}
      className={cn('relative inline-flex items-center align-middle', className)}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        aria-label={ariaLabel ?? (title ? `Info: ${title}` : 'Weitere Informationen')}
        aria-expanded={open}
        aria-describedby={open ? tooltipId : undefined}
        onPointerDown={() => {
          pointerDownRef.current = true;
        }}
        onClick={(e) => {
          e.stopPropagation();
          pointerDownRef.current = false;
          setOpen((prev) => !prev);
        }}
        onFocus={() => {
          if (pointerDownRef.current) {
            pointerDownRef.current = false;
            return;
          }
          setOpen(true);
        }}
        onBlur={() => {
          pointerDownRef.current = false;
          setOpen(false);
        }}
        className="inline-flex h-11 w-11 items-center justify-center rounded-md text-ink-muted transition-colors duration-150 hover:bg-surface-sunken hover:text-primary-ink"
      >
        <HelpCircle className="h-4 w-4" aria-hidden="true" />
      </button>

      {open && (
        <span
          id={tooltipId}
          role="tooltip"
          className={cn(
            'absolute top-full z-50 mt-1.5 w-64 rounded-md border border-ink-border bg-surface p-3 text-start text-xs leading-relaxed text-ink shadow-sm sm:w-72',
            alignClasses
          )}
        >
          {title && (
            <span className="mb-1 block font-semibold text-ink">{title}</span>
          )}
          <span>{text}</span>
        </span>
      )}
    </span>
  );
};
