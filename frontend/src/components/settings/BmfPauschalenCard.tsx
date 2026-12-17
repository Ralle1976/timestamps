/**
 * BMF-Reisepauschalen (Einstellungen, Mandanten-Admin)
 * Ampel und Hinweis je Jahr, die Laendertabelle des wirksamen Standes, Import
 * aus Datei oder Quelle sowie die Jahres-Bestaetigung. Jede Aktion landet im
 * Audit-Protokoll; ein neu geladener Stand mit anderen Betraegen entwertet bestaetigte Jahre.
 */

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { FileJson, Landmark, RefreshCw } from 'lucide-react';
import toast from 'react-hot-toast';
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  InfoTooltip,
  InlineAlert,
} from '../common';
import {
  BmfAmpel,
  BmfJahresAbschnitte,
  BmfPauschalenTabelle,
  BmfQuellVerifikation,
  BmfStatusBanner,
  BmfVersionenListe,
  jahresAuswahl,
} from '../bmf';
import { DOMAIN_TOOLTIPS } from '../../data/helpContent';
import {
  bestaetigeBmf,
  fetchBmfAktualitaet,
  fetchBmfPauschalen,
  getErrorMessage,
  importiereBmfDokument,
  liesBmfDatei,
  syncBmfAusQuelle,
  type BmfAktualitaetZeitraum,
  type BmfPauschalenStand,
} from '../../services';

