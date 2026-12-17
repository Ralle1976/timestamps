/**
 * KalenderPage: Startansicht je Rolle, Tages-Ansicht und der Umfangsfilter
 * der Team-Matrix (kolonne_id).
 */
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import type { AxiosResponse } from 'axios';
import type { UserRole } from '../../types';

const { auth } = vi.hoisted<{
  auth: { rolle: UserRole; isAdmin: boolean; isKolonnenfuehrer: boolean };
}>(() => ({
  auth: { rolle: 'admin', isAdmin: true, isKolonnenfuehrer: false },
}));

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAuth: () => ({
      user: { rolle: auth.rolle },
      isAdmin: auth.isAdmin,
      isKolonnenführer: auth.isKolonnenfuehrer,
    }),
  };
});

vi.mock('../../layouts', () => ({
  MainLayout: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

import { KalenderPage } from '../KalenderPage';
import { WochenKalender } from '../../components/kalender/WochenKalender';
import { MonatsRaster } from '../../components/kalender/MonatsRaster';
import { weeksIntersecting, monthsInRange, parseLocalDate } from '../../utils/kalender';
import { scopeKolonneId } from '../../components/kalender/scope';
import { getTeamMatrix } from '../../services/kalenderService';
import { apiClient } from '../../services/api';

const html = () => renderToStaticMarkup(<KalenderPage />);

/** Beschriftungen aller gedrueckten Segmente (aria-pressed="true"). */
function gedrueckteAnsichten(markup: string): string[] {
  const treffer: string[] = [];
  const regex = /<button[^>]*aria-pressed="true"[^>]*>(.*?)<\/button>/gs;
  let match = regex.exec(markup);
  while (match) {
    treffer.push(match[1].replace(/<[^>]*>/g, '').trim());
    match = regex.exec(markup);
  }
  return treffer;
}

describe('KalenderPage', () => {
  beforeEach(() => {
    auth.rolle = 'admin';
    auth.isAdmin = true;
    auth.isKolonnenfuehrer = false;
  });

  it('startet fuer die Verwaltung in der Team-Ansicht', () => {
    const markup = html();

    expect(gedrueckteAnsichten(markup)).toContain('Team-Matrix');
    expect(gedrueckteAnsichten(markup)).not.toContain('Woche');
  });

  it('startet fuer Mitarbeiter in der Wochenansicht', () => {
    auth.rolle = 'mitarbeiter';
    auth.isAdmin = false;
    const markup = html();

    expect(gedrueckteAnsichten(markup)).toContain('Woche');
    expect(gedrueckteAnsichten(markup)).not.toContain('Team-Matrix');
  });

  it('bietet die Tages-Ansicht an', () => {
    const markup = html();

    expect(markup).toContain('>Tag<');
    expect(markup).toContain('aria-label="Ansicht wählen"');
  });

  it('schickt die gewaehlte Kolonne als kolonne_id mit der Matrix-Anfrage', async () => {
    const getSpy = vi
      .spyOn(apiClient, 'get')
      .mockResolvedValue({ data: {} } as unknown as AxiosResponse);

    await getTeamMatrix(
      '2026-12-01',
      '2026-12-31',
      scopeKolonneId({ art: 'kolonne', kolonneId: 'kolonne-1' })
    );

    expect(getSpy).toHaveBeenCalledWith('/kalender/matrix', {
      params: {
        von_datum: '2026-12-01',
        bis_datum: '2026-12-31',
        kolonne_id: 'kolonne-1',
      },
    });

    getSpy.mockRestore();
  });

  it('fragt ohne Kolonne ohne Filter ab', async () => {
    const getSpy = vi
      .spyOn(apiClient, 'get')
      .mockResolvedValue({ data: {} } as unknown as AxiosResponse);

    await getTeamMatrix('2026-12-01', '2026-12-31', scopeKolonneId({ art: 'alle' }));

    expect(getSpy).toHaveBeenCalledWith('/kalender/matrix', {
      params: {
        von_datum: '2026-12-01',
        bis_datum: '2026-12-31',
        kolonne_id: undefined,
      },
    });

    getSpy.mockRestore();
  });

  it('rendert eindeutige storageKeys pro Woche und mobile Fallbacks fuer WochenKalender & MonatsRaster (#70)', () => {
    const wochen = weeksIntersecting(parseLocalDate('2026-12-01'), parseLocalDate('2026-12-14'));
    expect(wochen.length).toBeGreaterThanOrEqual(2);

    const w1 = renderToStaticMarkup(
      <WochenKalender
        tage={wochen[0]}
        entriesByDay={{}}
        von="2026-12-01"
        bis="2026-12-14"
        storageKey="kalender-wochenkalender-2026-11-30"
        isPrimary
      />,
    );
    const w2 = renderToStaticMarkup(
      <WochenKalender
        tage={wochen[1]}
        entriesByDay={{}}
        von="2026-12-01"
        bis="2026-12-14"
        storageKey="kalender-wochenkalender-2026-12-07"
        isPrimary={false}
      />,
    );

    expect(w1).toContain('data-testid="canvas-kalender-wochenkalender-2026-11-30"');
    expect(w1).toContain('data-testid="wochenkalender-mobil-2026-11-30"');
    expect(w2).toContain('data-testid="canvas-kalender-wochenkalender-2026-12-07"');
    expect(w2).toContain('data-testid="wochenkalender-mobil-2026-12-07"');

    const monate = monthsInRange(parseLocalDate('2026-12-01'), parseLocalDate('2026-12-14'));
    const mr = renderToStaticMarkup(
      <MonatsRaster monate={monate} entriesByDay={{}} von="2026-12-01" bis="2026-12-14" />,
    );
    expect(mr).toContain('data-testid="monatsraster-mobil-2026-11"');
  });
});
