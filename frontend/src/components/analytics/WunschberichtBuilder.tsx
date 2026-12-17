/**
 * WunschberichtBuilder - Container des typisierten Wunschberichts (Wave 11).
 *
 * Laedt den Spaltenkatalog, rechnet die Spezifikation und exportiert das
 * gezeigte Ergebnis als CSV, Excel oder PDF (mit GoBD-Hinweiskopf).
 * Die Regeln stehen in wunschberichtUtils, die Ansicht in WunschberichtAnsicht.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import toast from 'react-hot-toast';
import {
  fetchWunschberichtKatalog,
  postWunschbericht,
  saveWunschberichtExport,
  type WunschberichtAntwort,
  type WunschberichtFormat,
  type WunschberichtKatalog,
  type WunschberichtSpec,
} from '../../services/analyticsService';
import { getErrorMessage } from '../../services';
import { verschiebeTag } from '../../utils/zeitraum';
import { WunschberichtAnsicht } from './WunschberichtAnsicht';
import {
  passeQuelleAnMitHinweis,
  anfrageSpec,
  gleicheSpec,
  pruefeSpec,
  standardSpec,
  type FehlerQuelle,
} from './wunschberichtUtils';
import type { WunschberichtDropNotice } from '../../utils/logikAudit';

export function WunschberichtBuilder() {
  const [katalog, setKatalog] = useState<WunschberichtKatalog | null>(null);
  const [ladt, setLadt] = useState(true);
  const [fehler, setFehler] = useState<string | null>(null);
  const [fehlerQuelle, setFehlerQuelle] = useState<FehlerQuelle>(null);
  const [spec, setSpec] = useState<WunschberichtSpec>(standardSpec);
  const [dropNotice, setDropNotice] = useState<WunschberichtDropNotice | null>(null);
  const [ergebnis, setErgebnis] = useState<WunschberichtAntwort | null>(null);
  /** Die Anfrage, deren Ergebnis gerade steht - nur sie wird exportiert */
  const [gerechnet, setGerechnet] = useState<WunschberichtSpec | null>(null);
  const [loadingErgebnis, setLoadingErgebnis] = useState(false);
  const [exporting, setExporting] = useState<WunschberichtFormat | null>(null);
  const folge = useRef(0);

  const katalogLaden = useCallback(async () => {
    setLadt(true);
    try {
      const geladen = await fetchWunschberichtKatalog();
      setKatalog(geladen);
      setFehler(null);
      setFehlerQuelle(null);
      setSpec((bisher) => {
        const res = passeQuelleAnMitHinweis(bisher, geladen);
        if (res.dropped) setDropNotice(res.dropped);
        return res.spec;
      });
    } catch (error) {
      setFehler(getErrorMessage(error));
      setFehlerQuelle('katalog');
    } finally {
      setLadt(false);
    }
  }, []);

  useEffect(() => {
    void katalogLaden();
  }, [katalogLaden]);

  const berechnen = useCallback(async () => {
    if (!katalog) return;
    const abfrage = anfrageSpec(spec, katalog);
    if (pruefeSpec(abfrage, katalog) !== null) return;

    const nummer = ++folge.current;
    setLoadingErgebnis(true);
    try {
      const antwort = await postWunschbericht(abfrage);
      if (nummer !== folge.current) return;
      setErgebnis(antwort);
      setGerechnet(abfrage);
      setFehler(null);
      setFehlerQuelle(null);
    } catch (error) {
      if (nummer !== folge.current) return;
      // Ein altes Ergebnis darf nicht als Ergebnis der neuen Auswahl durchgehen
      setErgebnis(null);
      setGerechnet(null);
      setFehler(getErrorMessage(error));
      setFehlerQuelle('berechnen');
    } finally {
      if (nummer === folge.current) setLoadingErgebnis(false);
    }
  }, [katalog, spec]);

  const exportieren = useCallback(
    async (format: WunschberichtFormat) => {
      if (!gerechnet) return;
      setExporting(format);
      try {
        const dateiname = await saveWunschberichtExport({ ...gerechnet, format });
        toast.success(`Download gestartet: ${dateiname}`);
        setFehler(null);
        setFehlerQuelle(null);
      } catch (error) {
        setFehler(getErrorMessage(error));
        setFehlerQuelle('export');
      } finally {
        setExporting(null);
      }
    },
    [gerechnet]
  );

  const verschieben = (tage: number) =>
    setSpec((bisher) => {
      const basis = bisher.von && bisher.bis ? bisher : standardSpec();
      return { ...bisher, von: verschiebeTag(basis.von, tage), bis: verschiebeTag(basis.bis, tage) };
    });

  const geaendert =
    gerechnet !== null && katalog !== null && !gleicheSpec(anfrageSpec(spec, katalog), gerechnet);

  return (
    <WunschberichtAnsicht
      katalog={katalog}
      ladt={ladt}
      fehler={fehler}
      fehlerQuelle={fehlerQuelle}
      spec={spec}
      ergebnis={ergebnis}
      loadingErgebnis={loadingErgebnis}
      exporting={exporting}
      geaendert={geaendert}
      dropNotice={dropNotice}
      onDismissDropNotice={() => setDropNotice(null)}
      onChangeQuelle={(quelle) => {
        if (!katalog) {
          setSpec((alt) => ({ ...alt, quelle }));
          return;
        }
        const res = passeQuelleAnMitHinweis({ ...spec, quelle }, katalog, spec.quelle);
        setSpec(res.spec);
        setDropNotice(res.dropped);
      }}
      onSpec={setSpec}
      onBerechnen={() => void berechnen()}
      onExport={(format) => void exportieren(format)}
      onNeuLaden={() => void katalogLaden()}
      onVerschieben={verschieben}
    />
  );
}