export const BmfPauschalenCard: React.FC = () => {
  const [jahr, setJahr] = useState(() => new Date().getFullYear());
  const [aktualitaet, setAktualitaet] = useState<BmfAktualitaetZeitraum | null>(null);
  const [stand, setStand] = useState<BmfPauschalenStand | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const dateiEingabe = useRef<HTMLInputElement>(null);
  // ein schneller Jahreswechsel ueberholt aeltere Antworten: nur die letzte zaehlt
  const ladeNummer = useRef(0);

  const lade = useCallback(async () => {
    const nummer = ++ladeNummer.current;
    try {
      const [akt, tabellenStand] = await Promise.all([
        fetchBmfAktualitaet({ von_datum: `${jahr}-01-01`, bis_datum: `${jahr}-12-31` }),
        fetchBmfPauschalen(`${jahr}-12-31`),
      ]);
      if (nummer !== ladeNummer.current) return;
      setAktualitaet(akt);
      setStand(tabellenStand);
      setFehler(null);
    } catch (err) {
      if (nummer === ladeNummer.current) setFehler(getErrorMessage(err));
    }
  }, [jahr]);

  useEffect(() => {
    void lade();
  }, [lade]);

  /** Fuehrt eine Schreibaktion aus, meldet den Erfolg und zeigt danach das betroffene Jahr. */
  const ausfuehren = async (
    schluessel: string,
    aktion: () => Promise<{ text: string; jahr?: number }>
  ) => {
    setBusy(schluessel);
    try {
      const ergebnis = await aktion();
      toast.success(ergebnis.text);
      if (ergebnis.jahr && ergebnis.jahr !== jahr) setJahr(ergebnis.jahr);
      else await lade();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const importieren = (datei: File) =>
    ausfuehren('import', async () => {
      const antwort = await importiereBmfDokument(await liesBmfDatei(datei));
      return {
        text: `Tabellenstand „${antwort.kennung}“ geladen (${antwort.anzahl} Sätze)`,
        jahr: Number(antwort.gueltig_ab.slice(0, 4)),
      };
    });

  const jahre = useMemo(() => jahresAuswahl(stand?.versionen ?? [], jahr), [stand, jahr]);
  const geladen = aktualitaet !== null && stand !== null;
  const bestaetigtGerade =
    busy?.startsWith('bestaetigen:') ? busy.slice('bestaetigen:'.length) : null;

  return (
    <Card id="bmf-pauschalen" className="scroll-mt-24" data-testid="bmf-pauschalen-card">
      <CardHeader>
        <div className="flex items-center gap-2">
          <Landmark className="h-5 w-5 text-primary-ink" aria-hidden="true" />
          <CardTitle>BMF-Reisepauschalen</CardTitle>
          <InfoTooltip
            title={DOMAIN_TOOLTIPS.bmfPauschalen.title}
            text={DOMAIN_TOOLTIPS.bmfPauschalen.text}
            align="left"
          />
        </div>
      </CardHeader>
      <CardContent className="space-y-6">
        <p className="text-sm text-ink-muted">
          Verpflegungspauschalen und Übernachtungsgrenzen für In- und Auslandseinsätze. Im
          Leistungsnachweis und vor jedem seiner Exporte prüft TimeStamps, ob der Tabellenstand des
          Jahres bestätigt ist.
        </p>

        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <label htmlFor="bmf-jahr" className="mb-1 block text-xs font-medium text-ink-muted">
              Jahr
            </label>
            <select
              id="bmf-jahr"
              value={jahr}
              onChange={(e) => setJahr(Number(e.target.value))}
              className="min-h-[36px] rounded-md border border-ink-border bg-surface px-2.5 text-sm text-ink"
            >
              {jahre.map((auswahl) => (
                <option key={auswahl} value={auswahl}>
                  {auswahl}
                </option>
              ))}
            </select>
          </div>
          {aktualitaet && (
            <BmfAmpel status={aktualitaet.fallback ? 'fallback' : aktualitaet.status} />
          )}
        </div>

        {fehler && (
          <InlineAlert
            variant="danger"
            title={geladen ? 'Aktion nicht ausgeführt' : 'BMF-Pauschalen nicht geladen'}
            actionLabel={geladen ? undefined : 'Erneut versuchen'}
            onAction={geladen ? undefined : () => void lade()}
          >
            <p>{fehler}</p>
          </InlineAlert>
        )}

        {!geladen && !fehler && (
          <p className="text-sm text-ink-muted">Pauschalen werden geladen…</p>
        )}

        {aktualitaet && (
          <>
            <BmfStatusBanner aktualitaet={aktualitaet} />
            <BmfQuellVerifikation
              jahr={jahr}
              aktualitaet={aktualitaet}
              version={stand?.version ?? null}
              amtlicheQuelleUrl={stand?.amtliche_quelle_url}
              busy={busy}
              onBestaetigen={() => {
                const offene = Array.from(
                  new Set(
                    aktualitaet.abschnitte
                      .filter((eintrag) => eintrag.status === 'standard' && eintrag.kennung)
                      .map((eintrag) => eintrag.kennung as string)
                  )
                );
                if (offene.length === 0) return;
                void ausfuehren('quelle-bestaetigen', async () => {
                  for (const kennung of offene) {
                    await bestaetigeBmf(jahr, kennung);
                  }
                  return { text: `BMF-Stand für Auswertung ${jahr} bestätigt` };
                });
              }}
            />
            <BmfJahresAbschnitte
              jahr={jahr}
              abschnitte={aktualitaet.abschnitte}
              bestaetigungen={stand?.bestaetigungen ?? []}
              aktiveKennung={bestaetigtGerade}
              onBestaetigen={(kennung) =>
                void ausfuehren(`bestaetigen:${kennung}`, async () => {
                  await bestaetigeBmf(jahr, kennung);
                  return { text: `BMF-Pauschalen ${jahr} bestätigt` };
                })
              }
            />
          </>
        )}

        {stand && (
          <>
            <BmfPauschalenTabelle pauschalen={stand.pauschalen} stand={stand.version} />

            <div>
              <p className="text-sm font-medium text-ink">Neuen Tabellenstand laden</p>
              <p className="text-xs text-ink-muted">
                Ein Stand unter gleicher Kennung ersetzt den vorhandenen. Bei geänderten Beträgen
                entfällt die Bestätigung dafür.
              </p>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <input
                  ref={dateiEingabe}
                  type="file"
                  accept=".json,application/json"
                  className="hidden"
                  onChange={(e) => {
                    const datei = e.target.files?.[0];
                    if (datei) void importieren(datei);
                    e.target.value = '';
                  }}
                />
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  disabled={busy !== null}
                  onClick={() => dateiEingabe.current?.click()}
                >
                  <FileJson className="mr-2 h-4 w-4" aria-hidden="true" />
                  JSON-Dokument importieren
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  disabled={busy !== null || !stand.quelle_konfiguriert}
                  isLoading={busy === 'url'}
                  onClick={() =>
                    void ausfuehren('url', async () => {
                      const antwort = await syncBmfAusQuelle();
                      return {
                        text: `Tabellenstand „${antwort.kennung}“ aus der Quelle geladen (${antwort.anzahl} Sätze)`,
                        jahr: Number(antwort.gueltig_ab.slice(0, 4)),
                      };
                    })
                  }
                >
                  <RefreshCw className="mr-2 h-4 w-4" aria-hidden="true" />
                  Aus Quelle laden
                </Button>
              </div>
              {!stand.quelle_konfiguriert && (
                <p className="mt-1 text-xs text-ink-muted">
                  Keine Quelle eingerichtet (BMF_PAUSCHALEN_QUELLE_URL am Server) – Tabellenstände
                  als JSON-Dokument importieren.
                </p>
              )}
            </div>

            <BmfVersionenListe versionen={stand.versionen} />
          </>
        )}
      </CardContent>
    </Card>
  );
};
