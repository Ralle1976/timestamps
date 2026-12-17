/**
 * ESM-Loader fuer das Video-Szenario-Manifest (`scenarios_manifest.json`).
 * Wird von `record_focus_walkthrough.mjs` genutzt und synchron mit
 * `scenarios_manifest.py` gepflegt.
 */
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const PIPELINE_DIR = dirname(fileURLToPath(import.meta.url));
export const REPO_ROOT = resolve(PIPELINE_DIR, '..', '..', '..');
export const MANIFEST_PATH = resolve(PIPELINE_DIR, 'scenarios_manifest.json');

export function loadManifest(path = MANIFEST_PATH) {
  const raw = readFileSync(path, 'utf8');
  const parsed = JSON.parse(raw);
  if (!Array.isArray(parsed.scenarios) || parsed.scenarios.length === 0) {
    throw new Error(`Manifest ${path} enthaelt keine Szenarien.`);
  }
  return parsed;
}

export function listScenarios(path = MANIFEST_PATH) {
  return loadManifest(path).scenarios;
}

export function getScenario(scenarioId, path = MANIFEST_PATH) {
  const scenarios = listScenarios(path);
  const hit = scenarios.find(
    (sc) => sc.id === scenarioId || (Array.isArray(sc.dbSeedSlugs) && sc.dbSeedSlugs.includes(scenarioId))
  );
  if (!hit) {
    throw new Error(
      `Unbekanntes Szenario "${scenarioId}". Verfuegbar: ${scenarios.map((s) => s.id).join(', ')}`
    );
  }
  return hit;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const flag = process.argv[2] ?? '--list';
  if (flag === '--scenario' && process.argv[3]) {
    console.log(JSON.stringify(getScenario(process.argv[3]), null, 2));
  } else {
    console.log(
      JSON.stringify(
        listScenarios().map((s) => ({
          id: s.id,
          title: s.title,
          steps: s.steps.length,
          outputFile: s.outputFile,
        })),
        null,
        2
      )
    );
  }
}
