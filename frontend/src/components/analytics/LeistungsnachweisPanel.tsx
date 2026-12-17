/**
 * Leistungsnachweis: Soll/Ist je Auftrag mit VMA und Uebernachtung.
 * Der Stand der BMF-Pauschalen des Zeitraums steht als Hinweis ueber der
 * Auswertung; vor jedem Export prueft das Panel ihn noch einmal.
 */

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown, ChevronUp, Download, FileSpreadsheet, FileText, Printer } from 'lucide-react';
import toast from 'react-hot-toast';
import { ErrorBanner, Spinner } from '../common';
import { BmfPauschalenTabelle, BmfStatusBanner, warneBmfVorExport } from '../bmf';
import { EfzgHinweisSlot } from './EfzgHinweisSlot';
import {
  fetchArbeitsnachweis,
  fetchBmfPauschalen,
  fetchLeistungsnachweis,
  fetchLeistungsnachweisMitarbeiter,
  getErrorMessage,
  savePortfolioExport,
  type ArbeitsnachweisResponse,
  type BmfPauschaleLand,
  type LeistungsnachweisMitarbeiterResponse,
  type LeistungsnachweisResponse,
} from '../../services';
import { LeistungsnachweisMitarbeiterListe } from './LeistungsnachweisMitarbeiterListe';
import { formatSaldo, formatStunden } from '../../utils/analytics';
import { useAuth } from '../../hooks/useAuth';
import { LeistungsnachweisAuftragCard } from './LeistungsnachweisAuftragCard';
import { LeistungsnachweisDiagramm } from './LeistungsnachweisDiagramm';
import {
  LeistungsnachweisFilter,
  type LeistungsnachweisAenderung,
  type LeistungsnachweisFilterWerte,
} from './LeistungsnachweisFilter';
import { LeistungsnachweisSummen } from './LeistungsnachweisSummen';

interface Props {
  initialAuftragId?: string;
  canExport?: boolean;
}

