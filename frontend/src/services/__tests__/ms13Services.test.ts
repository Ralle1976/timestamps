/**
 * MS-13-Services: Pfade, Parameter und Payloads der vier neuen Service-Module.
 * Der HTTP-Client ist gemockt; getestet wird, was die Oberflaeche tatsaechlich
 * abschickt (die Vertragspfade stehen in docs/features/ms13-design.md).
 */
import { beforeEach, describe, expect, it, vi } from 'vitest';

const { apiClient, terminalClient, axiosMock } = vi.hoisted(() => {
  const client = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
    patch: vi.fn(),
  };
  const terminal = { get: vi.fn(), post: vi.fn(), delete: vi.fn() };
  return {
    apiClient: client,
    terminalClient: terminal,
    axiosMock: { create: vi.fn(() => terminal) },
  };
});

vi.mock('../api', () => ({ apiClient }));
vi.mock('axios', () => ({ default: axiosMock, isAxiosError: () => false }));

import {
  createStundenzettel,
  downloadKundennachweis,
  fetchStundenzettel,
  setStundenzettelPositionen,
  submitStundenzettel,
} from '../stundenzettelService';
import {
  kioskAuftraege,
  kioskSessionOeffnen,
  kioskStempeln,
  setKioskPin,
} from '../kioskService';
import { previewPausenAutomatik, savePausenAutomatik } from '../pausenAutomatikService';
import { fetchHinweise, quittiereHinweis, saveHinweisRegeln } from '../hinweisService';

beforeEach(() => {
  vi.clearAllMocks();
});

describe('stundenzettelService', () => {
  it('laedt die Wochen des Jahres mit optionalem Mitarbeiter', async () => {
    apiClient.get.mockResolvedValue({ data: [] });
    await fetchStundenzettel(2026, 'user-1');
    expect(apiClient.get).toHaveBeenCalledWith('/stundenzettel/', {
      params: { jahr: 2026, user_id: 'user-1' },
    });
  });

  it('legt eine Woche an und gibt Positionen als Matrix ab', async () => {
    apiClient.post.mockResolvedValue({ data: { id: 'b1' } });
    await createStundenzettel({ kw_start: '2026-12-07' });
    expect(apiClient.post).toHaveBeenCalledWith('/stundenzettel/', { kw_start: '2026-12-07' });

    apiClient.put.mockResolvedValue({ data: { id: 'b1' } });
    await setStundenzettelPositionen('b1', {
      positionen: [{ auftrag_id: 'a1', wochentag: 0, stunden: '7.50' }],
    });
    expect(apiClient.put).toHaveBeenCalledWith('/stundenzettel/b1/positionen', {
      positionen: [{ auftrag_id: 'a1', wochentag: 0, stunden: '7.50' }],
    });
  });

  it('gibt ab und laedt den Nachweis als Blob', async () => {
    apiClient.post.mockResolvedValue({ data: { id: 'b1' } });
    await submitStundenzettel('b1', { notiz: 'vollständig' });
    expect(apiClient.post).toHaveBeenCalledWith('/stundenzettel/b1/abgeben', {
      notiz: 'vollständig',
    });

    const blob = new Blob(['pdf']);
    apiClient.get.mockResolvedValue({ data: blob });
    await downloadKundennachweis('a1', '2026-11-30', '2026-12-06');
    expect(apiClient.get).toHaveBeenCalledWith('/stundenzettel/kundennachweis', {
      params: { auftrag_id: 'a1', von: '2026-11-30', bis: '2026-12-06' },
      responseType: 'blob',
    });
  });
});

describe('kioskService', () => {
  // Das Terminal spricht absolut (eigener Client ohne baseURL).
  const KIOSK_BASIS = `${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}/api/v1/kiosk`;

  it('meldet am Terminal ohne Bearer an', async () => {
    terminalClient.post.mockResolvedValue({ data: { token: 't', expires_in: 300 } });
    await kioskSessionOeffnen({ tenant_id: 'tenant-1', pin: '2580' });
    expect(terminalClient.post).toHaveBeenCalledWith(`${KIOSK_BASIS}/session`, {
      tenant_id: 'tenant-1',
      pin: '2580',
    });
  });

  it('setzt das Kiosk-Token nur am Kiosk-Client', async () => {
    terminalClient.get.mockResolvedValue({ data: [] });
    await kioskAuftraege('kiosk-token');
    expect(terminalClient.get).toHaveBeenCalledWith(`${KIOSK_BASIS}/auftraege`, {
      headers: { Authorization: 'Bearer kiosk-token' },
    });

    terminalClient.post.mockResolvedValue({ data: { id: 'e1' } });
    await kioskStempeln('kiosk-token', { typ: 'kommen', auftrag_id: 'a1' });
    expect(terminalClient.post).toHaveBeenCalledWith(
      `${KIOSK_BASIS}/stempeln`,
      { typ: 'kommen', auftrag_id: 'a1' },
      { headers: { Authorization: 'Bearer kiosk-token' } },
    );
  });

  it('verwaltet PINs ueber den angemeldeten Client', async () => {
    apiClient.put.mockResolvedValue({ data: null });
    await setKioskPin('m1', { pin: '2580' });
    expect(apiClient.put).toHaveBeenCalledWith('/kiosk/verwaltung/m1/pin', { pin: '2580' });
  });
});

describe('pausenAutomatikService', () => {
  it('schickt die vollstaendigen Einstellungen', async () => {
    apiClient.put.mockResolvedValue({ data: {} });
    await savePausenAutomatik({
      aktiv: true,
      dauer_minuten: 30,
      platzierung: 'mitte',
      feste_uhrzeit: '12:30',
    });
    expect(apiClient.put).toHaveBeenCalledWith('/pausen-automatik/einstellungen', {
      aktiv: true,
      dauer_minuten: 30,
      platzierung: 'mitte',
      feste_uhrzeit: '12:30',
    });
  });

  it('nutzt fuer die Vorschau den schreibfreien Pfad', async () => {
    apiClient.post.mockResolvedValue({ data: { gepruefte_tage: 0, ergaenzt: [], uebersprungen: [] } });
    await previewPausenAutomatik({ von: '2026-12-07', bis: '2026-12-08' });
    expect(apiClient.post).toHaveBeenCalledWith('/pausen-automatik/vorschau', {
      von: '2026-12-07',
      bis: '2026-12-08',
    });
  });
});

describe('hinweisService', () => {
  it('laedt Liste, quittiert und speichert Regeln', async () => {
    apiClient.get.mockResolvedValue({ data: { hinweise: [], zaehler: { warnung: 0, kritisch: 0 } } });
    await fetchHinweise();
    expect(apiClient.get).toHaveBeenCalledWith('/hinweise');

    apiClient.post.mockResolvedValue({ data: null });
    await quittiereHinweis({ schluessel: 'zertifikat:kritisch:1' });
    expect(apiClient.post).toHaveBeenCalledWith('/hinweise/quittieren', {
      schluessel: 'zertifikat:kritisch:1',
    });

    const regeln = {
      ausstempelung_stunden: 12,
      antrag_stunden: 48,
      zertifikat_tage: 30,
      budget_warnung_prozent: 80,
      budget_kritisch_prozent: 100,
      ampel_gelb_stunden: 20,
      ampel_rot_stunden: 40,
    };
    apiClient.put.mockResolvedValue({ data: { regeln } });
    await saveHinweisRegeln(regeln);
    expect(apiClient.put).toHaveBeenCalledWith('/hinweise/einstellungen', { regeln });
  });
});
