/**
 * AuftraegePage (MS 2)
 * Backoffice: Liste/Anlegen/Bearbeiten der Abrechnungsaufträge samt
 * Leistungs-CRUD. Der interne Gemeinkosten-Sammelauftrag ist sichtbar,
 * aber ohne Löschen/Deaktivieren (Backend schützt zusätzlich).
 */

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { BarChart3, Briefcase, ClipboardCheck, Filter, FolderKanban } from 'lucide-react';
import { MainLayout } from '../layouts';
import { BereichsHistorieButton } from '../components/audit';
import {
  Card, CardHeader, CardTitle, CardContent,
  Button, ConfirmDialog, ErrorBanner, Spinner, InfoTooltip,
} from '../components/common';
import { LeistungsnachweisPanel } from '../components/analytics';
import { AuftragFormModal, AuftragStandortePanel, LeistungenPanel } from '../components/auftrag';
import { AuftragMerkmaleBox } from '../components/auftrag/AuftragMerkmaleBox';
import { PruefprotokollAssistent } from '../components/auftraege/PruefprotokollAssistent';
import { DOMAIN_TOOLTIPS } from '../data/helpContent';
import { useAuth } from '../hooks';
import { getErrorMessage } from '../services/api';
import {
  deleteAuftrag,
  getAuftraege,
  listMerkmalDefinitionen,
  listMerkmalWerte,
  setAuftragStatus,
  type MerkmalDefinition,
} from '../services';
import {
  darfAuswertungExportieren,
  type Auftrag,
  type ProjectStatus,
} from '../types';

const STATUS_OPTIONEN: { wert: ProjectStatus; label: string }[] = [
  { wert: 'aktiv', label: 'Aktiv' },
  { wert: 'pausiert', label: 'Pausiert' },
  { wert: 'abgeschlossen', label: 'Abgeschlossen' },
  { wert: 'archiviert', label: 'Archiviert' },
];

