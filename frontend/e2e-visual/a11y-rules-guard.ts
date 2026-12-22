/**
 * Zero-dependency Playwright WCAG rule guard covering the #138 axe rules:
 * - label (visible inputs must have an accessible name)
 * - select-name (visible selects must have an accessible name)
 * - aria-prohibited-attr (no aria-label/aria-labelledby on role-less generic elements)
 * - definition-list (valid <dl> direct children and wrapper <div> children)
 * - scrollable-region-focusable (overflowing scroll containers must be keyboard focusable)
 */
import type { Page } from '@playwright/test';

export async function a11yRuleVerstoesse(page: Page, rootSelector = 'main'): Promise<string[]> {
  return page.evaluate((sel) => {
    const root = document.querySelector(sel) ?? document.body;
    const issues: string[] = [];

    const isVisible = (el: Element): boolean => {
      const style = window.getComputedStyle(el);
      if (style.display === 'none' || style.visibility === 'hidden') return false;
      const rect = el.getBoundingClientRect();
      return rect.width > 0 && rect.height > 0;
    };

    const hasAccessibleName = (el: HTMLElement): boolean => {
      const ariaLabel = el.getAttribute('aria-label')?.trim();
      if (ariaLabel) return true;
      const labelledBy = el.getAttribute('aria-labelledby')?.trim();
      if (labelledBy) {
        const refOk = labelledBy
          .split(/\s+/)
          .some((id) => Boolean(document.getElementById(id)?.textContent?.trim()));
        if (refOk) return true;
      }
      if (el.getAttribute('title')?.trim()) return true;
      if (el.id) {
        const explicitLabel = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
        if (explicitLabel?.textContent?.trim()) return true;
      }
      const wrappingLabel = el.closest('label');
      if (wrappingLabel?.textContent?.trim()) return true;
      return false;
    };

    // 1. label / select-name
    root.querySelectorAll('input, select').forEach((node) => {
      const el = node as HTMLInputElement | HTMLSelectElement;
      if (el.tagName === 'INPUT') {
        const t = (el as HTMLInputElement).type.toLowerCase();
        if (['hidden', 'submit', 'button', 'reset', 'image'].includes(t)) return;
      }
      if (!isVisible(el)) return;
      if (!hasAccessibleName(el)) {
        const rule = el.tagName === 'SELECT' ? 'select-name' : 'label';
        issues.push(`${rule}: <${el.tagName.toLowerCase()}${el.id ? `#${el.id}` : ''}>`);
      }
    });

    // 2. aria-prohibited-attr on generic role-less elements
    const genericTags = new Set(['DIV', 'SPAN', 'P', 'B', 'I', 'EM', 'STRONG', 'SMALL', 'MARK']);
    root.querySelectorAll('[aria-label], [aria-labelledby]').forEach((el) => {
      if (!isVisible(el)) return;
      if (genericTags.has(el.tagName) && !el.getAttribute('role')) {
        issues.push(
          `aria-prohibited-attr: <${el.tagName.toLowerCase()} class="${(el.getAttribute('class') || '').slice(0, 40)}">`,
        );
      }
    });

    // 3. definition-list structure
    const allowedDlGroup = new Set(['DT', 'DD', 'SCRIPT', 'TEMPLATE']);
    root.querySelectorAll('dl').forEach((dl) => {
      if (!isVisible(dl)) return;
      Array.from(dl.children).forEach((child) => {
        if (child.tagName === 'DIV') {
          Array.from(child.children).forEach((grand) => {
            if (!allowedDlGroup.has(grand.tagName)) {
              issues.push(`definition-list: <${grand.tagName.toLowerCase()}> inside <dl><div>`);
            }
          });
        } else if (!allowedDlGroup.has(child.tagName)) {
          issues.push(`definition-list: <${child.tagName.toLowerCase()}> inside <dl>`);
        }
      });
    });

    // 4. scrollable-region-focusable
    root.querySelectorAll('*').forEach((el) => {
      if (!isVisible(el)) return;
      const htmlEl = el as HTMLElement;
      const style = window.getComputedStyle(htmlEl);
      const overflowsX =
        (style.overflowX === 'auto' || style.overflowX === 'scroll') &&
        htmlEl.scrollWidth > htmlEl.clientWidth + 1;
      const overflowsY =
        (style.overflowY === 'auto' || style.overflowY === 'scroll') &&
        htmlEl.scrollHeight > htmlEl.clientHeight + 1;
      if (!overflowsX && !overflowsY) return;
      if (htmlEl.tabIndex >= 0) return;
      const hasFocusable = htmlEl.querySelector(
        'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      );
      if (!hasFocusable) {
        issues.push(
          `scrollable-region-focusable: <${htmlEl.tagName.toLowerCase()}${htmlEl.dataset.testid ? `[data-testid=${htmlEl.dataset.testid}]` : ''}>`,
        );
      }
    });

    return issues;
  }, rootSelector);
}

/**
 * WCAG 2.2 SC 2.5.8 (AA) target-size guard (#294):
 * Every visible, enabled interactive control inside rootSelector must be >= 24x24 CSS px
 * (skip-links with .sr-only that expand on focus are excluded).
 */
export async function targetSizeVerstoesse(
  page: Page,
  rootSelector = 'main',
  minSize = 24,
): Promise<Array<{ target: string; width: number; height: number }>> {
  return page.evaluate(
    ({ sel, min }) => {
      const root = document.querySelector(sel) ?? document.body;
      const small: Array<{ target: string; width: number; height: number }> = [];
      const selector = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled])';
      root.querySelectorAll(selector).forEach((node) => {
        const el = node as HTMLElement;
        if (el.classList.contains('sr-only')) return;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.pointerEvents === 'none') {
          return;
        }
        const rect = el.getBoundingClientRect();
        if (rect.width === 0 && rect.height === 0) return;
        if (rect.width < min || rect.height < min) {
          const idPart = el.id ? `#${el.id}` : '';
          const textPart = (el.textContent || el.getAttribute('aria-label') || el.getAttribute('value') || '')
            .replace(/\s+/g, ' ')
            .trim()
            .slice(0, 40);
          small.push({
            target: `${el.tagName.toLowerCase()}${idPart} ${textPart}`.trim(),
            width: Math.round(rect.width),
            height: Math.round(rect.height),
          });
        }
      });
      return small;
    },
    { sel: rootSelector, min: minSize },
  );
}
