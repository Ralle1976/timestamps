import { describe, it, expect, beforeEach, vi } from 'vitest';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { ErrorBoundary } from '../common/ErrorBoundary';
import { clearBreadcrumbs, recordRouteTransition } from '../../utils/telemetry';

describe('ErrorBoundary', () => {
  beforeEach(() => {
    clearBreadcrumbs();
  });

  it('rendert Kinder normal ohne Fehler', () => {
    const html = renderToStaticMarkup(
      <ErrorBoundary>
        <div data-testid="healthy-child">Alles gut</div>
      </ErrorBoundary>
    );
    expect(html).toContain('data-testid="healthy-child"');
    expect(html).toContain('Alles gut');
  });

  it('liefert getDerivedStateFromError=true und sendet Crash an /telemetry/client-errors', async () => {
    expect(ErrorBoundary.getDerivedStateFromError()).toEqual({ hasError: true });

    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 202 });
    const origFetch = globalThis.fetch;
    globalThis.fetch = fetchMock as unknown as typeof fetch;

    try {
      recordRouteTransition('/planer');
      const onError = vi.fn();
      const boundary = new ErrorBoundary({
        children: React.createElement('div'),
        onError,
      });
      boundary.componentDidCatch(new Error('Render crash for bob@example.com'), {
        componentStack: '\n    in BrokenPanel',
      });

      await new Promise((r) => setTimeout(r, 0));

      expect(onError).toHaveBeenCalledTimes(1);
      expect(fetchMock).toHaveBeenCalledTimes(1);
      const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
      expect(url).toContain('/api/v1/telemetry/client-errors');
      expect(init.method).toBe('POST');
      const parsed = JSON.parse(String(init.body));
      expect(parsed.kind).toBe('react_error_boundary');
      expect(parsed.message).toContain('[email]');
      expect(parsed.message).not.toContain('bob@example.com');
      expect(parsed.breadcrumbs[0].target).toBe('/planer');

      // Fallback UI renders safely via state={hasError:true}
      boundary.state = { hasError: true };
      const fallbackHtml = renderToStaticMarkup(
        boundary.render() as React.ReactElement
      );
      expect(fallbackHtml).toContain('data-testid="error-boundary-fallback"');
      expect(fallbackHtml).toContain('Es ist ein unerwarteter Fehler aufgetreten');
    } finally {
      globalThis.fetch = origFetch;
    }
  });
});
