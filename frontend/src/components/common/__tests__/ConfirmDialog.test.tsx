import { readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { ConfirmDialog } from '../ConfirmDialog';

const onCancel = () => {};
const onConfirm = () => {};

describe('ConfirmDialog', () => {
  // Without a DOM the dialog renders in place, like on the server: the portal itself is only
  // pinned here (glass rule of the default design makes the caller's area the frame, #218).
  it('hängt unter <body> statt an der Aufrufstelle', () => {
    const src = readFileSync(path.resolve(import.meta.dirname, '../ConfirmDialog.tsx'), 'utf8');
    expect(src).toContain("typeof document !== 'undefined' ? createPortal(dialog, document.body) : dialog");
  });
  it('rendert geschlossen nichts', () => {
    const html = renderToStaticMarkup(
      <ConfirmDialog isOpen={false} title="Antrag genehmigen?" message="Wirklich?" onConfirm={onConfirm} onCancel={onCancel} />,
    );
    expect(html).toBe('');
  });

  it('ist eine feste Fläche über dem Fenster mit Fokus-Anker und Dialog-Rolle', () => {
    const html = renderToStaticMarkup(
      <ConfirmDialog isOpen title="Antrag endgültig genehmigen?" message="Wirklich?" confirmLabel="Genehmigen" onConfirm={onConfirm} onCancel={onCancel} />,
    );

    expect(html).toContain('fixed inset-0 z-50');
    expect(html).toContain('bg-scrim');
    expect(html).toContain('tabindex="-1"');
    expect(html).toContain('role="dialog"');
    expect(html).toContain('aria-modal="true"');
    expect(html).toContain('aria-labelledby="confirm-dialog-title"');
    expect(html).toContain('id="confirm-dialog-title"');
    expect(html).toContain('Antrag endgültig genehmigen?');
    expect(html).toContain('Abbrechen');
    expect(html).not.toContain('id="confirm-reason"');
  });

  it('fordert die Begründung unter immer gleicher Feld-ID, solange der Grund geprüft wird', () => {
    const html = renderToStaticMarkup(
      <ConfirmDialog
        isOpen
        title="Storno?"
        message="Grund required"
        reasonRequired
        reasonLabel="Storno-Grund"
        onConfirm={onConfirm}
        onCancel={onCancel}
      />,
    );

    expect(html).toContain('id="confirm-reason"');
    expect(html).toContain('Storno-Grund');
    expect(html).toContain('Mindestens 5 Zeichen');
    expect(html).toContain('disabled=""');
  });
});
