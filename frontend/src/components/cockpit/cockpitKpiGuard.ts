/**
 * Form der KPI-Antwort des Cockpits. CockpitKpiBlock liest jede Gruppe direkt an — eine Teil-Antwort
 * (leeres Objekt, alte Version, Fehlerseite als JSON) soll den Render nicht abreißen.
 */
import type { CockpitKpi } from '../../types';

type KpiGruppe = 'mitarbeiter' | 'heute' | 'antraege' | 'korrekturen' | 'monatsabschluss' | 'audit' | 'urlaub' | 'export' | 'hinweise';

/** Felder, die der KPI-Block aus den Gruppen liest. */
const GELESENE_FELDER: { [K in KpiGruppe]: readonly (keyof CockpitKpi[K])[] } = {
  mitarbeiter: ['gesamt', 'aktiv', 'heute_im_dienst', 'heute_offen'],
  heute: ['gekommen', 'gegangen', 'offene_schichten'],
  antraege: ['offen', 'krank'],
  korrekturen: ['offen', 'rueckfrage'],
  monatsabschluss: ['stufe', 'stufe_nummer', 'abgeschlossen', 'gesamt'],
  audit: ['integritaet_prozent', 'eintraege'],
  urlaub: ['offene_antraege_tage', 'resturlaub_tage'],
  export: ['gesperrt', 'letzter_lauf'],
  hinweise: ['offen'],
};

export function istVollstaendig(kpi: CockpitKpi | null): kpi is CockpitKpi {
  if (!kpi || typeof kpi.stand !== 'string' || typeof kpi.ueberstunden_stunden !== 'number' || !Array.isArray(kpi.fehler)) {
    return false;
  }
  // stufe ist das einzige Feld, an dem ein Methodenaufruf hängt.
  if (typeof kpi.monatsabschluss?.stufe !== 'string') return false;
  return (Object.keys(GELESENE_FELDER) as KpiGruppe[]).every((gruppe) => {
    const teil = kpi[gruppe] as unknown as Record<string, unknown>;
    return typeof teil === 'object' && teil !== null && GELESENE_FELDER[gruppe].every((feld) => teil[feld] !== undefined);
  });
}
