/**
 * ArbeitsunfaellePage & MS 15: statisches Rendering der Seite, Formular-
 * Felder und die Aktions-Gating-Logik der Detailansicht je Status.
 */
import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import type { UserRole } from '../../types';

const { auth } = vi.hoisted<{
  auth: { rolle: UserRole; isAdmin: boolean };
}>(() => ({
  auth: { rolle: 'admin', isAdmin: true },
}));

vi.mock('../../hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../hooks')>();
  return {
    ...actual,
    useAuth: () => ({
      user: { rolle: auth.rolle },
      isAdmin: auth.isAdmin,
      isKolonnenführer: false,
    }),
  };
});

import { ArbeitsunfaellePage } from '../ArbeitsunfaellePage';
import { UnfallForm, UnfallDetail } from '../../components/arbeitsunfall';
import type { Arbeitsunfall } from '../../types';

/** Fixture mit realistischen Server-Werten (Meldepflicht/Frist serverseitig). */
function tagOffset(tage: number): string {
  const d = new Date();
  d.setDate(d.getDate() + tage);
  return d.toISOString().slice(0, 10);
}

function unfall(overrides: Partial<Arbeitsunfall> = {}): Arbeitsunfall {
  const base: Arbeitsunfall = {
    id: 'au-1',
    unfall_nummer: 'AU-2026-001',
    mitarbeiter_id: 'm-1',
    betroffener_name: 'Max Muster',
    auftrag_id: null,
    ereignis_zeitpunkt: '2026-12-01T08:30:00+01:00',
    ort: 'Baustelle Nord',
    unfallhergang: 'Gleit und Sturz von der Leiter beim Dachdecken.',
    verletzungsart: 'Prellung',
    koerperstelle: 'Handgelenk',
    toedlich: false,
    arbeitsunfaehig_tage: 14,
    meldepflichtig: true,
    meldefrist_bis: tagOffset(10),
    erste_hilfe: 'Kuehlen',
    erste_hilfe_durch: 'Kolonne',
    zeugen: [{ name: 'Ana Beispiel' }],
    status: 'erfasst',
    bg_gemeldet_am: null,
    bg_aktenzeichen: null,
    created_at: '2026-12-01T09:00:00+01:00',
    updated_at: '2026-12-01T09:00:00+01:00',
  };
  return { ...base, ...overrides };
}

const html = () =>
  renderToStaticMarkup(
    <MemoryRouter>
      <ArbeitsunfaellePage />
    </MemoryRouter>,
  );

describe('ArbeitsunfaellePage', () => {
  it('rendert Titel, Status-Filter und Neu-Button', () => {
    const markup = html();

    expect(markup).toContain('>Arbeitsunfälle</h1>');
    expect(markup).toContain('aria-label="Nach Status filtern"');
    expect(markup).toContain('>Neu</button>');
  });

  it('zeigt den Ladezustand beim ersten Rendern', () => {
    expect(html()).toContain('Lade …');
  });
});

describe('UnfallForm (statisch)', () => {
  const props = {
    mitarbeiter: [{ id: 'm-1', name: 'Max Muster' }],
    onGespeichert: () => undefined,
    onAbbrechen: () => undefined,
  };

  it('rendert alle Pflichtfelder im Anlage-Modus', () => {
    const markup = renderToStaticMarkup(<UnfallForm {...props} />);

    expect(markup).toContain('id="unfall-person"');
    expect(markup).toContain('type="datetime-local"');
    expect(markup).toContain('id="unfall-ort"');
    expect(markup).toContain('id="unfall-verletzung"');
    expect(markup).toContain('id="unfall-hergang"');
    expect(markup).toContain('id="unfall-ausfalltage"');
    expect(markup).toContain('id="unfall-kenntnisnahme"');
    expect(markup).toContain('id="unfall-toedlich"');
    expect(markup).toContain('aria-label="Name eines Zeugen"');
    expect(markup).toContain('>Unfall erfassen</button>');
  });

  it('zeigt im Bearbeiten-Modus die Person read-only', () => {
    const markup = renderToStaticMarkup(<UnfallForm {...props} unfall={unfall()} />);

    expect(markup).toContain('Max Muster');
    expect(markup).not.toContain('id="unfall-person"');
    expect(markup).toContain('>Änderungen speichern</button>');
  });
});

describe('UnfallDetail (statisch)', () => {
  const props = {
    mitarbeiter: [{ id: 'm-1', name: 'Max Muster' }],
    onGeaendert: () => undefined,
    onZurueck: () => undefined,
  };

  it('erfasst + meldepflichtig: alle Aktionen, Frist-Badge sichtbar', () => {
    const markup = renderToStaticMarkup(
      <UnfallDetail {...props} unfall={unfall()} />
    );

    expect(markup).toContain('>Erfasst</span>');
    expect(markup).toContain('Meldefrist bis');
    expect(markup).toContain('>BG-Meldung</button>');
    expect(markup).toContain('>Bearbeiten</button>');
    expect(markup).toContain('>Abschluss</button>');
    expect(markup).toContain('>Storno</button>');
    expect(markup).toContain('>Melde-PDF</button>');
  });

  it('gemeldet: Bearbeiten/BG-Meldung weg, Abschluss + Storno bleiben', () => {
    const markup = renderToStaticMarkup(
      <UnfallDetail {...props} unfall={unfall({ status: 'gemeldet' })} />
    );

    expect(markup).toContain('>BG-gemeldet</span>');
    expect(markup).not.toContain('>Bearbeiten</button>');
    expect(markup).not.toContain('>BG-Meldung</button>');
    expect(markup).not.toContain('Meldefrist bis');
    expect(markup).toContain('>Abschluss</button>');
    expect(markup).toContain('>Storno</button>');
  });

  it('storniert: nur Lesemodus mit PDF, keine Aktionen', () => {
    const markup = renderToStaticMarkup(
      <UnfallDetail {...props} unfall={unfall({ status: 'storniert' })} />
    );

    expect(markup).toContain('>Storniert</span>');
    expect(markup).not.toContain('>Bearbeiten</button>');
    expect(markup).not.toContain('>BG-Meldung</button>');
    expect(markup).not.toContain('>Abschluss</button>');
    expect(markup).not.toContain('>Storno</button>');
    expect(markup).toContain('>Melde-PDF</button>');
  });

  it('nicht meldepflichtig: kein Frist-Badge', () => {
    const markup = renderToStaticMarkup(
      <UnfallDetail {...props} unfall={unfall({ meldepflichtig: false, arbeitsunfaehig_tage: 2 })} />
    );

    expect(markup).not.toContain('Meldefrist bis');
  });
});

describe('UnfallDetail Frist-Logik (statisch)', () => {
  const props = {
    mitarbeiter: [{ id: 'm-1', name: 'Max Muster' }],
    onGeaendert: () => undefined,
    onZurueck: () => undefined,
  };

  it('überfällige Frist zeigt Versäumt-Badge (rot)', () => {
    const markup = renderToStaticMarkup(
      <UnfallDetail {...props} unfall={unfall({ meldefrist_bis: tagOffset(-1) })} />
    );

    expect(markup).toContain('Meldefrist versäumt');
  });

  it('Frist endet heute: Hinweis-Badge "endet heute"', () => {
    const markup = renderToStaticMarkup(
      <UnfallDetail {...props} unfall={unfall({ meldefrist_bis: tagOffset(0) })} />
    );

    expect(markup).toContain('endet heute');
  });
});
