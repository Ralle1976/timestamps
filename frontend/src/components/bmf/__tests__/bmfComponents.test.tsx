/**
 * BMF-Komponenten (Wave 10B) im statischen Markup: Zustand ueber Wort, Form
 * und Rolle statt nur ueber die Farbe; Suchlogik in bmfFormat.test.ts.
 */
import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { DOMAIN_TOOLTIPS, FAQ_ITEMS, MODULE_GUIDES } from '../../../data/helpContent';
import { BmfAmpel } from '../BmfAmpel';
import { BmfJahresAbschnitte } from '../BmfJahresAbschnitte';
import { BmfPauschalenTabelle } from '../BmfPauschalenTabelle';
import { BmfQuellVerifikation } from '../BmfQuellVerifikation';
import { BmfStatusBanner } from '../BmfStatusBanner';
import { BmfVersionenListe } from '../BmfVersionenListe';
import { BESTAETIGT, FEHLT, KENNUNG, PAUSCHALEN, info, zaehle, zeitraum } from './bmfFixtures';

describe('BmfStatusBanner', () => {
  it('warnt im Standard-Zustand mit Wortlaut des Servers und Link fuer Admins', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <BmfStatusBanner
          aktualitaet={zeitraum()}
          link={{ label: 'In den Einstellungen prüfen', to: '/einstellungen#bmf-pauschalen' }}
        />
      </MemoryRouter>
    );

    expect(html).toContain('data-testid="bmf-status-banner"');
    expect(html).toContain('role="status"');
    expect(html).toContain('BMF-Pauschalen 2026: nicht bestätigt');
    expect(html).toContain('Standard ohne Gewähr');
    expect(html).toContain('Stand 01.01.2026, gültig ab 01.01.2026');
    expect(html).not.toContain('2026-01-01');
    expect(html).toContain('href="/einstellungen#bmf-pauschalen"');
    expect(html).toContain('In den Einstellungen prüfen');
  });

  it('zeigt den bestaetigten Stand als Erfolg mit Hinweis statt Warnung', () => {
    const html = renderToStaticMarkup(
      <BmfStatusBanner
        aktualitaet={zeitraum({ ...BESTAETIGT, jahre: [BESTAETIGT], abschnitte: [BESTAETIGT] })}
      />
    );

    expect(html).toContain('role="status"');
    expect(html).toContain('BMF-Pauschalen 2026: bestätigt');
    expect(html).toContain('bestätigt am 15.12.2026');
    expect(html).not.toContain('Standard ohne Gewähr');
    expect(html).not.toContain('<a');
  });

  it('meldet einen Zeitraum ohne Tabellenstand als Fehler ueber die Jahresspanne', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <BmfStatusBanner
          aktualitaet={zeitraum({ ...FEHLT, jahre: [BESTAETIGT, FEHLT], abschnitte: [BESTAETIGT, FEHLT] })}
          link={{ label: 'Erklärung in der Hilfe', to: '/hilfe' }}
        />
      </MemoryRouter>
    );

    expect(html).toContain('role="alert"');
    expect(html).toContain('BMF-Pauschalen 2026–2027: ohne Tabellenstand');
    expect(html).toContain('Für das Jahr 2027 sind keine BMF-Auslandspauschalen geladen');
    expect(html).toContain('href="/hilfe"');
  });

  it('nennt die unlesbare Registry, auch wenn der Rest bestaetigt ist', () => {
    const html = renderToStaticMarkup(
      <BmfStatusBanner
        aktualitaet={zeitraum({
          ...BESTAETIGT,
          warnung: 'Hinweis: Die Registry der BMF-Pauschalen ist gerade nicht lesbar',
          fallback: true,
        })}
      />
    );

    expect(html).toContain('role="alert"');
    expect(html).toContain('BMF-Pauschalen 2026: Registry nicht lesbar');
    expect(html).toContain('gerade nicht lesbar');
  });

  it('zeigt Metadaten und den direkt anklickbaren BMF-Quellenlink im neuen Tab', () => {
    const bmfUrl =
      'https://www.bundesfinanzministerium.de/Web/DE/Themen/Steuern/Steuerarten/Lohnsteuer/BMF_Schreiben_Allgemeines/bmf_schreiben_allgemeines.html';
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <BmfStatusBanner
          aktualitaet={zeitraum({
            quelle_url: bmfUrl,
            letzte_pruefung: '2026-12-15T09:12:00+00:00',
            geprueft_am: '2026-12-16T08:00:00+00:00',
          })}
        />
      </MemoryRouter>
    );

    expect(html).toContain('data-testid="bmf-status-meta"');
    expect(html).toContain('Stand:');
    expect(html).toContain('01.01.2026');
    expect(html).toContain('Letzte Prüfung:');
    expect(html).toContain('15.12.2026');
    expect(html).toContain('data-testid="bmf-quelle-link"');
    expect(html).toContain(`href="${bmfUrl}"`);
    expect(html).toContain('target="_blank"');
    expect(html).toContain('rel="noopener noreferrer"');
    expect(html).toContain('bundesfinanzministerium.de');
  });
});

