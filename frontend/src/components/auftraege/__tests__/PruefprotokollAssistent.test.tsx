/**
 * Unit- & Render-Tests für PruefprotokollAssistent (TRBS 2121, Brandschutz, BGB/VOB, DGUV V3).
 */
import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';

import { PruefprotokollAssistent } from '../PruefprotokollAssistent';
import {
  bewerteChecklisteLokal,
  STANDARD_PRUEFPROTOKOLL_VORLAGEN,
} from '../pruefprotokollUtils';

describe('PruefprotokollAssistent & Vorlagenlogik', () => {
  it('rendert alle vier Handwerker-Vorlagen, TRBS-12-Punkte und Export-Vorschau', () => {
    const html = renderToStaticMarkup(
      <PruefprotokollAssistent auftragBezeichnung="Sanierung Rathaus West" />
    );

    expect(html).toContain('data-testid="pruefprotokoll-assistent"');
    expect(html).toContain('data-testid="vorlage-card-geruest_trbs_2121"');
    expect(html).toContain('data-testid="vorlage-card-brandschutz_baustelle"');
    expect(html).toContain('data-testid="vorlage-card-abnahme_bgb_vob"');
    expect(html).toContain('data-testid="vorlage-card-dguv_v3_pruefung"');
    expect(html).toContain('12 Punkte');
    expect(html).toContain('data-testid="pruefprotokoll-vorschau"');
    expect(html).not.toContain('data-testid="sperrvermerk-banner"');
  });

  it('zeigt Sperrvermerk-Banner bei sicherheitskritischem Mangel im Gerüst-Protokoll', () => {
    const html = renderToStaticMarkup(
      <PruefprotokollAssistent
        initialVorlage="geruest_trbs_2121"
        initialAntworten={{
          trbs_06_seitenschutz: {
            punkt_id: 'trbs_06_seitenschutz',
            status: 'mangel',
            notiz: 'Geländerholm in Feld 3 fehlt komplett',
          },
        }}
      />
    );

    expect(html).toContain('data-testid="sperrvermerk-banner"');
    expect(html).toContain('SPERRVERMERK AKTIV');
    expect(html).toContain('GERÜST GESPERRT');
    expect(html).toContain('Geländerholm in Feld 3 fehlt komplett');
  });

  it('berechnet lokal korrekt Freigabe vs Sperrvermerk vs Vorbehalt', () => {
    const trbs = STANDARD_PRUEFPROTOKOLL_VORLAGEN.find(
      (v) => v.schluessel === 'geruest_trbs_2121'
    )!;
    const alleOk = Object.fromEntries(
      trbs.pruefpunkte.map((p) => [p.punkt_id, { punkt_id: p.punkt_id, status: 'ok' as const }])
    );

    const okResult = bewerteChecklisteLokal(
      trbs,
      {
        pruef_modus: 'taegliche_sichtpruefung',
        standort_abschnitt: 'Südfassade',
        geruest_art_klasse: 'Lastklasse 3 (2,00 kN/m²)',
        pruefer_name: 'Kolonnenführer Huber',
        pruef_datum: '2026-12-17',
      },
      alleOk
    );
    expect(okResult.freigabe_status).toBe('freigegeben');
    expect(okResult.sperrvermerk_aktiv).toBe(false);

    const mitHinweis = {
      ...alleOk,
      trbs_11_witterung_verkehr: {
        punkt_id: 'trbs_11_witterung_verkehr',
        status: 'mangel' as const,
        notiz: 'Leichte Feuchtigkeit auf Bohlen',
      },
    };
    const vorbehaltResult = bewerteChecklisteLokal(
      trbs,
      {
        pruef_modus: 'taegliche_sichtpruefung',
        standort_abschnitt: 'Südfassade',
        geruest_art_klasse: 'Lastklasse 3 (2,00 kN/m²)',
        pruefer_name: 'Kolonnenführer Huber',
        pruef_datum: '2026-12-17',
      },
      mitHinweis
    );
    expect(vorbehaltResult.freigabe_status).toBe('freigabe_unter_vorbehalt');
    expect(vorbehaltResult.sperrvermerk_aktiv).toBe(false);
  });
});
