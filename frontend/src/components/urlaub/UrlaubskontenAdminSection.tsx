/**
 * Admin-Verwaltung für Jahres-Urlaubskonten (Anlage, Bearbeitung & Übersicht).
 */

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Save, X } from 'lucide-react';
import { Button, ErrorBanner, InlineAlert } from '../common';
import {
  getErrorMessage,
  updateKonto,
  type KontoMitStand,
} from '../../services';
import { validateUrlaubskontoInput, vertreterOptionen } from '../../pages/urlaubskontoUtils';
import { useFokusInsBild, type Meldung } from '../../hooks';
import { KontenTabelle } from './KontenTabelle';
import { ListenSuche } from './ListenPagingLeiste';
import { UrlaubskontoCreateForm } from './UrlaubskontoCreateForm';

interface MitarbeiterOption {
  id: string;
  name: string;
}

/** Suche und Blättern laufen beim Server (#124); die Seite hält dazu den Zustand. */
interface KontenListeSteuerung {
  total: number;
  page: number;
  pageSize: number;
  suche: string;
  /** Entprellter Suchbegriff, nach dem die Tabelle gerade gefiltert ist. */
  sucheAktiv: string;
  onSucheChange: (next: string) => void;
  onPageChange: (nextPage: number) => void;
  onPageSizeChange: (nextSize: number) => void;
}

/** Die Erfolgsmeldung steht dort, wo gearbeitet wurde (#220): im Anlageformular oder an der Stelle des Bearbeitungsformulars. */
interface Erfolg extends Meldung {
  ort: 'anlage' | 'bearbeiten';
  /** Jahr, für das gemeldet wurde: Mit seinem Wechsel baut das Anlageformular neu auf und bekäme sonst einen Renderung lang die alte Meldung. */
  jahr: number;
}

interface Props {
  jahr: number;
  konten: KontoMitStand[];
  kontenFehler: string;
  mitarbeiter: MitarbeiterOption[];
  liste: KontenListeSteuerung;
  /** Nach Anlage oder Bearbeitung; die Seite lädt die Liste daraufhin vom Server neu. */
  onKontenChanged: (geaendert: KontoMitStand) => void;
}

