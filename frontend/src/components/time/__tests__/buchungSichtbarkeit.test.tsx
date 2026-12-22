import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import type { Zeitbuchung } from '../../../types';
import { AktivBuchungBanner } from '../AktivBuchungBanner';
import { BuchungNotizEditor } from '../BuchungNotizEditor';
import { BuchungNotizFelder } from '../BuchungNotizFelder';
import { notizPatch } from '../notizPatch';

const SRC_ROOT = resolve(__dirname, '../../..');

const AKTIVE_BUCHUNG: Zeitbuchung = {
  id: 'zb-1',
  tenant_id: 't-1',
  user_id: 'u-1',
  auftrag_id: 'a-1',
  auftrag_name: 'Baustelle Nord',
  leistung_name: 'Montage',
  start_zeit: '2026-12-17T08:00:00Z',
  intern_notiz: 'Intern-Hinweis',
  kunden_leistungsbeschreibung: 'Kundentext',
  ist_produktiv: true,
  ist_bezahlt: true,
  is_storniert: false,
  created_at: '2026-12-17T08:00:00Z',
};

describe('Kundennotiz Sichtbarkeit (#89)', () => {
  it('rendert Kundenrelevant-Zustand in BuchungNotizFelder & AktivBuchungBanner', () => {
    const felderHtml = renderToStaticMarkup(
      <MemoryRouter>
        <BuchungNotizFelder
          auftragId=""
          istProduktiv
          unproduktivGrund=""
          notiz="Rohr verlegt"
          notizSichtbarkeit="kundenrelevant"
          onChangeIstProduktiv={() => {}}
          onChangeUnproduktivGrund={() => {}}
          onChangeNotiz={() => {}}
          onChangeNotizSichtbarkeit={() => {}}
        />
      </MemoryRouter>
    );
    expect(felderHtml).toContain('Leistungstext für Kundenbericht / Regiebericht');
    expect(felderHtml).toContain('aria-pressed="true"');

    const bannerHtml = renderToStaticMarkup(
      <MemoryRouter>
        <AktivBuchungBanner
          aktive={AKTIVE_BUCHUNG}
          busy={false}
          kannStornieren={false}
          onBeenden={() => {}}
          onStorno={() => {}}
          onNotizSpeichern={async () => AKTIVE_BUCHUNG}
        />
      </MemoryRouter>
    );
    expect(bannerHtml).toContain('Intern-Hinweis');
    expect(bannerHtml).toContain('Kundentext');
  });

  it('verwendet in Typdefinition und Time-Komponenten ausschliesslich kundenrelevant statt kunde', () => {
    const dbTypes = readFileSync(resolve(SRC_ROOT, 'types/database.ts'), 'utf-8');
    expect(dbTypes).toContain("export type NotizSichtbarkeit = 'intern' | 'kundenrelevant';");

    for (const rel of [
      'components/time/BuchungNotizFelder.tsx',
      'components/time/AuftragBuchungPanel.tsx',
      'components/time/BuchungNotizEditor.tsx',
    ]) {
      const code = readFileSync(resolve(SRC_ROOT, rel), 'utf-8');
      expect(code).not.toMatch(/['"]kunde['"]/);
      expect(code).toContain("'kundenrelevant'");
    }
  });
});

describe('Notiz-Editor der laufenden Buchung (#95)', () => {
  const editorHtml = (felder: Partial<Zeitbuchung>) =>
    renderToStaticMarkup(
      <BuchungNotizEditor
        aktive={{ ...AKTIVE_BUCHUNG, ...felder }}
        busy={false}
        onSpeichern={async () => AKTIVE_BUCHUNG}
        onSchliessen={() => {}}
      />
    );
  const gedrueckt = (label: string) =>
    new RegExp(`<button[^>]*aria-pressed="true"[^>]*>${label}</button>`);
  const nichtGedrueckt = (label: string) =>
    new RegExp(`<button[^>]*aria-pressed="false"[^>]*>${label}</button>`);
  const KUNDENRELEVANT = 'Kundenrelevant';
  const INTERN = 'Intern \\(Standard\\)';

  it('öffnet bei Kundennotiz auf Kundenrelevant und legt den Kundentext vor', () => {
    const html = editorHtml({ intern_notiz: undefined, kunden_leistungsbeschreibung: 'Kundentext' });
    expect(html).toMatch(gedrueckt(KUNDENRELEVANT));
    expect(html).toMatch(nichtGedrueckt(INTERN));
    expect(html).toMatch(/<input[^>]*value="Kundentext"[^>]*>/);
    expect(html).toMatch(/placeholder="Kundenrelevante Leistungsbeschreibung…"/);
    expect(html).toMatch(/<button(?![^>]*disabled="")[^>]*>Speichern<\/button>/);
  });

  it('öffnet ohne Kundennotiz auf Intern und legt den internen Text vor', () => {
    const html = editorHtml({ kunden_leistungsbeschreibung: undefined });
    expect(html).toMatch(gedrueckt(INTERN));
    expect(html).toMatch(nichtGedrueckt(KUNDENRELEVANT));
    expect(html).toMatch(/<input[^>]*value="Intern-Hinweis"[^>]*>/);
    expect(html).toMatch(/placeholder="Interne Notiz \(nicht im Kunden-PDF\)…"/);
  });

  it('behandelt eine Alt-Notiz ohne intern_notiz als internen Text', () => {
    const html = editorHtml({ intern_notiz: undefined, notiz: 'Alte Notiz', kunden_leistungsbeschreibung: undefined });
    expect(html).toMatch(gedrueckt(INTERN));
    expect(html).toMatch(/<input[^>]*value="Alte Notiz"[^>]*>/);
  });

  it('legt bei beiden Notizen die Kundennotiz vor (die im Kunden-PDF sichtbare)', () => {
    const html = editorHtml({});
    expect(html).toMatch(gedrueckt(KUNDENRELEVANT));
    expect(html).toMatch(/<input[^>]*value="Kundentext"[^>]*>/);
  });

  it('bleibt ohne jede Notiz auf Intern mit leerem Feld und deaktiviertem Speichern', () => {
    const html = editorHtml({
      intern_notiz: undefined,
      kunden_leistungsbeschreibung: undefined,
    });
    expect(html).toMatch(gedrueckt(INTERN));
    expect(html).toMatch(/<input[^>]*value=""/);
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*>Speichern<\/button>/);
  });

  it('sendet die Korrektur nur an das Feld der gewählten Ebene', () => {
    expect(notizPatch('kundenrelevant', 'Neu')).toEqual({ kunden_leistungsbeschreibung: 'Neu' });
    expect(notizPatch('intern', 'Neu')).toEqual({ intern_notiz: 'Neu' });
  });

  it('benennt Umschalter und Feld für Screenreader wie das Startformular', () => {
    const html = editorHtml({});
    expect(html).toMatch(/<div[^>]*role="group"[^>]*aria-label="Sichtbarkeit der Notiz"/);
    expect(html).toMatch(/<input[^>]*aria-label="Notiz bearbeiten"/);
  });
});
