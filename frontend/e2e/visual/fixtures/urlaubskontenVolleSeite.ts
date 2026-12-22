/**
 * One full page of accounts for the admin list of /urlaubskonto: 20 rows, the
 * page size, plus one more so the paging bar shows its select and buttons.
 * The list route pages on the server: it answers with the requested slice and
 * the total in X-Total-Count. The search (q) matches name or personal number
 * as on the server; every year is answered with the same stand.
 */
import type { Page } from '@playwright/test';
import { API, KONTO, STAND } from '../ms12.mock';

export const ZEILEN_PRO_SEITE = 20;

/** Mocks the list route; returns the name in the last row of the first page. */
export async function mitVollerKontenSeite(page: Page): Promise<string> {
  const konten = Array.from({ length: ZEILEN_PRO_SEITE + 1 }, (_, i) => ({
    konto: {
      ...KONTO,
      id: `seite-${i}`,
      user_id: `seite-${i}`,
      mitarbeiter_name: `Person ${String(i + 1).padStart(2, '0')}`,
      personalnummer: String(200 + i),
    },
    stand: STAND,
  }));
  await page.route(`**${API}/urlaubskonten?*`, (route) => {
    const url = new URL(route.request().url());
    const offset = Number(url.searchParams.get('offset') ?? 0);
    const limit = Number(url.searchParams.get('limit') ?? ZEILEN_PRO_SEITE);
    const q = (url.searchParams.get('q') ?? '').toLowerCase();
    const treffer = konten.filter(
      ({ konto }) =>
        konto.mitarbeiter_name.toLowerCase().includes(q) || konto.personalnummer.includes(q)
    );
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      // The API is cross-origin: the browser hands out X-Total-Count only when exposed.
      headers: { 'x-total-count': String(treffer.length), 'access-control-expose-headers': 'X-Total-Count' },
      body: JSON.stringify(treffer.slice(offset, offset + limit)),
    });
  });
  return konten[ZEILEN_PRO_SEITE - 1].konto.mitarbeiter_name;
}