describe('BmfAmpel', () => {
  it('markiert genau das Licht des Zustands, mit Form und Wort', () => {
    const ampel = (status: Parameters<typeof BmfAmpel>[0]['status']) =>
      renderToStaticMarkup(<BmfAmpel status={status} />);

    for (const [status, wort] of [
      ['bestaetigt', 'Bestätigt'],
      ['standard', 'Nicht bestätigt'],
      ['fehlt', 'Kein Tabellenstand'],
    ] as const) {
      const html = ampel(status);
      expect(zaehle(html, 'aria-current="true"')).toBe(1);
      expect(html).toMatch(new RegExp(`aria-current="true"[^>]*>.*?${wort}`));
    }

    expect(zaehle(ampel('fallback'), 'aria-current="true"')).toBe(0);
    expect(ampel('standard')).toContain('aria-label="Zustand der BMF-Pauschalen"');
  });
});

describe('BmfPauschalenTabelle', () => {
  it('listet alle Saetze mit Komma-Betrag, Zaehler und Stand', () => {
    const html = renderToStaticMarkup(
      <BmfPauschalenTabelle
        pauschalen={PAUSCHALEN}
        stand={{ stand_datum: '2026-01-01', gueltig_ab: '2026-01-01' }}
      />
    );

    expect(html).toContain('data-testid="bmf-pauschalen-tabelle"');
    expect(html).toContain('Tabellenstand vom 01.01.2026 · gültig ab 01.01.2026 · Beträge in EUR');
    expect(html).toContain('4 von 4 Einträgen');
    expect(html).toContain('Österreich');
    expect(html).toContain('Zürich');
    expect(html).toContain('52,00');
    expect(html).not.toContain('52.00');
    expect(zaehle(html, 'scope="row"')).toBe(4);
    expect(html).toContain('type="search"');
    expect(html).toContain('aria-label="Land oder Stadt suchen"');
    expect(html).toContain('aria-label="Ländersätze der BMF-Pauschalen"');
    expect(html).toContain('data-testid="bmf-schnellvergleich"');
    expect(html).toContain('Schnell-Vergleich DACH &amp; Frankreich');
    expect(html).toContain('data-testid="bmf-sachbearbeiter-hinweis"');
    expect(html).toContain('20 %');
    expect(html).toContain('40 %');
    expect(html).toContain('Kein Lohnprogramm — steuerlicher Richtwert zur Auswertung/Erstattung.');
  });

  it('verzichtet auf den Stand im Text, ohne Tabelle bleibt der Leertext', () => {
    const ohneStand = renderToStaticMarkup(<BmfPauschalenTabelle pauschalen={PAUSCHALEN} />);
    expect(ohneStand).not.toContain('Tabellenstand vom');
    expect(ohneStand).toContain('Ländersätze');

    const leer = renderToStaticMarkup(<BmfPauschalenTabelle pauschalen={[]} stand={null} />);
    expect(leer).toContain('Kein Tabellenstand für dieses Datum geladen.');
    expect(leer).toContain('0 von 0 Einträgen');
    expect(leer).not.toContain('data-testid="bmf-schnellvergleich"');
  });
});

