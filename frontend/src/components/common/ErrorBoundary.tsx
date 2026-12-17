/**
 * Global React ErrorBoundary
 * Fängt Render-Fehler der Anwendung, meldet sie PII-bereinigt an
 * /api/v1/telemetry/client-errors und zeigt eine sichere Wiederherstellung.
 */

import React from 'react';
import { InlineAlert } from './InlineAlert';
import { Button } from './Button';
import { reportClientError } from '../../utils/telemetry';

export interface ErrorBoundaryProps {
  children: React.ReactNode;
  fallback?: React.ReactNode;
  onReset?: () => void;
  onError?: (error: Error, errorInfo: React.ErrorInfo) => void;
}

interface ErrorBoundaryState {
  hasError: boolean;
}

export class ErrorBoundary extends React.Component<
  ErrorBoundaryProps,
  ErrorBoundaryState
> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  componentDidCatch(error: Error, errorInfo: React.ErrorInfo): void {
    void reportClientError({
      kind: 'react_error_boundary',
      name: error.name || 'RenderError',
      message: error.message || 'Unerwarteter Darstellungsfehler',
      stack: error.stack,
      component_stack: errorInfo.componentStack ?? undefined,
    });
    this.props.onError?.(error, errorInfo);
  }

  private handleReset = (): void => {
    this.setState({ hasError: false });
    this.props.onReset?.();
  };

  private handleReload = (): void => {
    if (typeof window !== 'undefined') {
      window.location.reload();
    }
  };

  private handleHome = (): void => {
    if (typeof window !== 'undefined') {
      window.location.assign('/');
    }
  };

  render(): React.ReactNode {
    if (!this.state.hasError) {
      return this.props.children;
    }

    if (this.props.fallback) {
      return this.props.fallback;
    }

    return (
      <div
        data-testid="error-boundary-fallback"
        className="flex min-h-screen items-center justify-center bg-surface p-6 text-ink"
      >
        <div className="w-full max-w-lg space-y-4 rounded-xl border border-ink-border bg-surface-raised p-6 shadow-sm">
          <InlineAlert variant="danger" title="Es ist ein unerwarteter Fehler aufgetreten">
            Die Ansicht konnte nicht vollständig geladen werden. Ihre gespeicherten
            Daten sind davon unberührt.
          </InlineAlert>
          <div className="flex flex-wrap gap-3">
            <Button
              type="button"
              variant="primary"
              data-testid="error-boundary-retry"
              onClick={this.handleReset}
            >
              Erneut versuchen
            </Button>
            <Button
              type="button"
              variant="secondary"
              data-testid="error-boundary-reload"
              onClick={this.handleReload}
            >
              Seite neu laden
            </Button>
            <Button
              type="button"
              variant="ghost"
              data-testid="error-boundary-home"
              onClick={this.handleHome}
            >
              Zur Startseite
            </Button>
          </div>
        </div>
      </div>
    );
  }
}
