/**
 * MerkmalePage (Wave 5) - /merkmale
 * Mandantenspezifische Custom-Attribute fuer Mitarbeiter & Auftraege (Text, Ja/Nein, Auswahl).
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Filter, Lock, Plus, ShieldAlert, SlidersHorizontal, Tag } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Button, Card, CardContent, CardHeader, CardTitle, EmptyState, InlineAlert, Spinner } from '../components/common';
import { useAuth, useModuleFlags } from '../hooks';
import {
  createMerkmalDefinition,
  getErrorMessage,
  listMerkmalDefinitionen,
  updateMerkmalDefinition,
} from '../services';
import type {
  MerkmalDatentyp,
  MerkmalDefinition,
  MerkmalSichtbarkeit,
  MerkmalZielTyp,
} from '../services';
import { cn } from '../utils';

const DATENTYP_LABELS: Record<MerkmalDatentyp, string> = {
  text: 'Freitext / Wert',
  boolean: 'Ja / Nein (Schalter)',
  select: 'Auswahlliste (Dropdown)',
};

const SICHTBARKEIT_LABELS: Record<MerkmalSichtbarkeit, string> = {
  team: 'Team (alle Mitarbeiter)',
  backoffice: 'Backoffice (Dispo, Projektleitung, Kolonnenführer)',
  admin_lohn: 'Nur Admin & Sachbearbeitung Lohn',
};

export const MerkmalePage: React.FC = () => {
  const { user, isAdmin, isReadOnly } = useAuth();
  const { istAktiv } = useModuleFlags();
  const readOnly = isReadOnly || user?.rolle === 'pruefer_readonly';
  const canEdit = isAdmin && !readOnly;
  const [zielFilter, setZielFilter] = useState<'alle' | MerkmalZielTyp>('alle');
  const [includeInactive, setIncludeInactive] = useState(false);
  const [definitionen, setDefinitionen] = useState<MerkmalDefinition[]>([]);
  const [loading, setLoading] = useState(true);
  const [fehler, setFehler] = useState<string | null>(null);
  const [hinweis, setHinweis] = useState<string | null>(null);

  // Neu-Formular
  const [zielTyp, setZielTyp] = useState<MerkmalZielTyp>('mitarbeiter');
  const [bezeichnung, setBezeichnung] = useState('');
  const [schluessel, setSchluessel] = useState('');
  const [datentyp, setDatentyp] = useState<MerkmalDatentyp>('text');
  const [optionenText, setOptionenText] = useState('S, M, L, XL, XXL');
  const [istFilterrelevant, setIstFilterrelevant] = useState(true);
  const [vorneAnzeigen, setVorneAnzeigen] = useState(false);
  const [sichtbarkeit, setSichtbarkeit] = useState<MerkmalSichtbarkeit>('backoffice');
  const [dsgvoRelevant, setDsgvoRelevant] = useState(false);
  const [sortierung, setSortierung] = useState(10);
  const [submitting, setSubmitting] = useState(false);

  // Bearbeiten-Zustand
  const [editing, setEditing] = useState<MerkmalDefinition | null>(null);
  const [editBezeichnung, setEditBezeichnung] = useState('');
  const [editOptionenText, setEditOptionenText] = useState('');
  const [editFilterrelevant, setEditFilterrelevant] = useState(true);
  const [editVorneAnzeigen, setEditVorneAnzeigen] = useState(false);
  const [editSichtbarkeit, setEditSichtbarkeit] = useState<MerkmalSichtbarkeit>('backoffice');
  const [editDsgvo, setEditDsgvo] = useState(false);
  const [editSortierung, setEditSortierung] = useState(0);

  const laden = useCallback(async () => {
    setLoading(true);
    setFehler(null);
    try {
      const list = await listMerkmalDefinitionen({
        ziel_typ: zielFilter === 'alle' ? undefined : zielFilter,
        include_inactive: includeInactive,
      });
      setDefinitionen(list);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [zielFilter, includeInactive]);

  useEffect(() => {
    void laden();
  }, [laden]);

  const parseOptionen = (raw: string): string[] =>
    raw
      .split(/[\n,]+/)
      .map((s) => s.trim())
      .filter(Boolean);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!bezeichnung.trim()) return;
    setSubmitting(true);
    setFehler(null);
    setHinweis(null);
    try {
      const optionen = datentyp === 'select' ? parseOptionen(optionenText) : undefined;
      if (datentyp === 'select' && (!optionen || optionen.length === 0)) {
        setFehler('Bitte mindestens eine Auswahloption angeben (kommagetrennt).');
        setSubmitting(false);
        return;
      }
      await createMerkmalDefinition({
        ziel_typ: zielTyp,
        bezeichnung: bezeichnung.trim(),
        schluessel: schluessel.trim() || undefined,
        datentyp,
        optionen,
        ist_filterrelevant: istFilterrelevant,
        vorne_anzeigen: vorneAnzeigen,
        sichtbarkeit,
        dsgvo_relevant: dsgvoRelevant,
        sortierung: Number.isFinite(sortierung) ? sortierung : 0,
      });
      setBezeichnung('');
      setSchluessel('');
      setHinweis('Merkmal-Definition erfolgreich angelegt.');
      await laden();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const openEdit = (d: MerkmalDefinition) => {
    setEditing(d);
    setEditBezeichnung(d.bezeichnung);
    setEditOptionenText((d.optionen || []).join(', '));
    setEditFilterrelevant(d.ist_filterrelevant);
    setEditVorneAnzeigen(d.vorne_anzeigen);
    setEditSichtbarkeit(d.sichtbarkeit);
    setEditDsgvo(d.dsgvo_relevant);
    setEditSortierung(d.sortierung);
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setSubmitting(true);
    setFehler(null);
    setHinweis(null);
    try {
      await updateMerkmalDefinition(editing.id, {
        bezeichnung: editBezeichnung.trim(),
        optionen: editing.datentyp === 'select' ? parseOptionen(editOptionenText) : undefined,
        ist_filterrelevant: editFilterrelevant,
        vorne_anzeigen: editVorneAnzeigen,
        sichtbarkeit: editSichtbarkeit,
        dsgvo_relevant: editDsgvo,
        sortierung: editSortierung,
      });
      setEditing(null);
      setHinweis('Merkmal-Definition aktualisiert.');
      await laden();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const toggleFlag = async (
    def: MerkmalDefinition,
    field: 'is_active' | 'ist_filterrelevant' | 'vorne_anzeigen'
  ) => {
    setFehler(null);
    try {
      await updateMerkmalDefinition(def.id, { [field]: !def[field] });
      await laden();
    } catch (err) {
      setFehler(getErrorMessage(err));
    }
  };

  return (
    <MainLayout>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-col items-start gap-3 sm:flex-row sm:items-center">
            {isAdmin ? (
              <Link
                to="/einstellungen"
                className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink hover:bg-surface-sunken"
              >
                <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                Einstellungen
              </Link>
            ) : (
              <Link
                to="/cockpit"
                className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink hover:bg-surface-sunken"
              >
                <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                Leitstelle
              </Link>
            )}
            <div>
              <h1 className="text-2xl font-bold text-ink">Flexible Merkmale (Eigene Felder)</h1>
              <p className="text-sm text-ink-muted">
                Eigene Felder für Mitarbeiter (z. B. Konfektionsgröße, Arbeitsschuhgröße) und Aufträge (z. B. Kranzugang).
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/mitarbeiter"
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink hover:bg-surface-sunken"
            >
              Zu Mitarbeiter
            </Link>
            {!readOnly && istAktiv('auftragsbuchung') && (
              <Link
                to="/auftraege"
                className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink hover:bg-surface-sunken"
              >
                Zu Aufträgen
              </Link>
            )}
          </div>
        </div>

        {fehler && <InlineAlert variant="danger" title="Fehler">{fehler}</InlineAlert>}
        {hinweis && (
          <InlineAlert variant="success" title="Gespeichert">
            {hinweis}
          </InlineAlert>
        )}

        {/* Neu anlegen */}
        {canEdit && (
        <Card variant="bordered">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Plus className="h-4 w-4 text-primary-ink" aria-hidden="true" />
              Neues Merkmal definieren
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreate} className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <div>
                <label htmlFor="merkmal-ziel-typ" className="mb-1 block text-xs font-medium text-ink">Zielobjekt</label>
                <select
                  id="merkmal-ziel-typ"
                  value={zielTyp}
                  onChange={(e) => setZielTyp(e.target.value as MerkmalZielTyp)}
                  className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                >
                  <option value="mitarbeiter">Mitarbeiter</option>
                  <option value="auftrag">Auftrag</option>
                </select>
              </div>
              <div>
                <label htmlFor="merkmal-bezeichnung" className="mb-1 block text-xs font-medium text-ink">Bezeichnung *</label>
                <input
                  id="merkmal-bezeichnung"
                  type="text"
                  required
                  value={bezeichnung}
                  onChange={(e) => setBezeichnung(e.target.value)}
                  placeholder="z. B. Konfektionsgröße oder Kranzugang"
                  className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                />
              </div>
              <div>
                <label htmlFor="merkmal-schluessel" className="mb-1 block text-xs font-medium text-ink">
                  Technischer Schlüssel (optional)
                </label>
                <input
                  id="merkmal-schluessel"
                  type="text"
                  value={schluessel}
                  onChange={(e) => setSchluessel(e.target.value.toLowerCase())}
                  placeholder="z. B. konfektionsgroesse"
                  className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 font-mono text-sm text-ink"
                />
              </div>
              <div>
                <label htmlFor="merkmal-datentyp" className="mb-1 block text-xs font-medium text-ink">Datentyp</label>
                <select
                  id="merkmal-datentyp"
                  value={datentyp}
                  onChange={(e) => setDatentyp(e.target.value as MerkmalDatentyp)}
                  className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                >
                  <option value="text">Freitext / Zahlwert</option>
                  <option value="boolean">Ja / Nein (Schalter)</option>
                  <option value="select">Auswahlliste (Dropdown)</option>
                </select>
              </div>
              <div>
                <label htmlFor="merkmal-sichtbarkeit" className="mb-1 block text-xs font-medium text-ink">Sichtbarkeit (Datenschutz)</label>
                <select
                  id="merkmal-sichtbarkeit"
                  value={sichtbarkeit}
                  onChange={(e) => setSichtbarkeit(e.target.value as MerkmalSichtbarkeit)}
                  className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                >
                  <option value="team">{SICHTBARKEIT_LABELS.team}</option>
                  <option value="backoffice">{SICHTBARKEIT_LABELS.backoffice}</option>
                  <option value="admin_lohn">{SICHTBARKEIT_LABELS.admin_lohn}</option>
                </select>
              </div>
              <div>
                <label htmlFor="merkmal-sortierung" className="mb-1 block text-xs font-medium text-ink">Sortierung</label>
                <input
                  id="merkmal-sortierung"
                  type="number"
                  min={0}
                  max={10000}
                  value={sortierung}
                  onChange={(e) => setSortierung(Number(e.target.value) || 0)}
                  className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                />
              </div>

              {datentyp === 'select' && (
                <div className="md:col-span-3">
                  <label htmlFor="merkmal-optionen" className="mb-1 block text-xs font-medium text-ink">
                    Auswahloptionen (kommagetrennt oder zeilenweise) *
                  </label>
                  <input
                    id="merkmal-optionen"
                    type="text"
                    value={optionenText}
                    onChange={(e) => setOptionenText(e.target.value)}
                    placeholder="S, M, L, XL, XXL"
                    className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                  />
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {parseOptionen(optionenText).map((opt) => (
                      <span
                        key={opt}
                        className="rounded border border-ink-border bg-surface-sunken px-2 py-0.5 text-xs text-ink"
                      >
                        {opt}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              <div className="flex flex-wrap items-center gap-6 md:col-span-3">
                <label className="inline-flex min-h-[44px] cursor-pointer items-center gap-2 text-sm text-ink">
                  <input
                    type="checkbox"
                    checked={istFilterrelevant}
                    onChange={(e) => setIstFilterrelevant(e.target.checked)}
                    className="h-4 w-4 accent-primary-600"
                  />
                  <Filter className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
                  Als Filter &amp; Tabellenspalte anbieten
                </label>
                <label className="inline-flex min-h-[44px] cursor-pointer items-center gap-2 text-sm text-ink">
                  <input
                    type="checkbox"
                    checked={vorneAnzeigen}
                    onChange={(e) => setVorneAnzeigen(e.target.checked)}
                    className="h-4 w-4 accent-primary-600"
                  />
                  Vorne auf Karten/Listen hervorheben
                </label>
                <label className="inline-flex min-h-[44px] cursor-pointer items-center gap-2 text-sm text-ink">
                  <input
                    type="checkbox"
                    checked={dsgvoRelevant}
                    onChange={(e) => setDsgvoRelevant(e.target.checked)}
                    className="h-4 w-4 accent-primary-600"
                  />
                  <ShieldAlert className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
                  DSGVO-relevant (wird bei Konto-Anonymisierung entfernt)
                </label>
              </div>

              <div className="md:col-span-3 flex justify-end">
                <Button type="submit" isLoading={submitting}>
                  <Plus className="me-1.5 h-4 w-4" aria-hidden="true" />
                  Merkmal anlegen
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
        )}

        {/* Filterleiste */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            {(['alle', 'mitarbeiter', 'auftrag'] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setZielFilter(t)}
                className={cn(
                  'min-h-[44px] rounded-md border px-3 py-1.5 text-sm font-medium transition-colors',
                  zielFilter === t
                    ? 'border-primary-600 bg-primary-600 text-primary-contrast'
                    : 'border-ink-border bg-surface text-ink hover:bg-surface-sunken'
                )}
              >
                {t === 'alle' ? 'Alle' : t === 'mitarbeiter' ? 'Mitarbeiter' : 'Aufträge'}
              </button>
            ))}
          </div>
          <label className="inline-flex min-h-[44px] cursor-pointer items-center gap-2 text-sm text-ink">
            <input
              type="checkbox"
              checked={includeInactive}
              onChange={(e) => setIncludeInactive(e.target.checked)}
              className="h-4 w-4 accent-primary-600"
            />
            Deaktivierte Merkmale anzeigen
          </label>
        </div>

        {/* Liste */}
        {loading ? (
          <Spinner size="lg" className="py-12" />
        ) : definitionen.length === 0 ? (
          <EmptyState
            icon={Tag}
            title="Noch keine Merkmale angelegt"
            description="Legen Sie oben eigene Mitarbeiter- oder Auftragsmerkmale an."
          />
        ) : (
          <div className="overflow-x-auto rounded-lg border border-ink-border bg-surface">
            <table className="min-w-full divide-y divide-ink-border text-sm">
              <thead className="bg-surface-sunken text-left text-xs font-semibold text-ink-muted">
                <tr>
                  <th className="px-4 py-3">Ziel</th>
                  <th className="px-4 py-3">Bezeichnung / Schlüssel</th>
                  <th className="px-4 py-3">Typ &amp; Optionen</th>
                  <th className="px-4 py-3">Filter &amp; Anzeige</th>
                  <th className="px-4 py-3">Sichtbarkeit</th>
                  <th className="px-4 py-3">Status</th>
                  {canEdit && <th className="px-4 py-3 text-right">Aktionen</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-border">
                {definitionen.map((d) => (
                  <tr key={d.id} className={cn(!d.is_active && 'opacity-60')}>
                    <td className="px-4 py-3">
                      <span className="inline-flex rounded bg-surface-sunken px-2 py-0.5 text-xs font-medium text-ink">
                        {d.ziel_typ === 'mitarbeiter' ? 'Mitarbeiter' : 'Auftrag'}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-ink">{d.bezeichnung}</div>
                      <div className="font-mono text-xs text-ink-muted">{d.schluessel}</div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="text-ink">{DATENTYP_LABELS[d.datentyp]}</div>
                      {d.datentyp === 'select' && d.optionen && (
                        <div className="mt-1 flex flex-wrap gap-1">
                          {d.optionen.map((opt) => (
                            <span
                              key={opt}
                              className="rounded border border-ink-border bg-surface-sunken px-1.5 py-0.5 text-xs text-ink"
                            >
                              {opt}
                            </span>
                          ))}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 space-y-1">
                      {canEdit ? (
                        <>
                          <button
                            type="button"
                            onClick={() => void toggleFlag(d, 'ist_filterrelevant')}
                            className={cn(
                              'me-1.5 inline-flex min-h-[32px] items-center gap-1 rounded px-2 py-0.5 text-xs font-medium',
                              d.ist_filterrelevant
                                ? 'bg-emerald-100 text-emerald-800'
                                : 'bg-surface-sunken text-ink-muted'
                            )}
                          >
                            <Filter className="h-3 w-3" aria-hidden="true" />
                            {d.ist_filterrelevant ? 'Filterbar' : 'Nicht filterbar'}
                          </button>
                          <button
                            type="button"
                            onClick={() => void toggleFlag(d, 'vorne_anzeigen')}
                            className={cn(
                              'inline-flex min-h-[32px] items-center gap-1 rounded px-2 py-0.5 text-xs font-medium',
                              d.vorne_anzeigen
                                ? 'bg-amber-100 text-amber-800'
                                : 'bg-surface-sunken text-ink-muted'
                            )}
                          >
                            {d.vorne_anzeigen ? 'Vorne sichtbar' : 'Nur Detail'}
                          </button>
                        </>
                      ) : (
                        <>
                          <span
                            className={cn(
                              'me-1.5 inline-flex min-h-[32px] items-center gap-1 rounded px-2 py-0.5 text-xs font-medium',
                              d.ist_filterrelevant
                                ? 'bg-emerald-100 text-emerald-800'
                                : 'bg-surface-sunken text-ink-muted'
                            )}
                          >
                            <Filter className="h-3 w-3" aria-hidden="true" />
                            {d.ist_filterrelevant ? 'Filterbar' : 'Nicht filterbar'}
                          </span>
                          <span
                            className={cn(
                              'inline-flex min-h-[32px] items-center gap-1 rounded px-2 py-0.5 text-xs font-medium',
                              d.vorne_anzeigen
                                ? 'bg-amber-100 text-amber-800'
                                : 'bg-surface-sunken text-ink-muted'
                            )}
                          >
                            {d.vorne_anzeigen ? 'Vorne sichtbar' : 'Nur Detail'}
                          </span>
                        </>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs text-ink">
                      <div className="flex items-center gap-1">
                        <Lock className="h-3 w-3 text-ink-muted" aria-hidden="true" />
                        <span>{SICHTBARKEIT_LABELS[d.sichtbarkeit]}</span>
                      </div>
                      {d.dsgvo_relevant && (
                        <span className="mt-1 inline-block rounded bg-amber-100 px-1.5 py-0.5 text-[11px] font-medium text-amber-900">
                          DSGVO-relevant
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      {canEdit ? (
                        <button
                          type="button"
                          onClick={() => void toggleFlag(d, 'is_active')}
                          className={cn(
                            'inline-flex min-h-[32px] items-center gap-1 rounded px-2 py-0.5 text-xs font-medium',
                            d.is_active
                              ? 'bg-green-100 text-green-800'
                              : 'bg-red-100 text-red-800'
                          )}
                        >
                          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                          {d.is_active ? 'Aktiv' : 'Deaktiviert'}
                        </button>
                      ) : (
                        <span
                          className={cn(
                            'inline-flex min-h-[32px] items-center gap-1 rounded px-2 py-0.5 text-xs font-medium',
                            d.is_active
                              ? 'bg-green-100 text-green-800'
                              : 'bg-red-100 text-red-800'
                          )}
                        >
                          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                          {d.is_active ? 'Aktiv' : 'Deaktiviert'}
                        </span>
                      )}
                    </td>
                    {canEdit && (
                      <td className="px-4 py-3 text-right">
                        <Button variant="secondary" size="sm" onClick={() => openEdit(d)}>
                          <SlidersHorizontal className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
                          Bearbeiten
                        </Button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Bearbeiten-Dialog */}
        {editing && (
          <div
            className="fixed inset-0 z-50 flex items-center justify-center bg-scrim p-4"
            role="dialog"
            aria-modal="true"
            aria-labelledby="merkmal-edit-title"
          >
            <div className="w-full max-w-lg rounded-xl border border-ink-border bg-surface p-6 shadow-lg">
              <h2 id="merkmal-edit-title" className="text-lg font-bold text-ink">
                Merkmal bearbeiten ({editing.schluessel})
              </h2>
              <form onSubmit={handleSaveEdit} className="mt-4 space-y-4">
                <div>
                  <label htmlFor="merkmal-edit-bezeichnung" className="mb-1 block text-xs font-medium text-ink">Bezeichnung *</label>
                  <input
                    id="merkmal-edit-bezeichnung"
                    type="text"
                    required
                    value={editBezeichnung}
                    onChange={(e) => setEditBezeichnung(e.target.value)}
                    className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                  />
                </div>
                {editing.datentyp === 'select' && (
                  <div>
                    <label htmlFor="merkmal-edit-optionen" className="mb-1 block text-xs font-medium text-ink">
                      Auswahloptionen (kommagetrennt)
                    </label>
                    <input
                      id="merkmal-edit-optionen"
                      type="text"
                      value={editOptionenText}
                      onChange={(e) => setEditOptionenText(e.target.value)}
                      className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                    />
                  </div>
                )}
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label htmlFor="merkmal-edit-sichtbarkeit" className="mb-1 block text-xs font-medium text-ink">Sichtbarkeit</label>
                    <select
                      id="merkmal-edit-sichtbarkeit"
                      value={editSichtbarkeit}
                      onChange={(e) => setEditSichtbarkeit(e.target.value as MerkmalSichtbarkeit)}
                      className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                    >
                      <option value="team">Team</option>
                      <option value="backoffice">Backoffice</option>
                      <option value="admin_lohn">Admin &amp; Lohn</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="merkmal-edit-sortierung" className="mb-1 block text-xs font-medium text-ink">Sortierung</label>
                    <input
                      id="merkmal-edit-sortierung"
                      type="number"
                      value={editSortierung}
                      onChange={(e) => setEditSortierung(Number(e.target.value) || 0)}
                      className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                    />
                  </div>
                </div>
                <div className="space-y-2">
                  <label className="flex min-h-[36px] items-center gap-2 text-sm text-ink">
                    <input
                      type="checkbox"
                      checked={editFilterrelevant}
                      onChange={(e) => setEditFilterrelevant(e.target.checked)}
                      className="h-4 w-4 accent-primary-600"
                    />
                    Filter- und spaltenrelevant
                  </label>
                  <label className="flex min-h-[36px] items-center gap-2 text-sm text-ink">
                    <input
                      type="checkbox"
                      checked={editVorneAnzeigen}
                      onChange={(e) => setEditVorneAnzeigen(e.target.checked)}
                      className="h-4 w-4 accent-primary-600"
                    />
                    Vorne in Tabellen/Karten anzeigen
                  </label>
                  <label className="flex min-h-[36px] items-center gap-2 text-sm text-ink">
                    <input
                      type="checkbox"
                      checked={editDsgvo}
                      onChange={(e) => setEditDsgvo(e.target.checked)}
                      className="h-4 w-4 accent-primary-600"
                    />
                    DSGVO-relevant (Anonymisierung)
                  </label>
                </div>
                <div className="flex justify-end gap-2 pt-2">
                  <Button type="button" variant="secondary" onClick={() => setEditing(null)}>
                    Abbrechen
                  </Button>
                  <Button type="submit" isLoading={submitting}>
                    Änderungen speichern
                  </Button>
                </div>
              </form>
            </div>
          </div>
        )}
      </div>
    </MainLayout>
  );
};
