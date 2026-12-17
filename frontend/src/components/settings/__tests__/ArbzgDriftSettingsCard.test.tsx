import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { ArbzgDriftSettingsCard } from '../ArbzgDriftSettingsCard';
import { ladeArbzgEinstellungen, speichereArbzgEinstellungen } from '../arbzgSettingsLogic';

describe('ArbzgDriftSettingsCard & Zeitquelle-Reset-Schutz (#50)', () => {
  it('sperrt das Formular initial waehrend des Ladens', () => {
    const html = renderToStaticMarkup(<ArbzgDriftSettingsCard />);
    expect(html).toContain('Arbeitszeit-Auswertung');
    expect(html).toContain('disabled=""');
    expect(html).toContain('Lade…');
  });

  it('merkt fehlgeschlagenes GET /settings/zeitquelle und sendet beim Speichern keinen Zeitquelle-PUT mit Defaults', async () => {
    const loadStand = await ladeArbzgEinstellungen({
      loadArbzg: async () => ({ arbzg_zeitzone: 'Europe/Berlin' }),
      loadDrift: async () => ({ clock_drift_warn_sec: 120, clock_drift_block_sec: 600 }),
      loadQuelle: async () => {
        throw new Error('500 Internal Server Error');
      },
    });

    expect(loadStand.arbzgLoaded).toBe(true);
    expect(loadStand.driftLoaded).toBe(true);
    expect(loadStand.zeitquelleLoaded).toBe(false);
    expect(loadStand.zeitquelleLoadError).toContain('500');

    const saveArbzg = vi.fn().mockResolvedValue({ arbzg_zeitzone: 'Europe/Vienna' });
    const saveDrift = vi
      .fn()
      .mockResolvedValue({ clock_drift_warn_sec: 120, clock_drift_block_sec: 600 });
    const saveQuelle = vi.fn();

    const saveRes = await speichereArbzgEinstellungen(
      {
        arbzgLoaded: loadStand.arbzgLoaded,
        driftLoaded: loadStand.driftLoaded,
        zeitquelleLoaded: loadStand.zeitquelleLoaded,
        tzInput: 'Europe/Vienna',
        warnMin: loadStand.warnMin,
        blockMin: loadStand.blockMin,
        zeitquelleModus: 'system_ntp',
        zeitserverHosts: 'ptbtime1.ptb.de, ptbtime2.ptb.de, de.pool.ntp.org',
        istGueltigeZeitzone: () => true,
      },
      { saveArbzg, saveDrift, saveQuelle }
    );

    expect(saveRes.ok).toBe(true);
    expect(saveRes.toastText).toContain('Zeitquelle unverändert');
    expect(saveArbzg).toHaveBeenCalledWith({ arbzg_zeitzone: 'Europe/Vienna' });
    expect(saveDrift).toHaveBeenCalledTimes(1);
    expect(saveQuelle).not.toHaveBeenCalled();
  });

  it('lehnt leeres Zeitserver-Feld ab statt still Defaults zu speichern', async () => {
    const saveQuelle = vi.fn();
    const res = await speichereArbzgEinstellungen(
      {
        arbzgLoaded: true,
        driftLoaded: true,
        zeitquelleLoaded: true,
        tzInput: 'Europe/Berlin',
        warnMin: '2',
        blockMin: '10',
        zeitquelleModus: 'ntp_abgleich',
        zeitserverHosts: '   ',
        istGueltigeZeitzone: () => true,
      },
      { saveArbzg: vi.fn(), saveDrift: vi.fn(), saveQuelle }
    );

    expect(res.ok).toBe(false);
    expect(res.error).toContain('NTP-Zeitserver');
    expect(saveQuelle).not.toHaveBeenCalled();
  });

  it('meldet genau den fehlgeschlagenen Teilbereich bei Teilfehler', async () => {
    const res = await speichereArbzgEinstellungen(
      {
        arbzgLoaded: true,
        driftLoaded: true,
        zeitquelleLoaded: true,
        tzInput: 'Europe/Berlin',
        warnMin: '2',
        blockMin: '10',
        zeitquelleModus: 'ntp_abgleich',
        zeitserverHosts: 'ptbtime1.ptb.de',
        istGueltigeZeitzone: () => true,
      },
      {
        saveArbzg: vi.fn().mockResolvedValue({ arbzg_zeitzone: 'Europe/Berlin' }),
        saveDrift: vi.fn().mockResolvedValue({ clock_drift_warn_sec: 120, clock_drift_block_sec: 600 }),
        saveQuelle: vi.fn().mockRejectedValue(new Error('422 Validation failed')),
      }
    );

    expect(res.ok).toBe(false);
    expect(res.error).toContain('Zeitquelle:');
    expect(res.error).toContain('422 Validation failed');
  });
});
