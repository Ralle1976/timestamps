/**
 * ErrorBanner Component
 * Nutzt das zentrale InlineAlert-Primitive (3px Schichtkante, Icon + Text,
 * optionaler Retry-Button >= 44px).
 */

import React from 'react';
import { InlineAlert } from './InlineAlert';

interface ErrorBannerProps {
  /** Fehlermeldung; null/'' blendet die Anzeige aus. */
  message: string | null | undefined;
  onRetry?: () => void;
  retryLabel?: string;
  className?: string;
}

export const ErrorBanner: React.FC<ErrorBannerProps> = ({
  message,
  onRetry,
  retryLabel = 'Erneut versuchen',
  className = '',
}) => {
  if (!message) return null;

  return (
    <InlineAlert
      variant="danger"
      actionLabel={onRetry ? retryLabel : undefined}
      onAction={onRetry}
      className={className}
    >
      {message}
    </InlineAlert>
  );
};
