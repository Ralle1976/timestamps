/**
 * Pruefung vor dem Export: Der Hinweis steht als Toast neben dem Download,
 * sofern der Zeitraum nicht bestaetigt ist; blockiert wird nie.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fetchBmfAktualitaet, type BmfAktualitaetZeitraum } from '../../../services/bmfService';
import { warneBmfVorExport } from '../bmfVorExport';

vi.mock('react-hot-toast', () => ({
  default: Object.assign(vi.fn(), { success: vi.fn(), error: vi.fn() }),
}));

vi.mock('../../../services/bmfService', () => ({
  fetchBmfAktualitaet: vi.fn(),
}));

import toast from 'react-hot-toast';

const GEWAHR =
  'Hinweis: Aktualität der BMF-Auslandspauschalen prüfen — Standard ohne Gewähr - Jahr 2026.';

function antwort(ueberschreibung: Partial<BmfAktualitaetZeitraum> = {}): BmfAktualitaetZeitraum {
  return {
    status: 'standard',
    bezugsdatum: '2026-11-30',
    bezugsjahr: 2026,
    bestaetigt: false,
    geladen: false,
    veraltet: true,
    warnung: GEWAHR,
    hinweis: '',
    stand_jahr: 2026,
    bmf_schreiben_datum: '2026-01-01',
    stand_datum: '2026-01-01',
    gueltig_ab: '2026-01-01',
    quelle_url: null,
    quelle_hinweis: null,
    quelle_typ: 'fixture',
    kennung: 'bmf-standard-2026',
    pruefsumme: 'abc',
    bestaetigt_am: null,
    bestaetigt_von: null,
    jahre: [],
    abschnitte: [],
    fallback: false,
    ...ueberschreibung,
  };
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe('warneBmfVorExport', () => {
  it('prueft genau den Zeitraum des Exports', async () => {
    vi.mocked(fetchBmfAktualitaet).mockResolvedValue(antwort({ status: 'bestaetigt', warnung: '' }));

    await warneBmfVorExport('2026-11-01', '2026-11-30');

    expect(fetchBmfAktualitaet).toHaveBeenCalledWith({ von_datum: '2026-11-01', bis_datum: '2026-11-30' });
  });

  it('schweigt bei bestaetigtem Zeitraum', async () => {
    vi.mocked(fetchBmfAktualitaet).mockResolvedValue(antwort({ status: 'bestaetigt', warnung: '' }));

    await warneBmfVorExport('2026-11-01', '2026-11-30');

    expect(toast).not.toHaveBeenCalled();
  });

  it('zeigt die Warnung des Servers mit fester Toast-Id', async () => {
    vi.mocked(fetchBmfAktualitaet).mockResolvedValue(antwort());

    await warneBmfVorExport('2026-11-01', '2026-11-30');

    expect(toast).toHaveBeenCalledTimes(1);
    expect(toast).toHaveBeenCalledWith(GEWAHR, expect.objectContaining({ id: 'bmf-vor-export' }));
  });

  it('zeigt die ISO-Daten der Serverwarnung wie das Banner im deutschen Format', async () => {
    vi.mocked(fetchBmfAktualitaet).mockResolvedValue(
      antwort({
        warnung:
          'Hinweis: Aktualität der BMF-Auslandspauschalen prüfen — Standard ohne Gewähr - Jahr 2026: ' +
          'es gilt der mitgelieferte Standard (Stand 2025-12-05, gültig ab 2026-01-01), noch nicht bestätigt.',
      })
    );

    await warneBmfVorExport('2026-11-01', '2026-11-30');

    expect(toast).toHaveBeenCalledWith(
      'Hinweis: Aktualität der BMF-Auslandspauschalen prüfen — Standard ohne Gewähr - Jahr 2026: ' +
        'es gilt der mitgelieferte Standard (Stand 05.12.2025, gültig ab 01.01.2026), noch nicht bestätigt.',
      expect.objectContaining({ id: 'bmf-vor-export' })
    );
  });

  it('warnt auch ohne Tabellenstand und bei unlesbarer Registry', async () => {
    vi.mocked(fetchBmfAktualitaet)
      .mockResolvedValueOnce(antwort({ status: 'fehlt', warnung: 'Achtung: keine Pauschalen geladen.' }))
      .mockResolvedValueOnce(antwort({ fallback: true, warnung: 'Registry nicht lesbar.' }));

    await warneBmfVorExport('2027-01-01', '2027-01-31');
    await warneBmfVorExport('2027-01-01', '2027-01-31');

    expect(toast).toHaveBeenNthCalledWith(1, 'Achtung: keine Pauschalen geladen.', expect.any(Object));
    expect(toast).toHaveBeenNthCalledWith(2, 'Registry nicht lesbar.', expect.any(Object));
  });

  it('bricht bei nicht pruefbarer Aktualitaet den Export nicht ab', async () => {
    vi.mocked(fetchBmfAktualitaet).mockRejectedValue(new Error('Network Error'));

    await expect(warneBmfVorExport('2026-11-01', '2026-11-30')).resolves.toBeUndefined();

    expect(toast).toHaveBeenCalledWith(
      'Aktualität der BMF-Auslandspauschalen konnte nicht geprüft werden — Standard ohne Gewähr.',
      expect.objectContaining({ id: 'bmf-vor-export' })
    );
  });
});
