/**
 * PruefprotokollAssistent — Handwerker-Checklisten & rechtssichere Prüfprotokolle
 * (TRBS 2121 Gerüstbau, Baustellen-Brandschutz, BGB/VOB Abnahme, DGUV V3).
 */
import React, { useEffect, useMemo, useState } from 'react';
import toast from 'react-hot-toast';
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  Download,
  FileText,
  MinusCircle,
  Printer,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle, InlineAlert } from '../common';
import {
  exportPruefprotokollPdf,
  getErrorMessage,
  listPruefprotokollVorlagen,
  pruefePruefprotokoll,
  type FreigabeStatus,
  type PruefprotokollPruefResponse,
  type PruefprotokollVorlage,
  type PunktAntwortInput,
  type PunktStatus,
  type VorlageSchluessel,
} from '../../services';
import {
  bewerteChecklisteLokal,
  isFeldPflicht,
  STANDARD_PRUEFPROTOKOLL_VORLAGEN,
} from './pruefprotokollUtils';

interface PruefprotokollAssistentProps {
  auftragId?: string;
  auftragBezeichnung?: string;
  initialVorlage?: VorlageSchluessel;
  initialVorlagen?: PruefprotokollVorlage[];
  initialMetadaten?: Record<string, unknown>;
  initialAntworten?: Record<string, PunktAntwortInput>;
}

const FELD_KLASSE =
  'w-full rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink focus:border-primary-600 focus:outline-none focus:ring-1 focus:ring-primary-600';

const OPTION_LABELS: Record<string, string> = {
  ersteller_freigabe: 'Ersteller-Freigabe (befähigte Person)',
  taegliche_sichtpruefung: 'Tägliche Nutzer-Sichtprüfung',
  foermlich: 'Förmliche Abnahme (§ 12 VOB/B / § 650g BGB)',
  teilabnahme: 'Teilabnahme (§ 12 Abs. 2 VOB/B)',
  nach_maengelbeseitigung: 'Nachabnahme nach Mängelbeseitigung',
  ohne_maengel: 'Ohne Mängel abgenommen',
  mit_vorbehalt: 'Abnahme unter Vorbehalt',
  verweigert: 'Abnahme verweigert (wesentliche Mängel)',
  SK_I: 'Schutzklasse I (mit Schutzleiter)',
  SK_II: 'Schutzklasse II (Schutzisolierung)',
  SK_III: 'Schutzklasse III (Schutzkleinspannung)',
};

const STATUS_BADGE: Record<FreigabeStatus, { label: string; cls: string }> = {
  freigegeben: {
    label: 'Freigegeben',
    cls: 'border-success-600/40 bg-success-50 text-success-600',
  },
  freigabe_unter_vorbehalt: {
    label: 'Freigabe unter Vorbehalt',
    cls: 'border-warning-600/40 bg-warning-50 text-warning-600',
  },
  gesperrt: {
    label: 'GESPERRT (Sperrvermerk aktiv)',
    cls: 'border-danger-600 bg-danger-50 text-danger-600',
  },
  unvollstaendig: {
    label: 'Unvollständig / Prüfung offen',
    cls: 'border-ink-border bg-surface-sunken text-ink',
  },
};

function erstelleStandardMetadaten(
  vorlage: PruefprotokollVorlage,
  auftragBezeichnung?: string,
  overrides?: Record<string, unknown>
): Record<string, unknown> {
  const heute = new Date().toISOString().slice(0, 10);
  const basis: Record<string, unknown> = {};
  for (const feld of vorlage.pflichtfelder) {
    if ((feld.feld_typ === 'date' && feld.feld_id.includes('pruef')) || feld.feld_id === 'abnahme_datum') {
      basis[feld.feld_id] = heute;
    } else if (feld.feld_typ === 'select' && feld.optionen.length > 0) {
      basis[feld.feld_id] = feld.optionen[0];
    } else if (feld.feld_typ === 'boolean') {
      basis[feld.feld_id] = false;
    } else if (
      auftragBezeichnung &&
      (feld.feld_id === 'bauvorhaben_objekt' || feld.feld_id === 'standort_abschnitt')
    ) {
      basis[feld.feld_id] = auftragBezeichnung;
    }
  }
  return { ...basis, ...(overrides ?? {}) };
}

