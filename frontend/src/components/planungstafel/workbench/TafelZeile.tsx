/**
 * Eine Spur der Tafel (Planer 2.0): Kopf mit Auswahl-Haken, optional
 * Wochensummen, Tageszellen mit Einsatz-Chips, Fehlzeit und Tages-Auslastung.
 * Die Kolonne ist ein Aggregat: ihre Zellen zeigen je Mitglied ein Mini-Chip.
 */
import { memo } from 'react';
import { AlertTriangle } from 'lucide-react';
import type { KonfliktOut, EinsatzOut, Slot } from '../../../services/planungstafelService';
import AuslastungsBalken from './AuslastungsBalken';
import { auslastung, summeAuslastung, tagesSumme, type Auslastung } from './auslastung';
import { ERSATZ_KONFLIKTE } from './ersatzKonflikte';
import { KEINE_BADGE_LISTE, type TafelBadge as BadgeWert } from './hinweise';
import { isoWochentag, tagMonat, wochentag } from './kalenderRaster';
import { SLOT_BUCHSTABE } from './schichtZeiten';
import TafelBadge from './TafelBadge';
import Chip, { Fehlzeit, KolonneChips, MonatBaender } from './TafelChip';
import { SPUR_ICON, type Spur } from './spuren';
import { BAENDER, SLOT_BADGE, SPUR_KOPF, type TafelDaten, type ZellAktionen } from './tafelTypen';
import { zellSchluessel } from './zuweisung';
import type { ZellMark } from './zuweisungVorschau';

interface Props {
  spur: Spur;
  daten: TafelDaten;
  spurGewaehlt: boolean;
  /** Gewaehlte Zellen der laufenden Zuweisung (zellSchluessel). */
  auswahl: Set<string>;
  /** Konflikt-Vorschau je Zelle. */
  vorschau: Map<string, ZellMark>;
  /** Badges der Einsätze — im Chip eine Zeile, im Band neben das Konfliktdreieck. */
  badges: Map<string, BadgeWert[]>;
  /** Vorschau-Chip in gewaehlten Zellen: Schicht und Auftragsname. */
  geist: { slot: Slot; label: string } | null;
  pinsel: { von: string; bis: string } | null;
  dropKey: string | null;
  aktionen: ZellAktionen;
}

/** Der Einsatz eines Konflikts — hart, auf einer Mitarbeiter-Zeile und durch einen anderen Mitarbeiter lösbar. */
function ersatzZiel(spur: Spur, konflikt: KonfliktOut): { einsatz: EinsatzOut; text: string } | null {
  if (spur.typ !== 'mitarbeiter' || konflikt.hart === false || !ERSATZ_KONFLIKTE.has(konflikt.typ)) return null;
  const einsatz = spur.zeile?.einsaetze.find((e) => e.datum === konflikt.datum && e.slot === konflikt.slot);
  return einsatz ? { einsatz, text: konflikt.text } : null;
}

