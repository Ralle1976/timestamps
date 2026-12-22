/**
 * Tab "Konten (+/-)" of the employee drawer: ledger and balance for overtime
 * (hours) and vacation (days), booking and GoBD storno. Loads all sources
 * together, so a year change never mixes the figures of two years.
 */
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { PlusCircle } from 'lucide-react';
import { Button, InlineAlert, Spinner } from '../common';
import {
  createArbeitszeitkontoBewegung,
  createUrlaubBewegung,
  getArbeitszeitkontoUebersicht,
  getErrorMessage,
  listUrlaubBewegungen,
  stornoArbeitszeitkontoBewegung,
  stornoUrlaubBewegung,
} from '../../services';
import type {
  ArbeitszeitkontoUebersicht,
  KontoBewegung,
  MitarbeiterSummary,
} from '../../services';
import { fetchKontoStandOrError } from '../../pages/urlaubskontoUtils';
import type { UrlaubStandErgebnis } from '../../pages/urlaubskontoUtils';
import { cn } from '../../utils';
import { heuteString } from '../../utils/planung';
import {
  getBewegungPlaceholder,
  validateKontoBewegungInput,
} from '../../utils/kontoBewegungValidation';
import { fmtDeNum } from './kontoFormat';
import { MitarbeiterKontoLedger } from './MitarbeiterKontoLedger';
import { MitarbeiterUrlaubStand } from './MitarbeiterUrlaubStand';

interface Props {
  employee: MitarbeiterSummary;
  /** The tab is selected; without it nothing is loaded or rendered. */
  aktiv: boolean;
  canBookAccounts: boolean;
  setFehler: (fehler: string | null) => void;
  setHinweis: (hinweis: string | null) => void;
}

