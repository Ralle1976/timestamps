import { readFileSync } from 'node:fs';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { AuftragsPlanerGrid } from '../AuftragsPlanerGrid';
import EinsatzDialog from '../EinsatzDialog';
import SerienDialog from '../workbench/SerienDialog';
import Werkzeugleiste from '../workbench/Werkzeugleiste';
import { board, einsatz, zeile } from './planerHelfer';

vi.mock('../../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../../hooks')>();
  return {
    ...actual,
    useAuth: () => ({
      user: {
        id: 'u-1',
        email: 'admin@timestamps.local',
        vorname: 'Max',
        nachname: 'Mustermann',
        rolle: 'admin',
        tenant_id: 't-1',
        erfasst_eigene_zeit: true,
      },
      isAuthenticated: true,
      isLoading: false,
      isAdmin: true,
      isKolonnenführer: false,
      isBackoffice: true,
      canStampTime: true,
      startroute: '/planer',
      checkAuth: vi.fn(),
      logout: vi.fn(),
    }),
  };
});

describe('Wave 5B Planer 2.0 Guards (#75, #76, #77, #78, #79, #87)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('#75/#78: EinsatzDialog und SerienDialog binden useDialogFokus sauber ein', () => {
    vi.stubGlobal('HTMLElement', class {});
    vi.stubGlobal('document', { activeElement: null });

    const leerHtml = renderToStaticMarkup(
      <EinsatzDialog
        zelle={null}
        optionen={{ abteilungen: [], kolonnen: [], auftraege: [], maschinen: [], qualifikationen: [] }}
        alleZeilen={null}
        ressourcenZeilen={null}
        defaultTyp="mitarbeiter"
        land="DE"
        range={null}
        onRessourceAnlegen={vi.fn()}
        onSpeichern={vi.fn()}
        onStorno={vi.fn()}
        onClose={vi.fn()}
      />,
    );
    expect(leerHtml).toBe('');

    const anna = zeile('m1', 'Anna');
    const einsatzHtml = renderToStaticMarkup(
      <EinsatzDialog
        zelle={{ zeile: anna, datum: '2026-12-14', slot: 'tag', einsatz: null }}
        optionen={{ abteilungen: [], kolonnen: [], auftraege: [], maschinen: [], qualifikationen: [] }}
        alleZeilen={[anna]}
        ressourcenZeilen={[]}
        defaultTyp="mitarbeiter"
        land="DE"
        range={null}
        onRessourceAnlegen={vi.fn()}
        onSpeichern={vi.fn()}
        onStorno={vi.fn()}
        onClose={vi.fn()}
      />,
    );
    expect(einsatzHtml).toContain('data-testid="einsatz-dialog"');
    expect(einsatzHtml).toContain('tabindex="-1"');

    const b = board({
      auftrags_dock: [
        {
          id: 'a1',
          name: 'Baustelle Nord',
          nummer: 'BN-1',
          ort: null,
          kunde: null,
          status: 'aktiv',
          intern: false,
          start_datum: null,
          ende_datum: null,
          soll_stunden: 40,
          ist_stunden: 0,
          plan_stunden: 8,
          rest_stunden: 32,
          qualifikationen: [],
          geraete: [],
          mitarbeiter_zaehler: 1,
        },
      ],
      zeilen: [zeile('m1', 'Anna')],
    });
    const serienHtml = renderToStaticMarkup(
      <SerienDialog
        variante="serie"
        board={b}
        zeitraum={{ von: '2026-12-14', bis: '2026-12-18' }}
        onHorizont={vi.fn()}
        onUebernehmen={vi.fn()}
        onClose={vi.fn()}
      />,
    );
    expect(serienHtml).toContain('data-testid="serien-dialog"');
    expect(serienHtml).toContain('tabindex="-1"');

    const einsatzSrc = readFileSync(new URL('../EinsatzDialog.tsx', import.meta.url), 'utf8');
    expect(einsatzSrc).toContain('useDialogFokus');
    expect(einsatzSrc).toContain('EinsatzDialogMitFokus');

    const serienSrc = readFileSync(new URL('../workbench/SerienDialog.tsx', import.meta.url), 'utf8');
    expect(serienSrc).toContain('useDialogFokus');
    expect(serienSrc).not.toContain('onKeyDown={(e) => { if (e.key === \'Escape\') onClose(); }}');
  });

  it('#76: usePlanerDaten.laden() setzt setError(\'\') im Erfolgszweig', () => {
    const src = readFileSync(new URL('../workbench/usePlanerDaten.ts', import.meta.url), 'utf8');
    const ladenStart = src.indexOf('const laden = useCallback');
    const ladenEnd = src.indexOf('useEffect(() => { void laden(); }', ladenStart);
    expect(ladenStart).toBeGreaterThan(-1);
    expect(ladenEnd).toBeGreaterThan(ladenStart);
    const ladenBlock = src.slice(ladenStart, ladenEnd);
    expect(ladenBlock).toContain("setError('')");
  });

  it('#77: AuftragsPlanerGrid Platzhalterstrich hat ausreichenden Kontrast ohne /40 und ist aria-hidden', () => {
    const b = board({
      optionen: {
        abteilungen: [],
        kolonnen: [],
        auftraege: [{ id: 'a1', name: 'Baustelle Nord', nummer: 'BN-1' }],
        maschinen: [],
        qualifikationen: [],
      },
      zeilen: [
        zeile('m1', 'Anna', {
          einsaetze: [einsatz('e1', '2026-12-14', 'tag', 'a1', 'Baustelle Nord')],
        }),
      ],
    });
    const html = renderToStaticMarkup(
      <AuftragsPlanerGrid
        board={b}
        startDatum="2026-12-14"
        zoom="woche"
        thema="hell"
        onZellClick={vi.fn()}
      />,
    );
    expect(html).not.toContain('text-ink-muted/40');
    expect(html).toContain('aria-hidden="true" class="block text-center text-ink-muted">—</span>');
  });

  it('#79: ArbeitsplanZuweisungPanel schuetzt sich gegen fehlende Arrays', () => {
    const src = readFileSync(new URL('../../planung/ArbeitsplanZuweisungPanel.tsx', import.meta.url), 'utf8');
    expect(src).toContain('Array.isArray(res.plan_eintraege)');
    expect(src).toContain('Array.isArray(res.zugewiesene_mitarbeiter)');
    expect(src).toContain('Array.isArray(maPlan.plan_eintraege)');
    expect(src).toContain('Array.isArray(auftragPlan.zugewiesene_mitarbeiter)');
  });

  it('#87: Werkzeugleiste gibt planer-datum genuegend Breite statt festem w-[136px]', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <Werkzeugleiste
          ansicht="board"
          onAnsicht={vi.fn()}
          horizont="woche"
          onHorizont={vi.fn()}
          start="2026-12-14"
          ende="2026-12-20"
          onAnker={vi.fn()}
          konflikte={{ hart: 0, weich: 0 }}
          onFehlzeiten={vi.fn()}
          monitorOffen={false}
          onMonitor={vi.fn()}
        />
      </MemoryRouter>,
    );
    expect(html).toContain('data-testid="planer-datum"');
    expect(html).toContain('min-w-[9.5rem]');
    expect(html).toContain('w-auto');
    expect(html).not.toContain('w-[136px]');
  });
});