export const UrlaubskontenAdminSection: React.FC<Props> = ({
  jahr,
  konten,
  kontenFehler,
  mitarbeiter,
  liste,
  onKontenChanged,
}) => {
  const [erfolg, setErfolg] = useState<Erfolg | null>(null);

  const [editId, setEditId] = useState<string | null>(null);
  const [eAnspruch, setEAnspruch] = useState('');
  const [eUebertrag, setEUebertrag] = useState('');
  const [eVertreter, setEVertreter] = useState('');
  const [eEintritt, setEEintritt] = useState('');
  const [eAustritt, setEAustritt] = useState('');
  const [eNotiz, setENotiz] = useState('');
  const [eSaving, setESaving] = useState(false);
  const [eFehler, setEFehler] = useState<Meldung | null>(null);
  const bereich = useRef<HTMLElement>(null);

  // Antworten kommen an, auch wenn inzwischen das Jahr gewechselt wurde: Meldung und Fehler
  // gelten nur für das Jahr, das noch gewählt ist (#223); das gespeicherte Konto gilt für die Seite.
  const jahrAktuell = useRef(jahr);
  jahrAktuell.current = jahr;

  useEffect(() => {
    setEditId(null);
    setEFehler(null);
    setErfolg(null);
  }, [jahr]);

  const nameLookup = useMemo(() => {
    const map = new Map<string, string>();
    for (const m of mitarbeiter) map.set(m.id, m.name);
    return map;
  }, [mitarbeiter]);

  const resolveDisplayName = useCallback(
    (zeile: KontoMitStand) =>
      zeile.konto.mitarbeiter_name ||
      nameLookup.get(zeile.konto.user_id) ||
      zeile.konto.user_id.slice(0, 8),
    [nameLookup],
  );

  const editingRow = useMemo(
    () => (editId ? konten.find((k) => k.konto.id === editId) ?? null : null),
    [editId, konten],
  );
  // Der eingetragene Vertreter steht zur Wahl, auch wenn er ausgeschieden ist und
  // darum in der Auswahl fehlt: Das Formular sendet nur, was es zeigt (#222).
  const vertreterWaehler = useMemo(
    () => (editingRow ? vertreterOptionen(editingRow.konto, mitarbeiter, nameLookup) : []),
    [editingRow, mitarbeiter, nameLookup],
  );

  // Blättern oder Suchen legt eine andere Seite vor: endet die Bearbeitung, statt sie mit
  // alten Feldwerten wieder einzublenden, sobald die Zeile zurückkommt.
  if (editId && !editingRow) {
    setEditId(null);
  }

  const startEdit = useCallback((zeile: KontoMitStand) => {
    setEditId(zeile.konto.id);
    setEAnspruch(String(zeile.konto.jahresanspruch_tage));
    setEUebertrag(String(zeile.konto.uebertrag_tage));
    setEVertreter(zeile.konto.vertreter_id ?? '');
    setEEintritt(zeile.konto.eintrittsdatum ?? '');
    setEAustritt(zeile.konto.austrittsdatum ?? '');
    setENotiz(zeile.konto.notiz ?? '');
    setEFehler(null);
    setErfolg(null);
  }, []);

  // Der Fokus ging beim Öffnen ins Formular: "Abbrechen" bringt ihn zurück zur Zeile (#220).
  const cancelEdit = useCallback(() => {
    setEditId(null);
    setEFehler(null);
    bereich.current
      ?.querySelector<HTMLButtonElement>(`button[data-konto-id="${CSS.escape(editId ?? '')}"]`)
      ?.focus();
  }, [editId]);

  const kontoSpeichern = useCallback(
    async (ev: React.FormEvent) => {
      ev.preventDefault();
      if (!editingRow) return;
      setEFehler(null);
      setErfolg(null);
      const check = validateUrlaubskontoInput({
        userId: editingRow.konto.user_id,
        anspruchStr: eAnspruch,
        uebertragStr: eUebertrag,
        vertreterId: eVertreter,
        eintrittsdatum: eEintritt,
        austrittsdatum: eAustritt,
        notiz: eNotiz,
        uebertragRequired: true,
      });
      if (!check.ok) {
        setEFehler({ text: check.error });
        return;
      }
      setESaving(true);
      try {
        const updated = await updateKonto(editingRow.konto.id, check.values);
        // Gespeichert ist gespeichert, auch wenn inzwischen ein anderes Jahr gewählt ist: Die Matrix liest
        // danach neu (#221); Meldung und Fehler bleiben beim Jahr des Speicherns (#223).
        onKontenChanged(updated);
        if (jahrAktuell.current !== jahr) return;
        const empName = resolveDisplayName(updated);
        setErfolg({
          text: `Urlaubskonto für ${empName} (${jahr}) gespeichert.`,
          ort: 'bearbeiten',
          jahr,
        });
        setEditId(null);
      } catch (e) {
        if (jahrAktuell.current === jahr) setEFehler({ text: getErrorMessage(e) });
      } finally {
        setESaving(false);
      }
    },
    [editingRow, eAnspruch, eUebertrag, eVertreter, eEintritt, eAustritt, eNotiz, onKontenChanged, resolveDisplayName, jahr],
  );

  // Das Anlage-Formular meldet auch nach seinem Neuaufbau für ein anderes Jahr: Die Meldung
  // des alten Jahres bleibt draußen.
  const erfolgMelden = useCallback(
    (text: string) => {
      if (jahrAktuell.current === jahr) setErfolg(text ? { text, ort: 'anlage', jahr } : null);
    },
    [jahr],
  );

  // Die Renderung des Jahreswechsels trägt die alte Meldung noch: Sie gilt nicht für das neue Jahr,
  // und der Hook würde sie ins Bild holen. Erst der Effekt darüber räumt sie weg.
  const erfolgAktuell = erfolg?.jahr === jahr ? erfolg : null;

  // Formular und Meldungen erscheinen unter der Tabelle, oft außerhalb des Bildausschnitts,
  // in dem jemand gerade klickt oder absendet: Fokus und Bildlauf führen dorthin (#220).
  const editBlick = useFokusInsBild<HTMLFormElement>(editId);
  const editFehlerBlick = useFokusInsBild<HTMLDivElement>(eFehler);
  const erfolgBlick = useFokusInsBild<HTMLDivElement>(erfolgAktuell?.ort === 'bearbeiten' ? erfolgAktuell : null);

  return (
    <section
      ref={bereich}
      aria-labelledby="konten-heading"
      className="space-y-4 rounded-lg border border-ink-border bg-surface p-4 shadow-[0_1px_2px_rgba(0,0,0,0.04)] sm:p-5"
      data-testid="urlaubskonten-admin-section"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-baseline gap-2">
          <h2 id="konten-heading" className="text-lg font-semibold text-ink">
            Urlaubskonten aller Mitarbeiter ({jahr})
          </h2>
          <span className="text-xs text-ink-muted tabular-nums" data-testid="konten-total-badge">
            {liste.total} Konten
          </span>
        </div>
        <ListenSuche
          value={liste.suche}
          onChange={liste.onSucheChange}
          placeholder="Mitarbeiter / PNr. suchen…"
          ariaLabel="Urlaubskonten nach Mitarbeiter oder Personalnummer suchen"
          testId="konten-suche"
        />
      </div>

      {kontenFehler && (
        <ErrorBanner message={`Urlaubskonten konnten nicht geladen werden: ${kontenFehler}`} />
      )}

      <KontenTabelle
        jahr={jahr}
        konten={konten}
        nameLookup={nameLookup}
        resolveDisplayName={resolveDisplayName}
        editId={editId}
        onStartEdit={startEdit}
        total={liste.total}
        page={liste.page}
        pageSize={liste.pageSize}
        sucheAktiv={liste.sucheAktiv}
        fehler={!!kontenFehler}
        onPageChange={liste.onPageChange}
        onPageSizeChange={liste.onPageSizeChange}
      />

      {editingRow && (
        <form
          ref={editBlick}
          onSubmit={kontoSpeichern}
          noValidate
          tabIndex={-1}
          aria-labelledby="urlaubskonto-edit-heading"
          data-testid="urlaubskonto-edit-form"
          className="scroll-mt-4 scroll-mb-20 space-y-3 rounded-md border border-primary-600/40 border-l-[3px] border-l-primary-600 bg-surface-canvas p-4 md:scroll-mb-0"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3
              id="urlaubskonto-edit-heading"
              className="text-sm font-semibold text-ink"
            >
              Konto bearbeiten: {resolveDisplayName(editingRow)} ({jahr})
            </h3>
            <Button type="button" variant="ghost" size="sm" onClick={cancelEdit}>
              <X className="me-1 h-4 w-4" aria-hidden="true" />
              Abbrechen
            </Button>
          </div>

          {eFehler && (
            <div ref={editFehlerBlick} tabIndex={-1} className="scroll-mt-20 scroll-mb-20 md:scroll-mb-0">
              <InlineAlert
                variant="danger"
                title="Eingabe prüfen"
                data-testid="urlaubskonto-edit-fehler"
              >
                {eFehler.text}
              </InlineAlert>
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <label className="text-xs font-medium text-ink">
              Jahresanspruch (Tage) *
              <input
                type="number"
                required
                min={0}
                max={365}
                step={0.5}
                value={eAnspruch}
                onChange={(e) => setEAnspruch(e.target.value)}
                className="mt-1 block min-h-[44px] w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-2 text-sm tabular-nums text-ink"
              />
            </label>
            <label className="text-xs font-medium text-ink">
              Übertrag (Tage) *
              <input
                type="number"
                required
                min={0}
                max={365}
                step={0.5}
                value={eUebertrag}
                onChange={(e) => setEUebertrag(e.target.value)}
                className="mt-1 block min-h-[44px] w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-2 text-sm tabular-nums text-ink"
              />
            </label>
            <label className="text-xs font-medium text-ink">
              Vertreter
              <select
                value={eVertreter}
                onChange={(e) => setEVertreter(e.target.value)}
                className="mt-1 block min-h-[44px] w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-2 text-sm text-ink"
              >
                <option value="">— kein Vertreter —</option>
                {vertreterWaehler.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-xs font-medium text-ink">
              Eintrittsdatum
              <input
                type="date"
                value={eEintritt}
                onChange={(e) => setEEintritt(e.target.value)}
                className="mt-1 block min-h-[44px] w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-2 text-sm text-ink"
              />
            </label>
            <label className="text-xs font-medium text-ink">
              Austrittsdatum
              <input
                type="date"
                value={eAustritt}
                onChange={(e) => setEAustritt(e.target.value)}
                className="mt-1 block min-h-[44px] w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-2 text-sm text-ink"
              />
            </label>
            <label className="text-xs font-medium text-ink">
              Notiz
              <input
                type="text"
                maxLength={500}
                value={eNotiz}
                onChange={(e) => setENotiz(e.target.value)}
                placeholder="Optionaler Hinweis"
                className="mt-1 block min-h-[44px] w-full rounded border border-ink-strong/60 bg-surface px-2.5 py-2 text-sm text-ink"
              />
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-2 pt-1">
            <Button type="submit" isLoading={eSaving}>
              <Save className="me-1.5 h-4 w-4" aria-hidden="true" />
              Änderungen speichern
            </Button>
            <Button type="button" variant="secondary" onClick={cancelEdit}>
              Abbrechen
            </Button>
          </div>
        </form>
      )}

      {erfolgAktuell?.ort === 'bearbeiten' && (
        <div ref={erfolgBlick} tabIndex={-1} className="scroll-mt-20 scroll-mb-20 md:scroll-mb-0">
          <InlineAlert
            variant="success"
            title="Gespeichert"
            data-testid="urlaubskonto-erfolg"
          >
            {erfolgAktuell.text}
          </InlineAlert>
        </div>
      )}

      <UrlaubskontoCreateForm
        key={jahr}
        jahr={jahr}
        mitarbeiter={mitarbeiter}
        nameLookup={nameLookup}
        onKontenChanged={onKontenChanged}
        onErfolg={erfolgMelden}
        erfolg={erfolgAktuell?.ort === 'anlage' ? erfolgAktuell.text : null}
      />
    </section>
  );
};
