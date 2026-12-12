/**
 * Build gate: fails when Tailwind did not run.
 *
 * Why: the PostCSS configuration was missing, the stylesheet left the build
 * as a 545 byte copy of the source and the app was deployed without its
 * design - tsc and vite build were green and the browser tests only read text.
 */
import { readdirSync, readFileSync } from 'node:fs';
import { Buffer } from 'node:buffer';
import process from 'node:process';

const directory = 'dist/assets';
const files = readdirSync(directory).filter((name) => name.endsWith('.css'));
const css = files.map((name) => readFileSync(`${directory}/${name}`, 'utf8')).join('\n');
const size = Buffer.byteLength(css);

const problems = [];
if (!files.length) problems.push('no stylesheet in dist/assets');
if (css.includes('@tailwind') || css.includes('@apply')) problems.push('Tailwind directives were not processed');
if (!css.includes('.flex{display:flex}')) problems.push('no Tailwind utilities in the stylesheet');
if (size < 10_000) problems.push(`stylesheet is only ${size} bytes`);

if (problems.length) {
  console.error(`check-css: FAILED - ${problems.join('; ')}`);
  process.exit(1);
}
console.log(`check-css: OK ${files.join(', ')} (${size} bytes)`);