export const MitarbeiterKontenTab: React.FC<Props> = ({
  employee,
  aktiv,
  canBookAccounts,
  setFehler,
  setHinweis,
}) => {
  const [kontoJahr, setKontoJahr] = useState(new Date().getFullYear());
  const [kontoTyp, setKontoTyp] = useState<'ueberstunden' | 'urlaub'>('ueberstunden');
  const [azkUebersicht, setAzkUebersicht] = useState<ArbeitszeitkontoUebersicht | null>(null);
  const [urlaubBew, setUrlaubBew] = useState<KontoBewegung[]>([]);
  const [urlaubStand, setUrlaubStand] = useState<UrlaubStandErgebnis | undefined>(undefined);
  const [loadingKonten, setLoadingKonten] = useState(false);
  const [vorgangsart, setVorgangsart] = useState<'auszahlung' | 'korrektur' | 'uebertrag' | 'verfall'>('auszahlung');
  const [betragStr, setBetragStr] = useState('');
  const [gueltigAm, setGueltigAm] = useState(heuteString());
  const [periodeMonat, setPeriodeMonat] = useState<string>(String(new Date().getMonth() + 1));
  const [kontoGrund, setKontoGrund] = useState('');
  const [bookingKonto, setBookingKonto] = useState(false);
  // Buchungsfehler stehen am Formular: Auf dem Smartphone liegt der Fehlerbereich oben im
  // Drawer außerhalb des Sichtbereichs, solange das Formular eingeblendet ist.
  const [formularFehler, setFormularFehler] = useState<string | null>(null);
  const [stornoTargetId, setStornoTargetId] = useState<string | null>(null);
  const [stornoGrund, setStornoGrund] = useState('');

  // Only the newest request may apply: a fast year change must not mix two years.
  const ladeFolge = useRef(0);
  const ladeKonten = useCallback(async () => {
    const folge = ++ladeFolge.current;
    setLoadingKonten(true);
    try {
      const [azk, urlaub, stand] = await Promise.all([
        getArbeitszeitkontoUebersicht({ user_id: employee.id, jahr: kontoJahr }),
        listUrlaubBewegungen({ user_id: employee.id, jahr: kontoJahr }),
        fetchKontoStandOrError(employee.id, kontoJahr),
      ]);
      if (folge !== ladeFolge.current) return;
      setAzkUebersicht(azk);
      setUrlaubBew(urlaub);
      setUrlaubStand(stand);
    } catch (err) {
      if (folge === ladeFolge.current) setFehler(getErrorMessage(err));
    } finally {
      if (folge === ladeFolge.current) setLoadingKonten(false);
    }
  }, [employee.id, kontoJahr, setFehler]);

  useEffect(() => {
    if (aktiv) void ladeKonten();
  }, [aktiv, ladeKonten]);

  // Der Drawer bleibt eingehängt: ein Fehler eines anderen Mitarbeiters oder Jahres gehört
  // nicht in dieses Formular.
  useEffect(() => {
    setFormularFehler(null);
  }, [employee.id, kontoJahr]);

  const handleBookBewegung = async (e: React.FormEvent) => {
    e.preventDefault();
    const betragNum = Number(betragStr.trim().replace(',', '.'));
    const effectiveArt =
      kontoTyp === 'ueberstunden' && vorgangsart !== 'korrektur' ? 'auszahlung' : vorgangsart;
    const validationError = validateKontoBewegungInput({
      vorgangsart: effectiveArt,
      betragNum,
      kontoTyp,
      verfuegbarerSaldo:
        kontoTyp === 'ueberstunden' && azkUebersicht
          ? Number(azkUebersicht.aktueller_saldo_stunden)
          : null,
    });
    if (validationError) {
      setFormularFehler(validationError);
      return;
    }
    if (kontoGrund.trim().length < 3) {
      setFormularFehler('Bitte eine Begründung mit mindestens 3 Zeichen angeben.');
      return;
    }
    setBookingKonto(true);
    setFormularFehler(null);
    setFehler(null);
    setHinweis(null);
    try {
      const monatNum = periodeMonat ? Number(periodeMonat) : undefined;
      if (kontoTyp === 'ueberstunden') {
        await createArbeitszeitkontoBewegung({
          user_id: employee.id,
          vorgangsart: effectiveArt === 'korrektur' ? 'korrektur' : 'auszahlung',
          betrag: betragNum,
          gueltig_am: gueltigAm,
          periode_jahr: Number(gueltigAm.slice(0, 4)) || kontoJahr,
          periode_monat: monatNum,
          grund: kontoGrund.trim(),
        });
      } else {
        await createUrlaubBewegung({
          user_id: employee.id,
          vorgangsart: effectiveArt,
          betrag: betragNum,
          gueltig_am: gueltigAm,
          periode_jahr: Number(gueltigAm.slice(0, 4)) || kontoJahr,
          periode_monat: monatNum,
          grund: kontoGrund.trim(),
        });
      }
      setBetragStr('');
      setKontoGrund('');
      setHinweis('Konto-Bewegung GoBD-konform gebucht.');
      await ladeKonten();
    } catch (err) {
      setFormularFehler(getErrorMessage(err));
    } finally {
      setBookingKonto(false);
    }
  };

  const handleStorno = async (bewegung: KontoBewegung) => {
    if (stornoGrund.trim().length < 3) {
      setFehler('Storno-Begründung muss mindestens 3 Zeichen haben.');
      return;
    }
    setBookingKonto(true);
    setFehler(null);
    try {
      if (bewegung.konto_typ === 'ueberstunden') {
        await stornoArbeitszeitkontoBewegung(bewegung.id, stornoGrund.trim());
      } else {
        await stornoUrlaubBewegung(bewegung.id, stornoGrund.trim());
      }
      setStornoTargetId(null);
      setStornoGrund('');
      setHinweis('Gegenbuchung (Storno) verbucht.');
      await ladeKonten();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBookingKonto(false);
    }
  };

  const aktivStornierteIds = new Set(
    [...(azkUebersicht?.bewegungen ?? []), ...urlaubBew]
      .map((b) => b.storniert_bewegung_id)
      .filter((id): id is string => Boolean(id))
  );

  if (!aktiv) return null;

  return (
    <div className="space-y-5" data-testid="drawer-konten-tab">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <button
            type="button"
            aria-pressed={kontoTyp === 'ueberstunden'}
            onClick={() => {
              setKontoTyp('ueberstunden');
              if (vorgangsart === 'uebertrag' || vorgangsart === 'verfall') {
                setVorgangsart('auszahlung');
              }
              setFehler(null);
              setFormularFehler(null);
            }}
            className={cn(
              'min-h-[40px] rounded-md px-3 py-1.5 text-sm font-medium',
              kontoTyp === 'ueberstunden'
                ? 'bg-primary-600 text-primary-contrast'
                : 'border border-ink-border bg-surface text-ink'
            )}
          >
            Überstundenkonto (Std)
          </button>
          <button
            type="button"
            aria-pressed={kontoTyp === 'urlaub'}
            onClick={() => {
              setKontoTyp('urlaub');
              setFehler(null);
              setFormularFehler(null);
            }}
            className={cn(
              'min-h-[40px] rounded-md px-3 py-1.5 text-sm font-medium',
              kontoTyp === 'urlaub'
                ? 'bg-primary-600 text-primary-contrast'
                : 'border border-ink-border bg-surface text-ink'
            )}
          >
            Urlaubskonto (Tage)
          </button>
        </div>
        <div className="flex items-center gap-2">
          <label htmlFor="drawer-konto-jahr" className="text-xs font-medium text-ink">Jahr:</label>
          <input
            id="drawer-konto-jahr"
            type="number"
            min={2020}
            max={2100}
            value={kontoJahr}
            onChange={(e) => setKontoJahr(Number(e.target.value) || new Date().getFullYear())}
            className="w-24 min-h-[40px] rounded-md border border-ink-border bg-surface px-2.5 py-1 text-sm text-ink"
          />
        </div>
      </div>

      {loadingKonten ? (
        <Spinner size="md" className="py-8" />
      ) : (
        <>
          {kontoTyp === 'ueberstunden' && azkUebersicht && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-lg border border-ink-border bg-surface-sunken p-3">
                <div className="text-xs text-ink-muted">Soll gesamt</div>
                <div className="mt-1 font-mono text-lg font-semibold tabular-nums text-ink">
                  {fmtDeNum(azkUebersicht.soll_stunden_gesamt)} Std
                </div>
              </div>
              <div className="rounded-lg border border-ink-border bg-surface-sunken p-3">
                <div className="text-xs text-ink-muted">Ist gesamt</div>
                <div className="mt-1 font-mono text-lg font-semibold tabular-nums text-ink">
                  {fmtDeNum(azkUebersicht.ist_stunden_gesamt)} Std
                </div>
              </div>
              <div className="rounded-lg border border-ink-border bg-surface-sunken p-3">
                <div className="text-xs text-ink-muted">Bewegungen (+/-)</div>
                <div className="mt-1 font-mono text-lg font-semibold tabular-nums text-ink">
                  {fmtDeNum(azkUebersicht.bewegungen_summe_stunden, 2, true)} Std
                </div>
              </div>
              <div className="rounded-lg border border-primary-600/40 bg-surface-sunken p-3">
                <div className="text-xs text-ink-muted">Aktueller Saldo</div>
                <div className="mt-1 font-mono text-lg font-semibold tabular-nums text-primary-ink">
                  {fmtDeNum(azkUebersicht.aktueller_saldo_stunden)} Std
                </div>
              </div>
            </div>
          )}

          {kontoTyp === 'urlaub' && (
            <MitarbeiterUrlaubStand stand={urlaubStand?.stand ?? null} fehler={urlaubStand?.fehler || null} />
          )}

          {canBookAccounts && (
            <form onSubmit={handleBookBewegung} className="space-y-3 rounded-lg border border-ink-border p-4">
              <div className="flex items-center justify-between gap-2">
                <h4 className="flex items-center gap-1.5 font-semibold text-ink">
                  <PlusCircle className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                  Bewegung buchen (+ Gutschrift / - Auszahlung bzw. Abzug)
                </h4>
                <span className="text-xs text-ink-muted">GoBD-fest</span>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div>
                  <label htmlFor="drawer-konto-vorgangsart" className="mb-1 block text-xs font-medium text-ink">Vorgangsart</label>
                  <select
                    id="drawer-konto-vorgangsart"
                    value={vorgangsart}
                    onChange={(e) => {
                      setVorgangsart(e.target.value as typeof vorgangsart);
                      setFehler(null);
                      setFormularFehler(null);
                    }}
                    className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                  >
                    <option value="auszahlung">Auszahlung (-)</option>
                    <option value="korrektur">Korrektur (+/-)</option>
                    {kontoTyp === 'urlaub' && <option value="uebertrag">Übertrag (+)</option>}
                    {kontoTyp === 'urlaub' && <option value="verfall">Verfall (-)</option>}
                  </select>
                </div>
                <div>
                  <label htmlFor="drawer-konto-betrag" className="mb-1 block text-xs font-medium text-ink">
                    Betrag ({kontoTyp === 'ueberstunden' ? 'Std +/-' : 'Tage +/-'}) *
                  </label>
                  <input
                    id="drawer-konto-betrag"
                    type="text"
                    required
                    value={betragStr}
                    onChange={(e) => setBetragStr(e.target.value)}
                    placeholder={getBewegungPlaceholder(vorgangsart, kontoTyp)}
                    className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 font-mono text-sm text-ink"
                  />
                </div>
                <div>
                  <label htmlFor="drawer-konto-gueltig-am" className="mb-1 block text-xs font-medium text-ink">Gültig am</label>
                  <input
                    id="drawer-konto-gueltig-am"
                    type="date"
                    required
                    value={gueltigAm}
                    onChange={(e) => setGueltigAm(e.target.value)}
                    className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                  />
                </div>
                <div>
                  <label htmlFor="drawer-konto-monat" className="mb-1 block text-xs font-medium text-ink">Periode Monat (für Lohn-Sperrprüfung)</label>
                  <select
                    id="drawer-konto-monat"
                    value={periodeMonat}
                    onChange={(e) => setPeriodeMonat(e.target.value)}
                    className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                  >
                    <option value="">Ohne Monatsbindung</option>
                    {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
                      <option key={m} value={String(m)}>
                        Monat {String(m).padStart(2, '0')}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="sm:col-span-2">
                  <label htmlFor="drawer-konto-grund" className="mb-1 block text-xs font-medium text-ink">Begründung *</label>
                  <input
                    id="drawer-konto-grund"
                    type="text"
                    required
                    minLength={3}
                    value={kontoGrund}
                    onChange={(e) => setKontoGrund(e.target.value)}
                    placeholder="z. B. Überstundenauszahlung laut Lohnabrechnung 06/2026"
                    className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                  />
                </div>
              </div>
              <div className="flex justify-end">
                <Button type="submit" isLoading={bookingKonto}>
                  Bewegung verbuchen
                </Button>
              </div>
              {formularFehler && (
                <InlineAlert variant="danger" title="Fehler">{formularFehler}</InlineAlert>
              )}
            </form>
          )}

          <MitarbeiterKontoLedger
            rows={kontoTyp === 'ueberstunden' ? azkUebersicht?.bewegungen ?? [] : urlaubBew}
            einheit={kontoTyp === 'ueberstunden' ? 'Std' : 'Tage'}
            jahr={kontoJahr}
            canBookAccounts={canBookAccounts}
            stornierteIds={aktivStornierteIds}
            stornoTargetId={stornoTargetId}
            stornoGrund={stornoGrund}
            onStartStorno={(id) => {
              setStornoTargetId(id);
              setStornoGrund('');
            }}
            onStornoGrundChange={setStornoGrund}
            onConfirmStorno={(b) => void handleStorno(b)}
            onCancelStorno={() => setStornoTargetId(null)}
          />
        </>
      )}
    </div>
  );
};