describe('BmfQuellVerifikation', () => {
  const bmfUrl =
    'https://www.bundesfinanzministerium.de/Web/DE/Themen/Steuern/Steuerarten/Lohnsteuer/BMF_Schreiben_Allgemeines/bmf_schreiben_allgemeines.html';

  it('zeigt Quelle-Link, Stand-Datum, offenen Pruefstatus und den Bestaetigen-Knopf', () => {
    const html = renderToStaticMarkup(
      <BmfQuellVerifikation
        jahr={2026}
        aktualitaet={zeitraum({ quelle_url: bmfUrl, geprueft_am: '2026-12-15T10:30:00+00:00' })}
        busy={null}
        onBestaetigen={() => undefined}
      />
    );

    expect(html).toContain('data-testid="bmf-quell-verifikation"');
    expect(html).toContain('data-testid="bmf-card-quelle-link"');
    expect(html).toContain(`href="${bmfUrl}"`);
    expect(html).toContain('Stand 01.01.2026 · gültig ab 01.01.2026');
    expect(html).toContain('Noch nicht für 2026 bestätigt');
    expect(html).toContain('data-testid="bmf-quelle-bestaetigen"');
    expect(html).toContain('Quelle prüfen &amp; aktuellen Stand für Auswertung bestätigen');
  });

  it('zeigt bestaetigten Pruefvermerk inkl. Pruefer und amtlichen Fallback-Link ohne Knopf', () => {
    const html = renderToStaticMarkup(
      <BmfQuellVerifikation
        jahr={2026}
        aktualitaet={zeitraum({
          ...BESTAETIGT,
          bestaetigt_von: '12345678-1234-1234-1234-123456789013',
          letzte_pruefung: '2026-12-15T09:12:00+00:00',
          jahre: [BESTAETIGT],
          abschnitte: [BESTAETIGT],
        })}
        amtlicheQuelleUrl={bmfUrl}
        busy={null}
        onBestaetigen={() => undefined}
      />
    );

    expect(html).toContain('data-testid="bmf-quelle-bestaetigt-badge"');
    expect(html).toContain('Aktueller Stand für Auswertung 2026 geprüft und bestätigt');
    expect(html).toContain('Prüfer-ID: 12345678');
    expect(html).toContain(`href="${bmfUrl}"`);
    expect(html).not.toContain('data-testid="bmf-quelle-bestaetigen"');
  });

  it('verwirft unsichere Nicht-HTTP-URLs fuer den Quellenlink', () => {
    const html = renderToStaticMarkup(
      <BmfQuellVerifikation
        jahr={2026}
        aktualitaet={zeitraum({ quelle_url: 'javascript:alert(1)' })}
        busy={null}
        onBestaetigen={() => undefined}
      />
    );

    expect(html).not.toContain('javascript:');
    expect(html).not.toContain('data-testid="bmf-card-quelle-link"');
  });
});