function TafelZeile({
  spur, daten, spurGewaehlt, auswahl, vorschau, badges, geist, pinsel, dropKey, aktionen,
}: Props) {
  const { tage, wochen, feiertage, heute, horizont, mitKwSpalte } = daten;
  const eng = BAENDER[horizont];
  // Im Quartal markiert ein voller Strich den Wochenbeginn.
  const quartal = horizont === 'quartal';
  const Icon = SPUR_ICON[spur.typ];
  const blaetter = spur.zeile ? [spur.zeile] : spur.mitglieder;
  const bestand = new Map((spur.zeile?.konflikte ?? []).map((k) => [k.datum, k]));
  const kopfKey = `kopf|${spur.id}`;
  const summenForm = eng ? 'zahl' : 'kompakt';

  return (
    <tr>
      <th
        scope="row"
        data-spur={spur.id}
        data-zelle={kopfKey}
        onDragOver={aktionen.dragOver}
        onDragLeave={aktionen.dragLeave}
        onDrop={aktionen.drop}
        className={`${SPUR_KOPF} sticky left-0 z-10 border-r border-ink-border bg-surface px-2 py-1.5 text-left align-top ${dropKey === kopfKey ? 'ring-2 ring-inset ring-primary-600' : ''}`}
      >
        <div className="flex items-start gap-2">
          <input
            type="checkbox"
            checked={spurGewaehlt}
            onChange={() => aktionen.spurToggle(spur)}
            aria-label={`${spur.name} für Zuweisung wählen`}
            data-testid={`planer-spur-${spur.id}`}
            className="mt-1 h-4 w-4 shrink-0 accent-primary-600"
          />
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-1.5 text-sm font-semibold leading-5 text-ink">
              <Icon className="h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
              <span className="truncate" title={spur.name}>{spur.name}</span>
            </div>
            <div className="truncate text-[11px] leading-4 text-ink-muted" title={spur.untertitel}>
              {spur.untertitel}
            </div>
            <AuslastungsBalken
              className="mt-1"
              form={summenForm}
              label={`${spur.name} · Zeitraum`}
              {...summeAuslastung(blaetter, tage, feiertage)}
            />
          </div>
        </div>
      </th>

      {mitKwSpalte && wochen.map((w) => (
        <td key={`${w.jahr}-${w.kw}`} className="border-r border-ink-border px-1 py-1 align-top">
          <AuslastungsBalken
            form={summenForm}
            label={`${spur.name} · KW ${w.kw}`}
            {...summeAuslastung(blaetter, w.tage, feiertage)}
          />
        </td>
      ))}

      {tage.map((d) => {
        const wt = wochentag(d);
        const ruhetag = wt === 0 || wt === 6 || Boolean(feiertage[d]);
        const key = zellSchluessel(spur.id, d);
        const gewaehlt = auswahl.has(key);
        const mark = vorschau.get(key) ?? null;
        const konflikt = bestand.get(d);
        // Hart, Mitarbeiter-Zeile und durch einen anderen Mitarbeiter lösbar: Dreieck öffnet den Ersatz-Assistenten.
        const ersatz = konflikt ? ersatzZiel(spur, konflikt) : null;
        // Bänder (Monat/Quartal): je Typ ein Symbol neben das Dreieck — die Texte stehen im aria-label.
        const bandBadges: BadgeWert[] = [];
        if (eng && spur.zeile) {
          for (const e of spur.zeile.einsaetze) {
            if (e.datum !== d) continue;
            for (const b of badges.get(e.id) ?? []) {
              if (!bandBadges.some((x) => x.typ === b.typ)) bandBadges.push(b);
            }
          }
        }
        // Die Vorschau der laufenden Planung sagt mehr ueber diese Zelle als der alte Bestand.
        const hinweis: ZellMark | null = mark ?? (konflikt ? { hart: konflikt.hart !== false, text: konflikt.text } : null);
        const last = tagesLast(blaetter, d, feiertage);
        const hg = gewaehlt ? 'bg-primary-50'
          : d === heute ? 'bg-primary-50/60' : ruhetag ? 'bg-surface-sunken' : 'bg-surface';
        const rahmen = mark?.hart ? 'ring-2 ring-inset ring-danger-600'
          : mark ? 'ring-2 ring-inset ring-warning-500'
          : dropKey === key ? 'ring-2 ring-inset ring-primary-600'
          : gewaehlt ? 'ring-2 ring-inset ring-primary-500'
          : pinsel ? 'outline outline-2 outline-dashed outline-offset-[-2px] outline-primary-600' : '';
        return (
          <td
            key={d}
            data-spur={spur.id}
            data-datum={d}
            data-zelle={key}
            data-testid={`planer-zelle-${spur.id}-${d}`}
            onPointerDown={aktionen.down}
            onPointerMove={aktionen.move}
            onPointerUp={aktionen.up}
            onPointerCancel={aktionen.abbruch}
            onDragOver={aktionen.dragOver}
            onDragLeave={aktionen.dragLeave}
            onDrop={aktionen.drop}
            title={hinweis?.text}
            className={`h-[52px] cursor-pointer touch-pan-y select-none border-l ${quartal && isoWochentag(d) === 0 ? 'border-l-ink-border' : 'border-ink-border/60'} ${eng ? 'px-0.5' : 'px-1'} py-1 align-top ${hg} ${rahmen}`}
          >
            <div className="relative flex min-h-[44px] flex-col gap-0.5">
              <Fehlzeit spur={spur} datum={d} horizont={horizont} />
              {eng ? (
                <MonatBaender spur={spur} datum={d} geist={gewaehlt ? geist : null} daten={daten} last={last.status} aktionen={aktionen} />
              ) : (
                spur.zeile?.einsaetze
                  .filter((e) => e.datum === d)
                  .map((e) => (
                    <Chip
                      key={e.id} einsatz={e} spur={spur} daten={daten} last={last.status}
                      badges={badges.get(e.id) ?? KEINE_BADGE_LISTE} aktionen={aktionen}
                    />
                  ))
              )}
              {spur.typ === 'kolonne' && <KolonneChips spur={spur} datum={d} eng={eng} klick={aktionen.einsatzKlick} />}
              {!eng && gewaehlt && geist && (
                <span
                  className="flex w-full items-center gap-1 rounded-sm border border-dashed border-primary-600 bg-surface px-1 leading-[18px] text-ink"
                  data-testid={`planer-geist-${spur.id}-${d}`}
                >
                  <span className={`${SLOT_BADGE} border-primary-600 bg-primary-600 text-primary-contrast`} aria-hidden="true">
                    {SLOT_BUCHSTABE[geist.slot]}
                  </span>
                  <span className="truncate text-[11px]">{geist.label}</span>
                </span>
              )}
              {last.status !== 'frei' && (
                <AuslastungsBalken
                  className="mt-auto"
                  form={eng ? 'zahl' : 'tag'}
                  label={`${spur.name} · ${tagMonat(d)}`}
                  {...last}
                />
              )}
              {(hinweis || bandBadges.length > 0) && (
                <span className="absolute right-0.5 top-0 flex items-center gap-px">
                  {hinweis && !ersatz && (
                    <AlertTriangle
                      className={`h-3 w-3 ${hinweis.hart ? 'text-danger-600' : 'text-warning-600'}`}
                      role="img"
                      aria-label={`Konflikt: ${hinweis.text}`}
                    />
                  )}
                  {ersatz && (
                    <button
                      type="button"
                      // Wie der Einsatz-Chip: Das Dreieck gehört dem Konflikt, nicht der Zell-Auswahl.
                      data-chip
                      data-testid="planer-ersatz-zelle"
                      aria-label={`Konflikt: ${ersatz.text} — Ersatz suchen`}
                      title={`Konflikt: ${ersatz.text} — Ersatz suchen`}
                      onClick={() => aktionen.ersatzOeffnen?.(ersatz.einsatz)}
                      className="flex h-4 w-4 items-center justify-center rounded-sm text-danger-600 hover:brightness-95"
                    >
                      <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                    </button>
                  )}
                  {bandBadges.map((b) => <TafelBadge key={b.typ} badge={b} mitText={false} />)}
                </span>
              )}
            </div>
          </td>
        );
      })}
    </tr>
  );
}

function tagesLast(blaetter: Parameters<typeof summeAuslastung>[0], d: string, feiertage: Record<string, string>): Auslastung {
  return blaetter.length === 1 ? auslastung(blaetter[0], [d], feiertage) : tagesSumme(blaetter, d, feiertage);
}

export default memo(TafelZeile);
