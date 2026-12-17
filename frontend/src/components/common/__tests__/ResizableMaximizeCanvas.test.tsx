import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { ResizableMaximizeCanvas } from '../ResizableMaximizeCanvas';
import {
  canvasStorageItemKey,
  clampCanvasHeight,
  matchesFullscreenQuery,
  readStoredCanvasHeight,
  resolvePopoutUrl,
  writeStoredCanvasHeight,
} from '../resizableCanvasUtils';

function installMockWindow(initialStorage: Record<string, string> = {}, search = '') {
  const store = new Map(Object.entries(initialStorage));
  vi.stubGlobal('window', {
    localStorage: {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => {
        store.set(k, v);
      },
      removeItem: (k: string) => {
        store.delete(k);
      },
    },
    location: {
      href: `http://localhost/planer${search}`,
      search,
    },
  });
  return store;
}

describe('ResizableMaximizeCanvas', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('klemmt Hoehenwerte sauber und persistiert je storageKey in localStorage', () => {
    const store = installMockWindow();
    expect(clampCanvasHeight(120)).toBe(280);
    expect(clampCanvasHeight(2500)).toBe(1400);
    expect(clampCanvasHeight(Number.NaN)).toBe(280);

    writeStoredCanvasHeight('planer-workbench', 645.4);
    expect(store.get(canvasStorageItemKey('planer-workbench'))).toBe('645');
    expect(readStoredCanvasHeight('planer-workbench')).toBe(645);

    writeStoredCanvasHeight('planer-workbench', null);
    expect(readStoredCanvasHeight('planer-workbench')).toBeNull();
  });

  it('wertet ?fullscreen=1 mit canvas-Parameter und isPrimary korrekt aus', () => {
    expect(matchesFullscreenQuery('?fullscreen=1&canvas=schichtplan-grid', 'schichtplan-grid', false)).toBe(true);
    expect(matchesFullscreenQuery('?fullscreen=1&canvas=schichtplan-grid', 'andere-tafel', true)).toBe(false);
    expect(matchesFullscreenQuery('?fullscreen=1', 'planer-workbench', true)).toBe(true);
    expect(matchesFullscreenQuery('?fullscreen=1', 'nebensache', false)).toBe(false);
    expect(resolvePopoutUrl('planer-workbench', 'http://localhost/planer?tag=1')).toBe(
      '/planer?tag=1&fullscreen=1&canvas=planer-workbench',
    );
  });

  it('rendert Kopfzeile, Resize-Anfasser, Auto-Hoehe und Popout im Standard-Modus', () => {
    installMockWindow({ [canvasStorageItemKey('test-grid')]: '580' });
    const html = renderToStaticMarkup(
      <ResizableMaximizeCanvas storageKey="test-grid" title="Planer-Tafel" subtitle="KW 51">
        <div>Inhalt</div>
      </ResizableMaximizeCanvas>,
    );

    expect(html).toContain('Planer-Tafel');
    expect(html).toContain('KW 51');
    expect(html).toContain('data-testid="canvas-test-grid"');
    expect(html).toContain('data-maximized="false"');
    expect(html).toContain('data-testid="canvas-maximize-test-grid"');
    expect(html).toContain('data-testid="canvas-auto-height-test-grid"');
    expect(html).toContain('data-testid="canvas-popout-test-grid"');
    expect(html).toContain('data-testid="canvas-resize-handle-test-grid"');
    expect(html).toContain('--zr-canvas-h:580px');
    expect(html).toContain('lg:h-[var(--zr-canvas-h)]');
    expect(html).not.toContain('opacity-75');
    expect(html).toContain('text-ink">580 px<');
    expect(html).toContain('text-ink">Ziehen<');
  });

  it('oeffnet bei passendem ?fullscreen=1 direkt als Vollbild-Dialog (fixed inset-3 z-40)', () => {
    installMockWindow({}, '?fullscreen=1&canvas=test-grid');
    const html = renderToStaticMarkup(
      <ResizableMaximizeCanvas storageKey="test-grid" title="Planer-Tafel">
        <div>Vollbild-Inhalt</div>
      </ResizableMaximizeCanvas>,
    );

    expect(html).toContain('data-maximized="true"');
    expect(html).toContain('role="dialog"');
    expect(html).toContain('fixed inset-3 z-40');
    expect(html).toContain('data-testid="canvas-close-test-grid"');
    expect(html).toContain('Zurück');
    expect(html).toContain('min-h-[44px] min-w-[44px]');
    expect(html).not.toContain('data-testid="canvas-resize-handle-test-grid"');
  });
});