describe('BmfJahresAbschnitte', () => {
  it('bietet die Bestaetigung fuer einen nicht bestaetigten Stand an', () => {
    const html = renderToStaticMarkup(
      <BmfJahresAbschnitte
        jahr={2026}
        abschnitte={[info()]}
        bestaetigungen={[]}
        aktiveKennung={null}
        onBestaetigen={() => undefined}
      />
    );

    expect(html).toContain(`data-testid="bmf-bestaetigen-${KENNUNG}"`);
    expect(html).toContain('Bestätigen');
    expect(html).not.toContain('disabled=""');
    expect(html).toContain('Nicht bestätigt');
    expect(html).toContain('Tabellenstand vom 01.01.2026 · gültig ab 01.01.2026');
    expect(html).toContain('Mitgelieferter Standard (BMF-Schreiben vom 05.12.2025)');
    expect(html).not.toContain('2025-12-05');
    expect(html).toContain('Wirksame Tabellenstände im Jahr 2026');
  });

  it('laesst den Knopf ruhen, solange eine andere Bestaetigung laeuft', () => {
    const html = renderToStaticMarkup(
      <BmfJahresAbschnitte
        jahr={2026}
        abschnitte={[info()]}
        bestaetigungen={[]}
        aktiveKennung="bmf-anderer"
        onBestaetigen={() => undefined}
      />
    );

    expect(html).toContain(`data-testid="bmf-bestaetigen-${KENNUNG}"`);
    expect(html).toContain('disabled=""');
    expect(html).not.toContain('animate-spin');
  });

  it('zeigt bestaetigte und fehlende Abschnitte ohne Knopf, mit Stichtag', () => {
    const html = renderToStaticMarkup(
      <BmfJahresAbschnitte
        jahr={2027}
        abschnitte={[{ ...BESTAETIGT, bezugsdatum: '2027-01-01', bezugsjahr: 2027 }, FEHLT]}
        bestaetigungen={[{ jahr: 2027, kennung: KENNUNG, bestaetigt_am: '2027-01-05', gueltig: true }]}
        aktiveKennung={null}
        onBestaetigen={() => undefined}
      />
    );

    expect(html).not.toContain('data-testid="bmf-bestaetigen-');
    expect(html).toContain('Bestätigt am 15.12.2026');
    expect(html).toContain('ab 01.01.2027');
    expect(html).toContain('Kein Tabellenstand: zuerst einen Stand für dieses Jahr laden');
    expect(html).not.toContain('Frühere Bestätigung entwertet');
  });

  it('nennt eine durch neues Laden entwertete Bestaetigung', () => {
    const html = renderToStaticMarkup(
      <BmfJahresAbschnitte
        jahr={2026}
        abschnitte={[{ ...info(), quelle_typ: 'upload' }]}
        bestaetigungen={[{ jahr: 2026, kennung: KENNUNG, bestaetigt_am: '2026-02-01', gueltig: false }]}
        aktiveKennung={null}
        onBestaetigen={() => undefined}
      />
    );

    expect(html).toContain('Frühere Bestätigung entwertet: der Stand wurde neu geladen');
  });
});

describe('BmfVersionenListe', () => {
  it('listet Kennung, Daten und Herkunft je Tabellenstand', () => {
    const html = renderToStaticMarkup(
      <BmfVersionenListe
        versionen={[
          {
            kennung: KENNUNG,
            gueltig_ab: '2026-01-01',
            stand_datum: '2025-12-19',
            quelle_hinweis: 'BMF-Schreiben',
            quelle_url: null,
            quelle_typ: 'fixture',
            pruefsumme: 'abc',
            importiert_am: null,
            ist_standard: true,
          },
          {
            kennung: 'bmf-2027-reform',
            gueltig_ab: '2027-01-01',
            stand_datum: '2026-11-28',
            quelle_hinweis: 'BMF-Schreiben',
            quelle_url: 'https://example.org/tabelle.json',
            quelle_typ: 'url',
            pruefsumme: 'def',
            importiert_am: '2026-12-01T10:00:00',
            ist_standard: false,
          },
        ]}
      />
    );

    expect(html).toContain('data-testid="bmf-versionen"');
    expect(zaehle(html, '<tr')).toBe(3);
    expect(html).toContain(KENNUNG);
    expect(html).toContain('Mitgeliefert');
    expect(html).toContain('Quelle');
    expect(html).toContain('19.12.2025');
    expect(html).toContain('01.12.2026');
    expect(html).toContain('—');
    expect(html).toContain('aria-label="Tabellenstände der BMF-Pauschalen"');
    expect(html).not.toContain('example.org');
  });
});

describe('Hilfe zu den BMF-Pauschalen', () => {
  it('erklaert Tooltip, Modul und FAQ mit dem Wortlaut des Hinweises', () => {
    expect(DOMAIN_TOOLTIPS.bmfPauschalen.title).toContain('BMF-Reisepauschalen');
    expect(DOMAIN_TOOLTIPS.bmfPauschalen.text).toContain(
      'Aktualität der BMF-Auslandspauschalen prüfen — Standard ohne Gewähr'
    );

    const guide = MODULE_GUIDES.find(
      (eintrag) => eintrag.route === '/einstellungen' && eintrag.title.includes('BMF')
    );
    expect(guide).toBeDefined();
    expect(guide?.steps.join(' ')).toContain('„Bern“');
    expect(guide?.steps.join(' ')).toContain('bleiben die dort fixierten Sätze');

    expect(FAQ_ITEMS.some((eintrag) => eintrag.question.includes('BMF-Auslandspauschalen'))).toBe(
      true
    );
    expect(FAQ_ITEMS.some((eintrag) => eintrag.question.includes('Tabellenstand'))).toBe(true);
  });
});
