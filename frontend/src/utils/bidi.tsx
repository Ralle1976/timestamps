import React from 'react';

/**
 * Wraps consecutive primitive text/number runs inside flex containers (`Button`, `Chip`)
 * in `<bdi dir="auto">` so untranslated LTR labels (e.g. "30 Tage zurück") keep their
 * natural word/number order inside `dir="rtl"` layouts without flipping Arabic labels.
 */
export function wrapBidiTextRuns(children: React.ReactNode): React.ReactNode {
  const raw = React.Children.toArray(children);
  if (raw.length === 0) return children;

  const out: React.ReactNode[] = [];
  let textRun: Array<string | number> = [];
  let runIndex = 0;

  const flushRun = () => {
    if (textRun.length === 0) return;
    const joined = textRun.join('');
    if (/\S/.test(joined)) {
      out.push(
        <bdi key={`__bidi-run-${runIndex++}`} dir="auto">
          {textRun}
        </bdi>,
      );
    } else {
      out.push(...textRun);
    }
    textRun = [];
  };

  for (const child of raw) {
    if (typeof child === 'string' || typeof child === 'number') {
      textRun.push(child);
      continue;
    }
    flushRun();
    if (React.isValidElement<{ children?: React.ReactNode }>(child) && child.type === React.Fragment) {
      out.push(
        <React.Fragment key={child.key ?? `__bidi-frag-${runIndex++}`}>
          {wrapBidiTextRuns(child.props.children)}
        </React.Fragment>,
      );
    } else {
      out.push(child);
    }
  }
  flushRun();
  return out;
}