export const PruefprotokollAssistent: React.FC<PruefprotokollAssistentProps> = ({
  auftragId,
  auftragBezeichnung,
  initialVorlage = 'geruest_trbs_2121',
  initialVorlagen,
  initialMetadaten,
  initialAntworten,
}) => {
  const [vorlagen, setVorlagen] = useState<PruefprotokollVorlage[]>(
    initialVorlagen ?? STANDARD_PRUEFPROTOKOLL_VORLAGEN
  );
  const [gewaehltSchluessel, setGewaehltSchluessel] =
    useState<VorlageSchluessel>(initialVorlage);

  const aktiveVorlage = useMemo(
    () => vorlagen.find((v) => v.schluessel === gewaehltSchluessel) ?? vorlagen[0],
    [vorlagen, gewaehltSchluessel]
  );

  const [metadaten, setMetadaten] = useState<Record<string, unknown>>(() =>
    erstelleStandardMetadaten(aktiveVorlage, auftragBezeichnung, initialMetadaten)
  );
  const [antworten, setAntworten] = useState<Record<string, PunktAntwortInput>>(
    initialAntworten ?? {}
  );
  const [signaturen, setSignaturen] = useState<Record<string, string>>({});
  const [serverErgebnis, setServerErgebnis] = useState<PruefprotokollPruefResponse | null>(null);
  const [vorschauModus, setVorschauModus] = useState<'druck' | 'markdown' | 'json'>('druck');
  const [busy, setBusy] = useState(false);
  const [fehlerMeldung, setFehlerMeldung] = useState<string | null>(null);

  useEffect(() => {
    if (initialVorlagen) return;
    let cancelled = false;
    listPruefprotokollVorlagen()
      .then((list) => {
        if (!cancelled && list.length > 0) setVorlagen(list);
      })
      .catch(() => {
        // Offline / Test-Fallback bleibt aktiv
      });
    return () => {
      cancelled = true;
    };
  }, [initialVorlagen]);

  const wechselVorlage = (schluessel: VorlageSchluessel) => {
    const neu = vorlagen.find((v) => v.schluessel === schluessel);
    if (!neu) return;
    setGewaehltSchluessel(schluessel);
    setMetadaten(erstelleStandardMetadaten(neu, auftragBezeichnung));
    setAntworten({});
    setSignaturen({});
    setServerErgebnis(null);
    setFehlerMeldung(null);
  };

  const setPunktStatus = (punktId: string, status: PunktStatus) => {
    setAntworten((prev) => ({
      ...prev,
      [punktId]: {
        punkt_id: punktId,
        status,
        notiz: prev[punktId]?.notiz ?? '',
        messwert: prev[punktId]?.messwert,
      },
    }));
  };

  const setPunktNotiz = (punktId: string, notiz: string) => {
    setAntworten((prev) => ({
      ...prev,
      [punktId]: {
        punkt_id: punktId,
        status: prev[punktId]?.status ?? 'mangel',
        notiz,
        messwert: prev[punktId]?.messwert,
      },
    }));
  };

  const alleOkSetzen = () => {
    const map: Record<string, PunktAntwortInput> = {};
    for (const p of aktiveVorlage.pruefpunkte) {
      map[p.punkt_id] = { punkt_id: p.punkt_id, status: 'ok', notiz: '' };
    }
    setAntworten(map);
  };

  const lokaleBewertung = useMemo(
    () => bewerteChecklisteLokal(aktiveVorlage, metadaten, antworten),
    [aktiveVorlage, metadaten, antworten]
  );

  const effektiverStatus: FreigabeStatus =
    serverErgebnis?.freigabe_status ?? lokaleBewertung.freigabe_status;
  const sperrvermerkAktiv =
    serverErgebnis?.sperrvermerk_aktiv ?? lokaleBewertung.sperrvermerk_aktiv;
  const sperrvermerkGruende =
    serverErgebnis?.sperrvermerk_gruende ?? lokaleBewertung.sperrvermerk_gruende;

  const bauePayload = () => ({
    vorlage_schluessel: aktiveVorlage.schluessel,
    auftrag_id: auftragId,
    auftrag_bezeichnung: auftragBezeichnung,
    metadaten,
    antworten: Object.values(antworten),
    signaturen: aktiveVorlage.signatur_anforderungen
      .map((s) => ({
        rolle_id: s.rolle_id,
        name: (signaturen[s.rolle_id] || '').trim(),
        rolle_titel: s.label,
      }))
      .filter((s) => s.name.length > 0),
    include_export: true,
  });

  const handleServerPruefung = async () => {
    setBusy(true);
    setFehlerMeldung(null);
    try {
      const res = await pruefePruefprotokoll(bauePayload());
      setServerErgebnis(res);
      if (res.sperrvermerk_aktiv) {
        toast.error('Sperrvermerk ausgelöst — Nutzung/Abnahme gesperrt!');
      } else if (res.gueltig) {
        toast.success('Prüfprotokoll validiert und Export erstellt.');
      } else {
        toast.error('Bitte offene Pflichtangaben oder Prüfpunkte ergänzen.');
      }
    } catch (err) {
      const msg = getErrorMessage(err);
      setFehlerMeldung(msg);
      toast.error(msg);
    } finally {
      setBusy(false);
    }
  };

  const handlePdfDownload = async () => {
    setBusy(true);
    try {
      const blob = await exportPruefprotokollPdf(bauePayload());
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `pruefprotokoll_${aktiveVorlage.schluessel}.pdf`;
      link.click();
      URL.revokeObjectURL(url);
      toast.success('Prüfprotokoll-PDF heruntergeladen.');
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const badge = STATUS_BADGE[effektiverStatus];

  return (
    <div className="space-y-5" data-testid="pruefprotokoll-assistent">
      {/* Vorlagenwahl */}
      <Card variant="elevated">
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <ClipboardCheck className="h-5 w-5 text-primary-ink" aria-hidden="true" />
              <CardTitle>Handwerker-Checklisten &amp; Prüfprotokolle</CardTitle>
            </div>
            <span
              className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-semibold ${badge.cls}`}
              data-testid="protokoll-status-badge"
            >
              {sperrvermerkAktiv ? (
                <AlertOctagon className="h-3.5 w-3.5" aria-hidden="true" />
              ) : effektiverStatus === 'freigegeben' ? (
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {badge.label}
            </span>
          </div>
          <p className="mt-1 text-xs text-ink-muted">
            Rechtssichere Vorlagen nach deutschem Bau- &amp; Arbeitsschutzrecht
            {auftragBezeichnung ? ` · Aktiver Auftrag: ${auftragBezeichnung}` : ''}
          </p>
        </CardHeader>
        <CardContent>
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {vorlagen.map((v) => {
              const aktiv = v.schluessel === aktiveVorlage.schluessel;
              return (
                <button
                  key={v.schluessel}
                  type="button"
                  data-testid={`vorlage-card-${v.schluessel}`}
                  aria-pressed={aktiv}
                  onClick={() => wechselVorlage(v.schluessel)}
                  className={
                    'rounded-lg border p-3 text-left transition-colors ' +
                    (aktiv
                      ? 'border-primary-600 bg-primary-50 ring-1 ring-primary-500'
                      : 'border-ink-border bg-surface hover:bg-surface-sunken')
                  }
                >
                  <div className="text-xs font-semibold uppercase tracking-wide text-primary-ink">
                    {v.kategorie} · {v.pruefpunkte.length} Punkte
                  </div>
                  <div className="mt-1 text-sm font-bold text-ink">{v.titel}</div>
                  <div className="mt-1 text-xs text-ink-muted">{v.rechtsgrundlage}</div>
                </button>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Sperrvermerk-Warnung */}
      {sperrvermerkAktiv && (
        <div
          role="alert"
          data-testid="sperrvermerk-banner"
          className="rounded-lg border-2 border-danger-600 bg-danger-50 p-4 text-ink shadow-sm"
        >
          <div className="flex items-start gap-3">
            <ShieldAlert className="mt-0.5 h-6 w-6 shrink-0 text-danger-600" aria-hidden="true" />
            <div className="space-y-1">
              <div className="text-sm font-bold uppercase tracking-wide text-danger-600">
                SPERRVERMERK AKTIV — NICHT FREIGEGEBEN
              </div>
              <p className="text-sm font-medium">
                {serverErgebnis?.sperrvermerk_text ?? aktiveVorlage.sperrvermerk_hinweis}
              </p>
              {sperrvermerkGruende.length > 0 && (
                <ul className="list-disc pl-5 text-xs">
                  {sperrvermerkGruende.map((g) => (
                    <li key={g}>{g}</li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}

      {fehlerMeldung && <InlineAlert variant="danger">{fehlerMeldung}</InlineAlert>}

      {/* Pflicht- & Metadaten */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">1. Kopf- &amp; Pflichtangaben ({aktiveVorlage.titel})</CardTitle>
          <p className="text-xs text-ink-muted">{aktiveVorlage.pruefintervall_hinweis}</p>
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {aktiveVorlage.pflichtfelder.map((feld) => {
              const pflicht = isFeldPflicht(feld, metadaten);
              const wert = metadaten[feld.feld_id];
              const inputId = `feld-${aktiveVorlage.schluessel}-${feld.feld_id}`;
              return (
                <div key={feld.feld_id}>
                  <label htmlFor={inputId} className="mb-1 block text-xs font-semibold text-ink">
                    {feld.label}
                    {pflicht && <span className="ml-1 text-danger-600" aria-label="Pflichtfeld">*</span>}
                  </label>
                  {feld.feld_typ === 'select' ? (
                    <select
                      id={inputId}
                      value={String(wert ?? '')}
                      onChange={(e) =>
                        setMetadaten((p) => ({ ...p, [feld.feld_id]: e.target.value }))
                      }
                      className={FELD_KLASSE}
                    >
                      <option value="">Bitte wählen…</option>
                      {feld.optionen.map((opt) => (
                        <option key={opt} value={opt}>
                          {OPTION_LABELS[opt] ?? opt}
                        </option>
                      ))}
                    </select>
                  ) : feld.feld_typ === 'boolean' ? (
                    <label className="inline-flex min-h-[38px] items-center gap-2 text-sm text-ink">
                      <input
                        id={inputId}
                        type="checkbox"
                        checked={Boolean(wert)}
                        onChange={(e) =>
                          setMetadaten((p) => ({ ...p, [feld.feld_id]: e.target.checked }))
                        }
                        className="h-4 w-4 rounded border-ink-border"
                      />
                      <span>{wert ? 'Ja (aktiv)' : 'Nein'}</span>
                    </label>
                  ) : feld.feld_typ === 'number' ? (
                    <input
                      id={inputId}
                      type="number"
                      min={0}
                      value={typeof wert === 'number' ? wert : ''}
                      onChange={(e) =>
                        setMetadaten((p) => ({
                          ...p,
                          [feld.feld_id]: e.target.value === '' ? undefined : Number(e.target.value),
                        }))
                      }
                      className={FELD_KLASSE}
                    />
                  ) : (
                    <input
                      id={inputId}
                      type={feld.feld_typ === 'date' ? 'date' : 'text'}
                      placeholder={feld.platzhalter ?? ''}
                      value={String(wert ?? '')}
                      onChange={(e) =>
                        setMetadaten((p) => ({ ...p, [feld.feld_id]: e.target.value }))
                      }
                      className={FELD_KLASSE}
                    />
                  )}
                  {feld.hilfetext && (
                    <p className="mt-1 text-[11px] text-ink-muted">{feld.hilfetext}</p>
                  )}
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Checklisten-Punkte */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <CardTitle className="text-base">
              2. Prüfpunkte ({lokaleBewertung.erfuellte_punkte}/{lokaleBewertung.gesamt_punkte} bewertet)
            </CardTitle>
            <Button variant="secondary" size="sm" onClick={alleOkSetzen}>
              Alle Punkte auf OK setzen
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {aktiveVorlage.pruefpunkte.map((punkt) => {
              const ant = antworten[punkt.punkt_id];
              const istMangel = ant?.status === 'mangel';
              return (
                <div
                  key={punkt.punkt_id}
                  data-testid={`pruefpunkt-${punkt.punkt_id}`}
                  className={
                    'rounded-lg border p-3 ' +
                    (istMangel && punkt.kritisch_sperrvermerk
                      ? 'border-danger-600 bg-danger-50'
                      : 'border-ink-border bg-surface')
                  }
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-[220px] flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded bg-surface-sunken px-1.5 py-0.5 text-xs font-bold tabular-nums text-ink">
                          #{punkt.nummer}
                        </span>
                        <span className="text-sm font-semibold text-ink">{punkt.titel}</span>
                        {punkt.kritisch_sperrvermerk && (
                          <span className="rounded border border-danger-600/40 bg-danger-50 px-1.5 py-0.5 text-[11px] font-semibold text-danger-600">
                            Sperrrelevant
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-xs text-ink-muted">
                        {punkt.beschreibung} · <span className="font-medium">{punkt.norm_referenz}</span>
                      </p>
                    </div>

                    <div className="flex flex-wrap gap-1.5" role="group" aria-label={`Status für ${punkt.titel}`}>
                      <button
                        type="button"
                        aria-pressed={ant?.status === 'ok'}
                        onClick={() => setPunktStatus(punkt.punkt_id, 'ok')}
                        className={
                          'inline-flex min-h-[36px] items-center gap-1 rounded border px-2.5 text-xs font-semibold ' +
                          (ant?.status === 'ok'
                            ? 'border-emerald-700 bg-emerald-700 text-white'
                            : 'border-ink-border bg-surface text-ink hover:bg-surface-sunken')
                        }
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                        OK
                      </button>
                      <button
                        type="button"
                        aria-pressed={ant?.status === 'mangel'}
                        onClick={() => setPunktStatus(punkt.punkt_id, 'mangel')}
                        className={
                          'inline-flex min-h-[36px] items-center gap-1 rounded border px-2.5 text-xs font-semibold ' +
                          (ant?.status === 'mangel'
                            ? 'border-red-700 bg-red-700 text-white'
                            : 'border-ink-border bg-surface text-ink hover:bg-surface-sunken')
                        }
                      >
                        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                        Mangel
                      </button>
                      <button
                        type="button"
                        aria-pressed={ant?.status === 'nicht_zutreffend'}
                        onClick={() => setPunktStatus(punkt.punkt_id, 'nicht_zutreffend')}
                        className={
                          'inline-flex min-h-[36px] items-center gap-1 rounded border px-2.5 text-xs font-semibold ' +
                          (ant?.status === 'nicht_zutreffend'
                            ? 'border-ink bg-ink text-surface'
                            : 'border-ink-border bg-surface text-ink hover:bg-surface-sunken')
                        }
                      >
                        <MinusCircle className="h-3.5 w-3.5" aria-hidden="true" />
                        N/A
                      </button>
                    </div>
                  </div>

                  {istMangel && (
                    <div className="mt-2.5">
                      <label
                        htmlFor={`notiz-${punkt.punkt_id}`}
                        className="mb-1 block text-xs font-semibold text-danger-600"
                      >
                        Mangelbeschreibung / Sofortmaßnahme (Pflicht, mind. 5 Zeichen)
                      </label>
                      <input
                        id={`notiz-${punkt.punkt_id}`}
                        type="text"
                        value={ant?.notiz ?? ''}
                        placeholder="Konkreten Mangel, Ort und Maßnahme angeben…"
                        onChange={(e) => setPunktNotiz(punkt.punkt_id, e.target.value)}
                        className={FELD_KLASSE}
                      />
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Signaturen & Aktionen */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">3. Signaturen, Prüfung &amp; Export-Vorschau</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            {aktiveVorlage.signatur_anforderungen.map((sig) => (
              <div key={sig.rolle_id}>
                <label
                  htmlFor={`sig-${sig.rolle_id}`}
                  className="mb-1 block text-xs font-semibold text-ink"
                >
                  {sig.label}
                  {sig.pflicht && <span className="ml-1 text-danger-600">*</span>}
                </label>
                <input
                  id={`sig-${sig.rolle_id}`}
                  type="text"
                  placeholder="Vor- und Nachname des Unterzeichners"
                  value={signaturen[sig.rolle_id] ?? ''}
                  onChange={(e) =>
                    setSignaturen((p) => ({ ...p, [sig.rolle_id]: e.target.value }))
                  }
                  className={FELD_KLASSE}
                />
              </div>
            ))}
          </div>

          <div className="flex flex-wrap gap-2 print:hidden">
            <Button onClick={handleServerPruefung} disabled={busy || Object.keys(antworten).length === 0}>
              Protokoll prüfen &amp; Export erzeugen
            </Button>
            <Button
              variant="secondary"
              onClick={handlePdfDownload}
              disabled={busy || Object.keys(antworten).length === 0}
            >
              <Download className="mr-1.5 h-4 w-4" aria-hidden="true" />
              A4-PDF herunterladen
            </Button>
            <Button
              variant="secondary"
              onClick={() => {
                if (typeof window !== 'undefined' && typeof window.print === 'function') {
                  window.print();
                }
              }}
            >
              <Printer className="mr-1.5 h-4 w-4" aria-hidden="true" />
              Druckvorschau (A4)
            </Button>
          </div>

          {serverErgebnis && serverErgebnis.fehler.length > 0 && (
            <InlineAlert variant="danger">
              <div className="font-semibold">Offene Validierungsfehler:</div>
              <ul className="mt-1 list-disc pl-5 text-xs">
                {serverErgebnis.fehler.map((f) => (
                  <li key={f}>{f}</li>
                ))}
              </ul>
            </InlineAlert>
          )}

          {/* Druck- & Export-Vorschau */}
          <div
            data-testid="pruefprotokoll-vorschau"
            className="rounded-lg border border-ink-border bg-surface-sunken p-4"
          >
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2 print:hidden">
              <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-ink">
                <FileText className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                Druck- &amp; Export-Vorschau
              </span>
              <div className="inline-flex overflow-hidden rounded border border-ink-border bg-surface">
                {(['druck', 'markdown', 'json'] as const).map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setVorschauModus(m)}
                    className={
                      'px-2.5 py-1 text-xs font-semibold uppercase ' +
                      (vorschauModus === m ? 'bg-primary-600 text-primary-contrast' : 'text-ink')
                    }
                  >
                    {m}
                  </button>
                ))}
              </div>
            </div>

            {vorschauModus === 'druck' ? (
              <div className="space-y-2 rounded border border-ink-border bg-surface p-4 text-xs text-ink">
                <div className="flex flex-wrap justify-between gap-2 border-b border-ink-border pb-2">
                  <div>
                    <div className="text-sm font-bold">{aktiveVorlage.titel}</div>
                    <div className="text-ink-muted">{aktiveVorlage.rechtsgrundlage}</div>
                  </div>
                  <div className="text-right">
                    <div className="font-semibold">{badge.label}</div>
                    <div className="text-ink-muted">
                      Punkte: {lokaleBewertung.erfuellte_punkte}/{lokaleBewertung.gesamt_punkte}
                      {lokaleBewertung.offene_maengel_anzahl > 0
                        ? ` · Mängel: ${lokaleBewertung.offene_maengel_anzahl}`
                        : ''}
                    </div>
                  </div>
                </div>
                {sperrvermerkAktiv && (
                  <div className="rounded border border-danger-600 bg-danger-50 px-3 py-2 font-semibold text-danger-600">
                    SPERRVERMERK: {serverErgebnis?.sperrvermerk_text ?? aktiveVorlage.sperrvermerk_hinweis}
                  </div>
                )}
                {serverErgebnis?.offene_maengel && serverErgebnis.offene_maengel.length > 0 && (
                  <div className="space-y-1">
                    <div className="font-semibold text-ink">Dokumentierte Mängel:</div>
                    <ul className="list-disc pl-5 text-ink-muted">
                      {serverErgebnis.offene_maengel.map((m) => (
                        <li key={m.punkt_id}>
                          <span className="font-medium text-ink">#{m.nummer} {m.titel}:</span> {m.notiz}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {serverErgebnis?.pruefsumme_sha256 && (
                  <div className="break-all font-mono text-[11px] text-ink-muted">
                    SHA-256: {serverErgebnis.pruefsumme_sha256}
                  </div>
                )}
              </div>
            ) : vorschauModus === 'markdown' ? (
              <pre className="max-h-72 overflow-auto rounded border border-ink-border bg-surface p-3 text-xs text-ink">
                {serverErgebnis?.exporte?.markdown ??
                  'Bitte zuerst „Protokoll prüfen & Export erzeugen“ ausführen.'}
              </pre>
            ) : (
              <pre className="max-h-72 overflow-auto rounded border border-ink-border bg-surface p-3 text-xs text-ink">
                {serverErgebnis?.exporte?.json_daten
                  ? JSON.stringify(serverErgebnis.exporte.json_daten, null, 2)
                  : 'Bitte zuerst „Protokoll prüfen & Export erzeugen“ ausführen.'}
              </pre>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  );
};
