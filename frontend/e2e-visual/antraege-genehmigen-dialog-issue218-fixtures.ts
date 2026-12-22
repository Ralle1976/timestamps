/**
 * Mock-API für antraege-genehmigen-dialog-issue218.spec.ts (GitHub Issue #218).
 *
 * Teilt sich die Anträge-Antworten mit dem #127-Spec (ein Antrag mit Warnhinweisen,
 * ein unkritischer). Zwei Ergänzungen, ohne die der Fehler nicht entsteht bzw. nicht
 * zu prüfen ist:
 * - `/branding` antwortet mit dem Standarddesign (Glas-Studio, `saas_modern`). Erst
 *   seine Glas-Regel macht jede bg-surface-Fläche zum Bezugsrahmen für fixed-Nachfahren;
 *   der #127-Spec fährt „Werkbank Klar“ und sah den Fehler deshalb nie.
 * - Auf Wunsch wird die Antwort auf Genehmigen zurückgehalten, um den Ladezustand des
 *   Dialogs zu prüfen; danach geht die Antwort an den Mock des #127-Specs weiter.
 */
import { type Page } from '@playwright/test';
import { setupAntraegeMocks } from './antraege-approval-issue127-fixtures';

export async function setupAntraegeDialogMocks(page: Page) {
  const mocks = await setupAntraegeMocks(page);

  // Playwright ruft die zuletzt eingetragene Route zuerst; die des #127-Specs bleibt unangetastet.
  await page.route('**/api/v1/branding', (route) =>
    route.fulfill({ json: { theme_preset: 'buero_smaragd', ui_variant: 'saas_modern' } }),
  );

  let halten = false;
  let aufheben: (() => void) | null = null;
  let melden: (() => void) | null = null;
  const gehalten = new Promise<void>((aufloesen) => {
    melden = aufloesen;
  });

  await page.route('**/api/v1/antraege/*/approve', async (route) => {
    if (!halten) return route.fallback();
    halten = false;
    await new Promise<void>((freigeben) => {
      aufheben = freigeben;
      melden?.();
    });
    return route.fallback();
  });

  return {
    ...mocks,
    gehalten,
    halteAntwort: () => {
      halten = true;
    },
    gibAntwortFrei: () => aufheben?.(),
  };
}
