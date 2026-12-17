import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import type { BoardOptionen } from '../../../services/planungstafelService';
import AnsichtFilterPanel from '../workbench/AnsichtFilterPanel';

const optionen: BoardOptionen = {
  abteilungen: ['Montage'], kolonnen: [], auftraege: [], maschinen: [], qualifikationen: [],
};
const nichts = () => {};

function statusWerte(filter: { status?: string } = {}): string[] {
  const html = renderToStaticMarkup(
    <AnsichtFilterPanel
      optionen={optionen}
      filter={filter}
      onFilter={nichts}
      farbmodus="status"
      onFarbmodus={nichts}
      land="DE"
      onLand={nichts}
      ansichten={[]}
      onLaden={nichts}
      onSpeichern={async () => {}}
      onLoeschen={async () => {}}
    />,
  );
  const select = html.match(/<select[^>]*aria-label="Filter Status"[^>]*>([\s\S]*?)<\/select>/)?.[1] ?? '';
  return [...select.matchAll(/<option value="([^"]*)"/g)].map((m) => m[1]);
}

describe('AnsichtFilterPanel: Statusfilter', () => {
  it('bietet nur die Einsatz-Status — „abwesend“ gehört in die Fehlzeiten-Zeitachse', () => {
    expect(statusWerte()).toEqual(['', 'geplant', 'bestaetigt', 'abgesagt']);
    expect(statusWerte({ status: 'geplant' })).not.toContain('abwesend');
  });
});
