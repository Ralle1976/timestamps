/**
 * Darstellungshelfer der BMF-Pauschalen: deutsche Datumsangabe im Hinweistext,
 * Jahresspanne, Betraege und die Suche nach Land oder Stadt.
 */
import type {
  BmfAktualitaetInfo,
  BmfAktualitaetZeitraum,
  BmfPauschaleLand,
  BmfVersionInfo,
} from '../../services/bmfService';
import { formatDate, formatDateTime } from '../../utils';

const ISO_DATUM = /\b(\d{4})-(\d{2})-(\d{2})\b/g;

/** Der Server nennt ISO-Daten im Hinweistext (wortgleich zum Export); angezeigt wird das deutsche Format. */
export function formatiereDatumsangaben(text: string): string {
  return text.replace(ISO_DATUM, '$3.$2.$1');
}

/** "2027" oder "2026–2027", wenn der Zeitraum ueber die Jahresgrenze geht. */
export function jahresLabel(aktualitaet: BmfAktualitaetZeitraum): string {
  const erstes = aktualitaet.jahre[0]?.bezugsjahr ?? aktualitaet.bezugsjahr;
  const letztes = aktualitaet.bezugsjahr;
  return erstes === letztes ? String(letztes) : `${erstes}–${letztes}`;
}

/** "52.00" -> "52,00"; die Einheit steht in der Spaltenueberschrift. */
export function formatBetrag(wert: string): string {
  return wert.replace('.', ',');
}

/** "ss" findet auch "ß": beide Seiten werden gleich verglichen. */
const suchnorm = (text: string) => text.trim().toLowerCase().replace(/ß/g, 'ss');

/** Suche nach Land oder Stadt; Gross-/Kleinschreibung, ß/ss und Leerzeichen am Rand spielen keine Rolle. */
export function filterPauschalen(pauschalen: BmfPauschaleLand[], suche: string): BmfPauschaleLand[] {
  const nadel = suchnorm(suche);
  if (!nadel) return pauschalen;
  return pauschalen.filter((satz) => suchnorm(`${satz.land} ${satz.stadt ?? ''}`).includes(nadel));
}

/**
 * Neuestes Jahr zuerst: das Folgejahr und die geladenen Staende, mindestens die letzten drei.
 * Das gewaehlte Jahr gehoert immer dazu, auch wenn sein Stand noch geladen wird.
 */
export function jahresAuswahl(versionen: BmfVersionInfo[], jahr: number): number[] {
  const geladen = versionen.map((version) => Number(version.gueltig_ab.slice(0, 4)));
  const hoechstes = Math.max(new Date().getFullYear() + 1, ...geladen, jahr);
  const erstes = Math.min(hoechstes - 3, ...geladen, jahr);
  return Array.from({ length: hoechstes - erstes + 1 }, (_, index) => hoechstes - index);
}

/** Der Zustand wechselt nur an Stichtagen: aufeinanderfolgende Abschnitte desselben Stands sind einer. */
export function verdichteAbschnitte(abschnitte: BmfAktualitaetInfo[]): BmfAktualitaetInfo[] {
  return abschnitte.filter(
    (abschnitt, index) => abschnitt.kennung !== abschnitte[index - 1]?.kennung
  );
}

/** Formatiert einen ISO-Pruefzeitpunkt: mit Uhrzeit falls vorhanden, sonst nur Datum. */
export function formatPruefzeitpunkt(wert: string | null | undefined): string | null {
  if (!wert) return null;
  return wert.includes('T') ? formatDateTime(wert) : formatDate(wert);
}

/** Erlaubt nur http(s)-Quellen fuer externe Verifizierungslinks. */
export function sichereQuelleUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  const bereinigt = url.trim();
  return /^https?:\/\//i.test(bereinigt) ? bereinigt : null;
}

/** Kompakter Hostname einer URL fuer den Link-Hinweis (ohne Protokoll/Pfad). */
export function quelleHostname(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '');
  } catch {
    return 'bundesfinanzministerium.de';
  }
}

export interface BmfSchnellVergleichEintrag {
  code: 'DE' | 'AT' | 'CH' | 'FR';
  label: string;
  primary: BmfPauschaleLand;
  varianten: BmfPauschaleLand[];
}

const SCHNELLVERGLEICH_LAENDER: { code: 'DE' | 'AT' | 'CH' | 'FR'; label: string }[] = [
  { code: 'DE', label: 'Deutschland' },
  { code: 'AT', label: 'Österreich' },
  { code: 'CH', label: 'Schweiz' },
  { code: 'FR', label: 'Frankreich' },
];

/** Stellt DE / AT / CH / FR (inkl. Staedte-Varianten wie Bern, Genf, Paris) fuer den Schnell-Vergleich zusammen. */
export function schnellVergleichLaender(
  pauschalen: BmfPauschaleLand[]
): BmfSchnellVergleichEintrag[] {
  const ergebnis: BmfSchnellVergleichEintrag[] = [];
  for (const { code, label } of SCHNELLVERGLEICH_LAENDER) {
    const treffer = pauschalen.filter(
      (satz) => satz.code === code || satz.code.startsWith(`${code}-`)
    );
    if (treffer.length === 0) continue;
    const primary = treffer.find((satz) => satz.code === code) ?? treffer[0];
    const varianten = treffer.filter((satz) => satz.code !== primary.code);
    ergebnis.push({ code, label, primary, varianten });
  }
  return ergebnis;
}
