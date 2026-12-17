/**
 * Kopf der Tafel (Planer 2.0): Kalenderwochen, Tage mit Feiertags- und
 * Monatsname sowie Heute-Marke, darunter die Team-Auslastung je Tag und
 * Woche. Zwei Zeilen, beide beim Scrollen stehenbleibend. Im Quartal ist
 * die Tagesspalte schmaler als „Mo 14.“: Es stehen Tageszahl, am Montag
 * die Kalenderwoche und am Monatsanfang der Monat.
 */
import type { ZeileOut } from '../../../services/planungstafelService';
import AuslastungsBalken from './AuslastungsBalken';
import { summeAuslastung, tagesSumme } from './auslastung';
import {
  ISO_WOCHENTAG_KURZ, addTage, isoKalenderwoche, isoWochentag, monatKurz, tagKurz, tagMonatJahr, wochentag,
} from './kalenderRaster';
import { BAENDER, SPUR_KOPF, type TafelDaten } from './tafelTypen';

const KOPF = 'sticky z-20 border-b border-ink-border';

export default function TafelKopf({ daten, blatt }: { daten: TafelDaten; blatt: ZeileOut[] }) {
  const { tage, wochen, feiertage, mitKwSpalte, heute, horizont } = daten;
  const quartal = horizont === 'quartal';
  const kwBreite = BAENDER[horizont] ? 'w-[40px]' : 'w-[44px]';
  const summenForm = BAENDER[horizont] ? 'zahl' : 'kompakt';

  return (
    <thead>
      <tr className="h-8">
        <th
          rowSpan={2}
          scope="col"
          className={`${SPUR_KOPF} sticky left-0 top-0 z-30 border-b border-r border-ink-border bg-surface-sunken px-3 text-left align-bottom text-[11px] font-semibold uppercase tracking-wide text-ink-muted`}
        >
          Ressource
        </th>
        {mitKwSpalte && wochen.map((w) => (
          <th
            key={`${w.jahr}-${w.kw}`}
            scope="col"
            title={`Kalenderwoche ${w.kw}`}
            className={`${KOPF} top-0 ${kwBreite} bg-surface-sunken px-0.5 text-center text-[11px] font-semibold leading-8 text-ink`}
          >
            KW {w.kw}
          </th>
        ))}
        {tage.map((d) => {
          const wt = wochentag(d);
          const ruhetag = wt === 0 || wt === 6 || Boolean(feiertage[d]);
          const istHeute = d === heute;
          const monatsstart = horizont !== 'monat' && (d === daten.start || d.endsWith('-01'));
          // Montage tragen die Kalenderwoche, solange die Schrift keinen Monatsnamen kreuzt.
          const kwAmMontag = quartal && isoWochentag(d) === 0
            && !monatsstart && !addTage(d, 1).endsWith('-01') && !addTage(d, -1).endsWith('-01');
          const zeile2 = quartal
            ? (monatsstart ? monatKurz(d) : kwAmMontag ? `KW ${isoKalenderwoche(d).kw}` : '')
            : feiertage[d] ?? (monatsstart ? monatKurz(d) : '');
          return (
            <th
              key={d}
              scope="col"
              aria-current={istHeute ? 'date' : undefined}
              aria-label={quartal ? `${ISO_WOCHENTAG_KURZ[isoWochentag(d)]} ${tagMonatJahr(d)}` : undefined}
              title={quartal && feiertage[d] ? feiertage[d] : undefined}
              className={`${KOPF} top-0 ${quartal ? 'px-0.5' : 'px-1'} text-center ${istHeute ? 'bg-primary-50' : ruhetag ? 'bg-surface-sunken' : 'bg-surface'}`}
            >
              <div className="text-xs font-semibold leading-4 text-ink">
                {quartal ? Number(d.slice(8)) : `${ISO_WOCHENTAG_KURZ[isoWochentag(d)]} ${tagKurz(d)}`}
              </div>
              <div className={quartal ? 'whitespace-nowrap text-left text-[11px] font-semibold leading-4 text-ink-muted' : 'truncate text-[11px] leading-4 text-ink-muted'}>
                {zeile2}
              </div>
              {istHeute && <span className={`absolute bottom-0 h-[3px] bg-primary-600 ${quartal ? 'inset-x-0' : 'inset-x-1'}`} aria-hidden="true" />}
            </th>
          );
        })}
      </tr>
      <tr className="h-6">
        {mitKwSpalte && wochen.map((w) => (
          <th key={`${w.jahr}-${w.kw}`} scope="col" className={`${KOPF} top-8 ${kwBreite} bg-surface-sunken px-0.5 text-center`}>
            <AuslastungsBalken
              form={summenForm}
              label={`Team · KW ${w.kw}`}
              {...summeAuslastung(blatt, w.tage, feiertage)}
            />
          </th>
        ))}
        {tage.map((d) => (
          <th key={d} scope="col" className={`${KOPF} top-8 ${quartal ? 'px-0.5' : 'px-1'} text-center ${wochenende(d) ? 'bg-surface-sunken' : 'bg-surface'}`}>
            <AuslastungsBalken
              form={quartal ? 'balken' : summenForm}
              label={`Team · ${d}`}
              {...tagesSumme(blatt, d, feiertage)}
            />
          </th>
        ))}
      </tr>
    </thead>
  );
}

function wochenende(iso: string): boolean {
  const wt = wochentag(iso);
  return wt === 0 || wt === 6;
}
