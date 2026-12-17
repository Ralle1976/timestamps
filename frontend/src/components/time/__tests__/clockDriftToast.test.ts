import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('react-hot-toast', () => ({ default: vi.fn() }));

import toast from 'react-hot-toast';

import { HINWEIS_TOASTER_ID, toastClockDriftWarnung } from '../clockDriftToast';

const WARNUNG =
  'Uhrzeit-Abweichung: Geräteuhr geht 5:00 min vor (Toleranz 2 min). Bitte Geräteuhr synchronisieren.';

describe('toastClockDriftWarnung', () => {
  beforeEach(() => {
    vi.mocked(toast).mockClear();
  });

  it('zeigt die Warnung aus der Stempel-Antwort unter dem Header als Hinweis-Toast (#37)', () => {
    toastClockDriftWarnung(WARNUNG);

    expect(toast).toHaveBeenCalledOnce();
    expect(toast).toHaveBeenCalledWith(WARNUNG, {
      id: 'clock-drift-warnung',
      icon: '⚠️',
      duration: 6_000,
      toasterId: HINWEIS_TOASTER_ID,
    });
  });

  it('zeigt nichts ohne Warnung (z. B. Stempel offline nur in der Outbox)', () => {
    toastClockDriftWarnung(null);
    toastClockDriftWarnung(undefined);
    toastClockDriftWarnung('');

    expect(toast).not.toHaveBeenCalled();
  });
});