export const AuftraegePage: React.FC = () => {
  const { user, isAdmin, canExportAnalytics } = useAuth();
  const canExport = canExportAnalytics ?? darfAuswertungExportieren(user);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [liste, setListe] = useState<Auftrag[]>([]);
  const [gewaehlt, setGewaehlt] = useState<Auftrag | null>(null);
  const [modalAuftrag, setModalAuftrag] = useState<Auftrag | null | undefined>(undefined);
  const [loeschZiel, setLoeschZiel] = useState<Auftrag | null>(null);
  const [busy, setBusy] = useState(false);
  const [ansicht, setAnsicht] = useState<'stammdaten' | 'leistungsnachweis' | 'pruefprotokolle'>('stammdaten');
  const [nachweisAuftragId, setNachweisAuftragId] = useState('');
  const [auftragMerkmaleDefs, setAuftragMerkmaleDefs] = useState<MerkmalDefinition[]>([]);
  const [auftragMerkmalWerte, setAuftragMerkmalWerte] = useState<
    Record<string, Record<string, string | boolean | null>>
  >({});
  const [auftragMerkmalFilter, setAuftragMerkmalFilter] = useState<Record<string, string>>({});

  const lade = useCallback(async () => {
    try {
      setError(null);
      const [daten, defs, werte] = await Promise.all([
        getAuftraege(),
        listMerkmalDefinitionen({ ziel_typ: 'auftrag' }).catch(() => [] as MerkmalDefinition[]),
        listMerkmalWerte('auftrag').catch(() => []),
      ]);
      setListe(daten);
      setAuftragMerkmaleDefs(defs.filter((d) => d.ist_filterrelevant && d.is_active));
      const wMap: Record<string, Record<string, string | boolean | null>> = {};
      for (const w of werte) {
        if (!wMap[w.entitaet_id]) wMap[w.entitaet_id] = {};
        wMap[w.entitaet_id][w.schluessel] =
          w.datentyp === 'boolean' ? Boolean(w.wert_bool) : w.wert_text ?? '';
      }
      setAuftragMerkmalWerte(wMap);
      setGewaehlt((prev) =>
        prev
          ? daten.find((a) => a.id === prev.id) ?? null
          : daten.find((a) => a.typ !== 'intern') ?? daten[0] ?? null
      );
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  const gefilterteAuftraege = useMemo(() => {
    return liste.filter((a) => {
      for (const def of auftragMerkmaleDefs) {
        const fv = auftragMerkmalFilter[def.schluessel];
        if (!fv) continue;
        const vals = auftragMerkmalWerte[a.id] ?? {};
        const rawVal = vals[def.schluessel];
        if (def.datentyp === 'boolean') {
          if (Boolean(rawVal) !== (fv === 'true')) return false;
        } else if (def.datentyp === 'select') {
          if (String(rawVal ?? '') !== fv) return false;
        } else {
          if (!String(rawVal ?? '').toLowerCase().includes(fv.toLowerCase())) return false;
        }
      }
      return true;
    });
  }, [liste, auftragMerkmaleDefs, auftragMerkmalFilter, auftragMerkmalWerte]);

  useEffect(() => {
    void lade();
  }, [lade]);

  const statusAendern = async (auftrag: Auftrag, status: ProjectStatus) => {
    setBusy(true);
    try {
      await setAuftragStatus(auftrag.id, status);
      toast.success('Status aktualisiert.');
      await lade();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const loesche = async (auftrag: Auftrag) => {
    setBusy(true);
    try {
      await deleteAuftrag(auftrag.id);
      toast.success('Auftrag gelöscht.');
      setLoeschZiel(null);
      await lade();
    } catch (err) {
      toast.error(getErrorMessage(err));
      setLoeschZiel(null);
    } finally {
      setBusy(false);
    }
  };

  const statusBadge = (a: Auftrag): string => {
    const basis = 'rounded px-1.5 py-0.5 text-xs font-medium ';
    if (a.typ === 'intern') return basis + 'bg-primary-100 text-primary-ink';
    switch (a.status) {
      case 'aktiv': return basis + 'bg-green-100 text-green-700';
      case 'pausiert': return basis + 'bg-yellow-100 text-yellow-700';
      case 'abgeschlossen': return basis + 'bg-surface-sunken text-ink-muted';
      default: return basis + 'bg-surface-sunken text-ink-muted';
    }
  };

  if (isLoading) {
    return (
      <MainLayout>
        <CardContent><Spinner size="md" /></CardContent>
      </MainLayout>
    );
  }

  return (
    <MainLayout>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-3xl font-bold text-ink">Aufträge & Leistungen</h1>
            <p className="mt-1 text-ink-muted">
              Abrechnungsaufträge und Tätigkeiten für die Auftragsbuchung (Schicht B)
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div
              role="tablist"
              aria-label="Auftrags-Ansicht"
              className="inline-flex overflow-hidden rounded-md border border-ink-strong bg-surface"
            >
              <button
                type="button"
                role="tab"
                aria-selected={ansicht === 'stammdaten'}
                onClick={() => setAnsicht('stammdaten')}
                className={
                  ansicht === 'stammdaten'
                    ? 'inline-flex min-h-[40px] items-center gap-1.5 bg-primary-600 px-3 text-xs font-semibold text-primary-contrast'
                    : 'inline-flex min-h-[40px] items-center gap-1.5 bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-sunken'
                }
              >
                <Briefcase className="h-3.5 w-3.5" aria-hidden="true" />
                Aufträge &amp; LV
              </button>
              <button
                type="button"
                role="tab"
                data-testid="auftraege-tab-leistungsnachweis"
                aria-selected={ansicht === 'leistungsnachweis'}
                onClick={() => {
                  setNachweisAuftragId('');
                  setAnsicht('leistungsnachweis');
                }}
                className={
                  ansicht === 'leistungsnachweis'
                    ? 'inline-flex min-h-[40px] items-center gap-1.5 bg-primary-600 px-3 text-xs font-semibold text-primary-contrast'
                    : 'inline-flex min-h-[40px] items-center gap-1.5 bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-sunken'
                }
              >
                <BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />
                Leistungsnachweis
              </button>
              <button
                type="button"
                role="tab"
                data-testid="auftraege-tab-pruefprotokolle"
                aria-selected={ansicht === 'pruefprotokolle'}
                onClick={() => setAnsicht('pruefprotokolle')}
                className={
                  ansicht === 'pruefprotokolle'
                    ? 'inline-flex min-h-[40px] items-center gap-1.5 bg-primary-600 px-3 text-xs font-semibold text-primary-contrast'
                    : 'inline-flex min-h-[40px] items-center gap-1.5 bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-sunken'
                }
              >
                <ClipboardCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Prüfprotokolle
              </button>
            </div>
            <BereichsHistorieButton bereich="auftraege" label="Änderungshistorie Aufträge" />
            <Button onClick={() => setModalAuftrag(null)}>Neuer Auftrag</Button>
          </div>
        </div>

        <ErrorBanner message={error} />

        {ansicht === 'leistungsnachweis' ? (
          <LeistungsnachweisPanel initialAuftragId={nachweisAuftragId} canExport={canExport} />
        ) : ansicht === 'pruefprotokolle' ? (
          <PruefprotokollAssistent
            auftragId={gewaehlt?.id}
            auftragBezeichnung={gewaehlt?.name}
          />
        ) : (
        <div className="grid gap-4 lg:grid-cols-[minmax(280px,1fr)_2fr]">
          <Card variant="elevated">
            <CardHeader>
              <div className="flex items-center gap-2">
                <Briefcase className="h-5 w-5 text-primary-ink" />
                <CardTitle>Aufträge ({gefilterteAuftraege.length})</CardTitle>
                <InfoTooltip
                  title={DOMAIN_TOOLTIPS.auftragsbuchung.title}
                  text={DOMAIN_TOOLTIPS.auftragsbuchung.text}
                  align="left"
                />
              </div>
              {auftragMerkmaleDefs.length > 0 && (
                <div className="mt-2 flex flex-wrap items-center gap-1.5">
                  <Filter className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
                  {auftragMerkmaleDefs.map((d) =>
                    d.datentyp === 'boolean' ? (
                      <select
                        key={d.id}
                        aria-label={`Auftragsfilter ${d.bezeichnung}`}
                        value={auftragMerkmalFilter[d.schluessel] ?? ''}
                        onChange={(e) =>
                          setAuftragMerkmalFilter((p) => ({ ...p, [d.schluessel]: e.target.value }))
                        }
                        className="min-h-[34px] rounded border border-ink-border bg-surface px-2 text-xs text-ink"
                      >
                        <option value="">{d.bezeichnung}: Alle</option>
                        <option value="true">{d.bezeichnung}: Ja</option>
                        <option value="false">{d.bezeichnung}: Nein</option>
                      </select>
                    ) : d.datentyp === 'select' ? (
                      <select
                        key={d.id}
                        aria-label={`Auftragsfilter ${d.bezeichnung}`}
                        value={auftragMerkmalFilter[d.schluessel] ?? ''}
                        onChange={(e) =>
                          setAuftragMerkmalFilter((p) => ({ ...p, [d.schluessel]: e.target.value }))
                        }
                        className="min-h-[34px] rounded border border-ink-border bg-surface px-2 text-xs text-ink"
                      >
                        <option value="">{d.bezeichnung}: Alle</option>
                        {(d.optionen || []).map((opt) => (
                          <option key={opt} value={opt}>
                            {d.bezeichnung}: {opt}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <input
                        key={d.id}
                        type="text"
                        placeholder={d.bezeichnung}
                        value={auftragMerkmalFilter[d.schluessel] ?? ''}
                        onChange={(e) =>
                          setAuftragMerkmalFilter((p) => ({ ...p, [d.schluessel]: e.target.value }))
                        }
                        className="min-h-[34px] w-32 rounded border border-ink-border bg-surface px-2 text-xs text-ink"
                      />
                    )
                  )}
                </div>
              )}
            </CardHeader>
            <CardContent>
              <div className="space-y-1">
                {gefilterteAuftraege.map((a) => (
                  <button
                    key={a.id}
                    type="button"
                    onClick={() => setGewaehlt(a)}
                    className={
                      'w-full rounded-md px-3 py-2 text-left text-sm transition-colors duration-150 ' +
                      (gewaehlt?.id === a.id
                        ? 'bg-primary-50 text-primary-ink ring-1 ring-primary-300'
                        : 'text-ink hover:bg-surface-sunken')
                    }
                  >
                    <span className="flex items-center justify-between gap-2">
                      <span className="truncate font-medium">
                        {a.name}
                        {a.nummer ? ' (' + a.nummer + ')' : ''}
                      </span>
                      <span className={statusBadge(a)}>
                        {a.typ === 'intern' ? 'intern' : a.status}
                      </span>
                    </span>
                    {a.kunde && <span className="block truncate text-xs text-ink-muted">{a.kunde}</span>}
                  </button>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card variant="elevated">
            {gewaehlt ? (
              <>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <CardTitle>
                      {gewaehlt.name}
                      {gewaehlt.nummer ? ' (' + gewaehlt.nummer + ')' : ''}
                    </CardTitle>
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          setNachweisAuftragId(gewaehlt.id);
                          setAnsicht('leistungsnachweis');
                        }}
                        className="inline-flex items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surface-sunken"
                      >
                        <BarChart3 className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
                        Leistungsnachweis
                      </button>
                      <Link
                        to={`/auftraege/${gewaehlt.id}`}
                        className="inline-flex items-center gap-1.5 rounded-md border border-primary-300 bg-primary-50 px-3 py-1.5 text-xs font-semibold text-primary-ink hover:bg-primary-100"
                      >
                        <FolderKanban className="h-3.5 w-3.5" aria-hidden="true" />
                        Bauakte &amp; Fotos
                      </Link>
                      <Button variant="secondary" size="sm" onClick={() => setModalAuftrag(gewaehlt)}>
                        Bearbeiten
                      </Button>
                      {gewaehlt.typ !== 'intern' && (
                        <Button variant="danger" size="sm" onClick={() => setLoeschZiel(gewaehlt)}>
                          Löschen
                        </Button>
                      )}
                    </div>
                  </div>
                </CardHeader>
                <CardContent>
                  {gewaehlt.typ === 'intern' ? (
                    <p className="mb-3 rounded-md bg-primary-50 px-3 py-2 text-xs text-primary-ink">
                      Interner Gemeinkosten-Sammelauftrag — immer aktiv und buchbar,
                      nicht löschbar oder deaktivierbar.
                    </p>
                  ) : (
                    <div className="mb-3 flex flex-wrap items-center gap-2">
                      <label htmlFor="status-select" className="text-sm font-medium text-ink">
                        Status
                      </label>
                      <select
                        id="status-select"
                        value={gewaehlt.status}
                        disabled={busy}
                        onChange={(e) => void statusAendern(gewaehlt, e.target.value as ProjectStatus)}
                        className="rounded-md border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-1 focus:ring-primary-500"
                      >
                        {STATUS_OPTIONEN.map((o) => (
                          <option key={o.wert} value={o.wert}>{o.label}</option>
                        ))}
                      </select>
                      {gewaehlt.kunde && <span className="text-sm text-ink-muted">Kunde: {gewaehlt.kunde}</span>}
                      {gewaehlt.start_datum && (
                        <span className="text-sm text-ink-muted">ab {gewaehlt.start_datum}</span>
                      )}
                      {gewaehlt.ende_datum && (
                        <span className="text-sm text-ink-muted">bis {gewaehlt.ende_datum}</span>
                      )}
                    </div>
                  )}
                  <h3 className="mb-1 text-sm font-semibold text-ink">Leistungen / Tätigkeiten (4-Quadranten: Produktiv × Bezahlt)</h3>
                  <LeistungenPanel auftrag={gewaehlt} kannBearbeiten={isAdmin} />
                  <AuftragMerkmaleBox auftragId={gewaehlt.id} canEdit={isAdmin} onUpdated={lade} />
                  {gewaehlt.typ !== 'intern' && (
                    <AuftragStandortePanel
                      auftragId={gewaehlt.id}
                      defaultAdresse={gewaehlt.adresse}
                      kannBearbeiten={isAdmin}
                      onChanged={lade}
                    />
                  )}
                </CardContent>
              </>
            ) : (
              <CardContent>
                <p className="text-sm text-ink-muted">
                  Auftrag links wählen oder neu anlegen.
                </p>
              </CardContent>
            )}
          </Card>
        </div>
        )}
      </div>

      {modalAuftrag !== undefined && (
        <AuftragFormModal
          auftrag={modalAuftrag}
          onClose={() => setModalAuftrag(undefined)}
          onSaved={lade}
        />
      )}

      <ConfirmDialog
        isOpen={loeschZiel !== null}
        title="Auftrag löschen?"
        message={'„' + (loeschZiel?.name ?? '') + '“ wird entfernt. Bestehende Zeitbuchungen auf diesen Auftrag bleiben als Historie erhalten.'}
        confirmLabel="Löschen"
        isLoading={busy}
        onConfirm={() => loeschZiel && void loesche(loeschZiel)}
        onCancel={() => setLoeschZiel(null)}
      />
    </MainLayout>
  );
};
