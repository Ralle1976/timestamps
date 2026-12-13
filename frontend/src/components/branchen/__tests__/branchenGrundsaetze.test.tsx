import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { BranchenGrundsaetzeCard } from '../BranchenGrundsaetzeCard';

describe('BranchenGrundsaetzeCard', () => {
  it('erklaert Zeiterfassungs-Modus, UI-Filter und gesetzliche Pflichtmodule', () => {
    const html = renderToStaticMarkup(<BranchenGrundsaetzeCard />);
    expect(html).toContain('Nach welchen Grundsätzen funktioniert die Branchenauswahl?');
    expect(html).toContain('Live-Stempeluhr vs. Stundenzettel');
    expect(html).toContain('Oberfläche aufräumen, keine Rechte-Sperre');
    expect(html).toContain('gesetzliche Pflichtmodule');
  });
});
