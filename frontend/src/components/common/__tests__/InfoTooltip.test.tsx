import { describe, it, expect } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { InfoTooltip } from '../InfoTooltip';

describe('InfoTooltip', () => {
  it('rendert barrierefreien Info-Button mit aria-label', () => {
    const html = renderToStaticMarkup(
      <InfoTooltip
        title="ArbZG §5"
        text="Mindestens 11 Stunden Ruhezeit zwischen Schichten."
      />
    );
    expect(html).toContain('aria-label="Info: ArbZG §5"');
    expect(html).toContain('aria-expanded="false"');
  });
});
