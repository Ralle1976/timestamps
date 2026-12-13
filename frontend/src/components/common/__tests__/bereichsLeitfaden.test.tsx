import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { BereichsLeitfaden } from '../BereichsLeitfaden';

describe('BereichsLeitfaden', () => {
  it('rendert Schritt-fuer-Schritt-Anleitung im aufgeklappten Zustand mit Hilfelink', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <BereichsLeitfaden
          defaultOffen
          kurzbeschreibung="Kurze Erklärung des Bereichs."
          schritte={['Erster Schritt', 'Zweiter Schritt']}
        />
      </MemoryRouter>
    );
    expect(html).toContain('Wie funktioniert dieser Bereich?');
    expect(html).toContain('Kurze Erklärung des Bereichs.');
    expect(html).toContain('Erster Schritt');
    expect(html).toContain('Ausführliche Anleitung in der Hilfe öffnen');
  });
});