function localIso(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export const LeistungsnachweisPanel: React.FC<Props> = ({
  initialAuftragId = '',
  canExport = true,
}) => {
  const [filter, setFilter] = useState<LeistungsnachweisFilterWerte>(() => {
    const heute = new Date();
    return {
      von: localIso(new Date(heute.getFullYear(), heute.getMonth(), 1)),
      bis: localIso(heute),
      bereich: 'laufend',
      modus: 'detail',
    };
  });
  const [auftragId, setAuftragId] = useState(initialAuftragId);
  const [userId, setUserId] = useState('');
  const [perspektive, setPerspektive] = useState<'auftrag' | 'mitarbeiter'>('auftrag');
  const [daten, setDaten] = useState<LeistungsnachweisResponse | null>(null);
  const [maDaten, setMaDaten] = useState<LeistungsnachweisMitarbeiterResponse | null>(null);
  const [arbeitsnachweis, setArbeitsnachweis] = useState<ArbeitsnachweisResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);
  const [zeigeLaender, setZeigeLaender] = useState(false);
  const [laender, setLaender] = useState<BmfPauschaleLand[] | null>(null);
  const { isAdmin } = useAuth();
  // zwei schnelle Filterwechsel: nur die Antwort der juengsten Anfrage darf
  // Daten, Fehler und Loading-Status setzen (Muster wie BmfPauschalenCard)
  const ladeNummer = useRef(0);

  useEffect(() => {
    if (initialAuftragId) setAuftragId(initialAuftragId);
  }, [initialAuftragId]);

  const query = useMemo(
    () => ({
      von_datum: filter.von,
      bis_datum: filter.bis,
      bereich: filter.bereich,
      modus: filter.modus,
      ...(auftragId ? { auftrag_id: auftragId } : {}),
      ...(userId ? { user_id: userId } : {}),
    }),
    [filter, auftragId, userId]
  );

  const anQuery = useMemo(
    () => ({
      von_datum: filter.von,
      bis_datum: filter.bis,
      ...(userId ? { user_id: userId } : {}),
    }),
    [filter.von, filter.bis, userId],
  );

  const laden = useCallback(async () => {
    const nummer = ++ladeNummer.current;
    setLoading(true);
    setError(null);
    try {
      const anPromise =
        typeof fetchArbeitsnachweis === 'function'
          ? fetchArbeitsnachweis(anQuery)
              .then((res) =>
                res && typeof res === 'object' && 'zeitraum' in res && 'summe' in res ? res : null
              )
              .catch(() => null)
          : Promise.resolve(null);
      if (perspektive === 'mitarbeiter') {
        const [antwort, anAntwort] = await Promise.all([
          fetchLeistungsnachweisMitarbeiter({ ...query, perspektive: 'mitarbeiter' }),
          anPromise,
        ]);
        if (nummer !== ladeNummer.current) return;
        setMaDaten(antwort);
        setArbeitsnachweis(anAntwort);
      } else {
        const [antwort, anAntwort] = await Promise.all([
          fetchLeistungsnachweis({ ...query, perspektive: 'auftrag' }),
          anPromise,
        ]);
        if (nummer !== ladeNummer.current) return;
        setDaten(antwort);
        setArbeitsnachweis(anAntwort);
      }
    } catch (err) {
      if (nummer === ladeNummer.current) setError(getErrorMessage(err));
    } finally {
      if (nummer === ladeNummer.current) setLoading(false);
    }
  }, [query, anQuery, perspektive]);

  useEffect(() => {
    void laden();
  }, [laden]);

  // die Tabelle gehoert zum Ende des Zeitraums - derselbe Stand wie der Hinweis darueber
  useEffect(() => {
    if (!zeigeLaender) return;
    let ueberholt = false;
    fetchBmfPauschalen(filter.bis)
      .then((stand) => {
        if (!ueberholt) setLaender(stand.pauschalen);
      })
      .catch((err) => {
        if (ueberholt) return;
        setZeigeLaender(false);
        toast.error(getErrorMessage(err));
      });
    return () => {
      ueberholt = true;
    };
  }, [zeigeLaender, filter.bis]);

  const aendern = (aenderung: LeistungsnachweisAenderung) => {
    const { auftragId: auftrag, userId: user, ...werte } = aenderung;
    setFilter((alt) => ({ ...alt, ...werte }));
    if (auftrag !== undefined) setAuftragId(auftrag);
    if (user !== undefined) setUserId(user);
  };

  const handleExport = async (format: 'csv' | 'xlsx' | 'pdf') => {
    setExporting(format);
    try {
      await warneBmfVorExport(filter.von, filter.bis);
      const name = await savePortfolioExport('/analytics/leistungsnachweis', format, {
        ...query,
        perspektive,
      });
      toast.success(`Export gespeichert: ${name}`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setExporting(null);
    }
  };

  const handleArbeitsnachweisExport = async (format: 'csv' | 'xlsx' | 'pdf') => {
    setExporting(`an-${format}`);
    try {
      const name = await savePortfolioExport('/analytics/arbeitsnachweis', format, {
        von_datum: filter.von,
        bis_datum: filter.bis,
        ...(userId ? { user_id: userId } : {}),
      });
      toast.success(`Arbeitsnachweis exportiert: ${name}`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setExporting(null);
    }
  };
  const handleArbeitsnachweisPdf = () => handleArbeitsnachweisExport('pdf');

  const aktivDaten = perspektive === 'mitarbeiter' ? maDaten : daten;
  const aktualitaet = aktivDaten?.bmf_aktualitaet;
  const hinweisLink =
    !aktualitaet || aktualitaet.status === 'bestaetigt'
      ? undefined
      : isAdmin
        ? { label: 'In den Einstellungen prüfen', to: '/einstellungen#bmf-pauschalen' }
        : { label: 'Erklärung in der Hilfe', to: '/hilfe' };
  const tabellenStand =
    aktualitaet?.stand_datum && aktualitaet.gueltig_ab
      ? { stand_datum: aktualitaet.stand_datum, gueltig_ab: aktualitaet.gueltig_ab }
      : null;

  return (
    <div className="space-y-4" data-testid="leistungsnachweis-panel">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div
          role="group"
          aria-label="Leistungsnachweis Perspektive"
          className="inline-flex rounded-md border border-ink-strong bg-surface p-0.5"
        >
          <button
            type="button"
            data-testid="ln-perspektive-auftrag"
            onClick={() => setPerspektive('auftrag')}
            className={
              perspektive === 'auftrag'
                ? 'min-h-[38px] rounded px-3 text-xs font-semibold bg-primary-600 text-primary-contrast'
                : 'min-h-[38px] rounded px-3 text-xs font-medium text-ink hover:bg-surface-sunken'
            }
          >
            Nach Auftrag
          </button>
          <button
            type="button"
            data-testid="ln-perspektive-mitarbeiter"
            onClick={() => setPerspektive('mitarbeiter')}
            className={
              perspektive === 'mitarbeiter'
                ? 'min-h-[38px] rounded px-3 text-xs font-semibold bg-primary-600 text-primary-contrast'
                : 'min-h-[38px] rounded px-3 text-xs font-medium text-ink hover:bg-surface-sunken'
            }
          >
            Nach Mitarbeiter
          </button>
        </div>
        {canExport && (
          <button
            type="button"
            data-testid="ln-arbeitsnachweis-pdf"
            disabled={exporting !== null}
            onClick={() => void handleArbeitsnachweisPdf()}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded border border-ink-strong bg-surface px-3 text-xs font-semibold text-ink hover:bg-surface-sunken"
          >
            <FileText className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
            Arbeitsnachweis (PDF)
          </button>
        )}
      </div>

      <LeistungsnachweisFilter
        filter={filter}
        auftragId={auftragId}
        userId={userId}
        mitarbeiter={aktivDaten?.auswaehlbare_mitarbeiter ?? []}
        exporting={exporting !== null}
        canExport={canExport}
        onChange={aendern}
        onExport={(format) => void handleExport(format)}
      />

      {aktualitaet && (
        <>
          <BmfStatusBanner aktualitaet={aktualitaet} link={hinweisLink} />
          <div className="flex items-center gap-2">
            <button
              type="button"
              aria-expanded={zeigeLaender}
              onClick={() => setZeigeLaender((offen) => !offen)}
              className="inline-flex min-h-[36px] items-center gap-1 rounded-md px-2 text-sm font-semibold text-primary-ink hover:underline"
            >
              Ländersätze {zeigeLaender ? 'ausblenden' : 'anzeigen'}
              {zeigeLaender ? (
                <ChevronUp className="h-4 w-4" aria-hidden="true" />
              ) : (
                <ChevronDown className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
            {/* der Knopf kippt sofort auf "ausblenden": bis die Tabelle da ist,
                zeigt der Spinner neben ihm, dass noch geladen wird */}
            {zeigeLaender && !laender && <Spinner size="sm" />}
          </div>
          {zeigeLaender && laender && (
            <BmfPauschalenTabelle pauschalen={laender} stand={tabellenStand} />
          )}
        </>
      )}

      <ErrorBanner message={error} />

      {loading && !aktivDaten ? (
        <Spinner size="md" />
      ) : perspektive === 'mitarbeiter' && maDaten ? (
        <LeistungsnachweisMitarbeiterListe daten={maDaten} modus={filter.modus} />
      ) : daten ? (
        <>
          <LeistungsnachweisSummen summe={daten.summe} finanzenSichtbar={daten.finanzen_sichtbar} />

          {daten.auftraege.length > 0 && <LeistungsnachweisDiagramm auftraege={daten.auftraege} />}

          {arbeitsnachweis?.zeitraum && arbeitsnachweis?.summe && (
            <section
              aria-label="Arbeitsnachweis Zusammenfassung"
              data-testid="leistungsnachweis-arbeitsnachweis-card"
              className="rounded-lg border border-ink-border bg-surface p-4 space-y-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-ink">
                    Arbeitsnachweis im Zeitraum ({arbeitsnachweis.zeitraum.von} bis {arbeitsnachweis.zeitraum.bis})
                  </h3>
                  <p className="text-xs text-ink-muted">
                    {arbeitsnachweis.summe.mitarbeiter} Mitarbeiter · Soll{' '}
                    <span className="tabular-nums font-medium text-ink">
                      {formatStunden(arbeitsnachweis.summe.soll_stunden)}
                    </span>{' '}
                    · Ist{' '}
                    <span className="tabular-nums font-medium text-ink">
                      {formatStunden(arbeitsnachweis.summe.ist_stunden)}
                    </span>{' '}
                    · Saldo{' '}
                    <span className="tabular-nums font-medium text-ink">
                      {formatSaldo(arbeitsnachweis.summe.saldo_stunden)}
                    </span>{' '}
                    · Krank {formatStunden(arbeitsnachweis.summe.krank_stunden)} · ArbZG-Verstöße:{' '}
                    <span className="tabular-nums font-medium text-ink">
                      {arbeitsnachweis.summe.arbzg_verstoesse}
                    </span>
                  </p>
                </div>
                {canExport && (
                  <div className="flex flex-wrap gap-1.5">
                    {(['csv', 'xlsx', 'pdf'] as const).map((fmt) => (
                      <button
                        key={fmt}
                        type="button"
                        disabled={exporting !== null}
                        onClick={() => void handleArbeitsnachweisExport(fmt)}
                        className="inline-flex min-h-[36px] items-center gap-1 rounded border border-ink-border bg-surface px-2.5 text-xs font-medium text-ink hover:bg-surface-sunken disabled:opacity-50"
                      >
                        {fmt === 'csv' && <Download className="h-3.5 w-3.5" aria-hidden="true" />}
                        {fmt === 'xlsx' && <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />}
                        {fmt === 'pdf' && <Printer className="h-3.5 w-3.5" aria-hidden="true" />}
                        Arbeitsnachweis {fmt.toUpperCase()}
                      </button>
                    ))}
                  </div>
                )}
              </div>
              <EfzgHinweisSlot
                hinweise={arbeitsnachweis.efzg_hinweise}
                zeitraumLabel={`${arbeitsnachweis.zeitraum.von} bis ${arbeitsnachweis.zeitraum.bis}`}
              />
            </section>
          )}

          <div className="space-y-3">
            {daten.auftraege.map((auftrag) => (
              <LeistungsnachweisAuftragCard key={auftrag.auftrag_id} auftrag={auftrag} modus={filter.modus} />
            ))}
          </div>
        </>
      ) : (
        <div className="flex items-center gap-2 rounded-lg border border-ink-border bg-surface p-4 text-sm text-ink-muted">
          <FileText className="h-4 w-4" /> Keine Leistungsdaten im gewählten Zeitraum.
        </div>
      )}
    </div>
  );
};
