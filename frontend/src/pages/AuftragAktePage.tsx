/**
 * AuftragAktePage — Auftrags-Bauakte (/auftraege/:orderId)
 * Tabs: Uebersicht | Projekt-Chat | Plaene / PDF | Fotos & Markieren | Regieberichte
 * Mit Multi-Upload + Drag-&-Drop, Ordnerstruktur und GoBD-Storno-Transparenz inkl. Audit-Verlauf.
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import toast from 'react-hot-toast';
import {
  AlertCircle,
  Camera,
  CheckCircle2,
  Eye,
  EyeOff,
  FileSignature,
  FileText,
  Folder,
  FolderKanban,
  FolderPlus,
  History,
  Lock,
  MessageSquare,
  Send,
  ShieldCheck,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { MainLayout } from '../layouts';
import { FotoAnnotationEditor } from '../components/auftrag/FotoAnnotationEditor';
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  ErrorBanner,
  Spinner,
} from '../components/common';
import { getErrorMessage } from '../services/api';
import {
  confirmDokumentLesebestaetigung,
  fetchBauakte,
  fetchDokumentBlob,
  moveBauakteDokumentOrdner,
  postBauakteNachricht,
  saveFotoAnnotation,
  STANDARD_BAUAKTE_ORDNER,
  stornoBauakteDokument,
  stornoBauakteEintrag,
  uploadBauakteDokument,
  type BauakteDokument,
  type BauakteSichtbarkeit,
  type BauakteUebersicht,
} from '../services/bauakteService';

type BauakteTab = 'uebersicht' | 'chat' | 'plaene' | 'fotos' | 'regieberichte';

interface UploadQueueItem {
  id: string;
  name: string;
  status: 'pending' | 'uploading' | 'done' | 'error';
  error?: string;
}

interface StornoTarget {
  kind: 'dokument' | 'eintrag';
  id: string;
  label: string;
}

const AUDIT_ACTION_LABELS: Record<string, string> = {
  UPLOAD: 'Hochgeladen',
  MOVE_FOLDER: 'Ordner geändert',
  ANNOTATE: 'Markierung / Schwärzung',
  STORNO: 'GoBD-Storno',
  CREATE: 'Erstellt',
};

export const AuftragAktePage: React.FC = () => {
  const { orderId } = useParams<{ orderId: string }>();
  const [tab, setTab] = useState<BauakteTab>('fotos');
  const [daten, setDaten] = useState<BauakteUebersicht | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Composer, Ordner & Filter
  const [chatText, setChatText] = useState('');
  const [sichtbarkeit, setSichtbarkeit] = useState<BauakteSichtbarkeit>('intern');
  const [selectedOrdner, setSelectedOrdner] = useState<string>('ALLE');
  const [uploadOrdner, setUploadOrdner] = useState<string>('Allgemein');
  const [customOrdnerInput, setCustomOrdnerInput] = useState('');
  const [extraOrdner, setExtraOrdner] = useState<string[]>([]);
  const [includeStorniert, setIncludeStorniert] = useState(false);

  // Multi-Upload Warteschlange & Drag-Drop
  const [dragActive, setDragActive] = useState(false);
  const [uploadQueue, setUploadQueue] = useState<UploadQueueItem[]>([]);

  // Inline Storno Dialog & Audit-Verlauf
  const [stornoTarget, setStornoTarget] = useState<StornoTarget | null>(null);
  const [stornoGrund, setStornoGrund] = useState('');

  // Authenticated photo preview URLs
  const [blobUrls, setBlobUrls] = useState<Record<string, string>>({});
  const [rawBlobUrls, setRawBlobUrls] = useState<Record<string, string>>({});
  const [editingDok, setEditingDok] = useState<BauakteDokument | null>(null);
  const [showRawFor, setShowRawFor] = useState<Record<string, boolean>>({});
  const [offlineSavedIds, setOfflineSavedIds] = useState<Record<string, boolean>>({});

  const lade = useCallback(async () => {
    if (!orderId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await fetchBauakte(orderId, { includeStorniert });
      setDaten(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [orderId, includeStorniert]);

  useEffect(() => {
    void lade();
  }, [lade]);

  useEffect(() => {
    if (!orderId || !daten) return;
    let active = true;
    const urlsToRevoke: string[] = [];
    const loadImages = async () => {
      const next: Record<string, string> = {};
      for (const d of daten.dokumente) {
        if (d.datei_typ !== 'foto' || d.is_storniert) continue;
        try {
          const blob = await fetchDokumentBlob(orderId, d.id, 'file');
          const objUrl = URL.createObjectURL(blob);
          urlsToRevoke.push(objUrl);
          next[d.id] = objUrl;
        } catch {
          // ignore preview fetch error cleanly
        }
      }
      if (active) setBlobUrls(next);
    };
    void loadImages();
    return () => {
      active = false;
      urlsToRevoke.forEach((u) => URL.revokeObjectURL(u));
    };
  }, [orderId, daten]);

  const alleOrdnerNamen = useMemo(() => {
    const names = new Set<string>(STANDARD_BAUAKTE_ORDNER);
    for (const o of daten?.ordner_liste ?? []) names.add(o.name);
    for (const d of daten?.dokumente ?? []) {
      if (d.ordner) names.add(d.ordner);
    }
    for (const ex of extraOrdner) names.add(ex);
    return Array.from(names);
  }, [daten, extraOrdner]);

  const handleAddCustomOrdner = () => {
    const clean = customOrdnerInput.replace(/[/\\]+/g, '-').trim().slice(0, 80);
    if (!clean) return;
    setExtraOrdner((prev) => (prev.includes(clean) ? prev : [...prev, clean]));
    setUploadOrdner(clean);
    setSelectedOrdner(clean);
    setCustomOrdnerInput('');
    toast.success(`Ordner „${clean}“ für Uploads ausgewählt.`);
  };

  const handleSendChat = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!orderId || !chatText.trim()) return;
    setBusy(true);
    try {
      await postBauakteNachricht(orderId, {
        inhalt_text: chatText.trim(),
        sichtbarkeit,
      });
      setChatText('');
      toast.success('Eintrag in der Bauakte gespeichert.');
      await lade();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleMultiUpload = async (
    filesInput: FileList | File[] | null,
    mode: 'foto' | 'pdf' | 'auto' = 'auto',
    explicitOrdner?: string
  ) => {
    if (!orderId || !filesInput) return;
    const files = Array.from(filesInput);
    if (files.length === 0) return;

    const targetFolder =
      explicitOrdner ||
      uploadOrdner ||
      (selectedOrdner !== 'ALLE'
        ? selectedOrdner
        : mode === 'pdf'
          ? 'Pläne & Statik'
          : mode === 'foto'
            ? 'Aufmaß & Fotos'
            : 'Allgemein');

    const initialQueue: UploadQueueItem[] = files.map((f, idx) => ({
      id: `${Date.now()}-${idx}-${f.name}`,
      name: f.name,
      status: 'pending',
    }));
    setUploadQueue(initialQueue);
    setBusy(true);

    let successCount = 0;
    let errorCount = 0;

    try {
      for (let i = 0; i < files.length; i += 1) {
        const f = files[i];
        const qId = initialQueue[i].id;
        setUploadQueue((prev) =>
          prev.map((item) => (item.id === qId ? { ...item, status: 'uploading' } : item))
        );
        try {
          await uploadBauakteDokument(orderId, f, sichtbarkeit, f.name, targetFolder);
          successCount += 1;
          setUploadQueue((prev) =>
            prev.map((item) => (item.id === qId ? { ...item, status: 'done' } : item))
          );
        } catch (err) {
          errorCount += 1;
          const msg = getErrorMessage(err);
          setUploadQueue((prev) =>
            prev.map((item) =>
              item.id === qId ? { ...item, status: 'error', error: msg } : item
            )
          );
        }
      }

      if (successCount > 0 && errorCount === 0) {
        toast.success(
          successCount === 1
            ? `Datei in Ordner „${targetFolder}“ abgelegt.`
            : `${successCount} Dateien in Ordner „${targetFolder}“ abgelegt.`
        );
      } else if (successCount > 0 && errorCount > 0) {
        toast.error(`${successCount} hochgeladen, ${errorCount} fehlgeschlagen.`);
      } else if (errorCount > 0) {
        toast.error(`Upload fehlgeschlagen (${errorCount} Datei(en)).`);
      }

      if (successCount > 0) {
        await lade();
      }
    } finally {
      setBusy(false);
    }
  };

  const handleDropFiles = (ev: React.DragEvent<HTMLDivElement>) => {
    ev.preventDefault();
    ev.stopPropagation();
    setDragActive(false);
    if (busy) return;
    if (ev.dataTransfer.files && ev.dataTransfer.files.length > 0) {
      void handleMultiUpload(ev.dataTransfer.files, 'auto');
    }
  };

  const handleMoveOrdner = async (dok: BauakteDokument, neuerOrdner: string) => {
    if (!orderId || !neuerOrdner || dok.ordner === neuerOrdner) return;
    setBusy(true);
    try {
      await moveBauakteDokumentOrdner(orderId, dok.id, neuerOrdner);
      toast.success(`„${dok.datei_name}“ in „${neuerOrdner}“ verschoben.`);
      await lade();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleSaveAnnotation = async (payload: {
    rendered_png_base64: string;
    annotation_json: Record<string, unknown>;
    enthaelt_schwaerzung: boolean;
  }) => {
    if (!orderId || !editingDok) return;
    setBusy(true);
    try {
      await saveFotoAnnotation(orderId, editingDok.id, payload);
      toast.success(
        payload.enthaelt_schwaerzung
          ? 'DSGVO-Schwärzung & Markierung gespeichert (Rohbild geschützt).'
          : 'Foto-Markierung gespeichert.'
      );
      setEditingDok(null);
      await lade();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleToggleRaw = async (d: BauakteDokument) => {
    if (!orderId) return;
    const nextState = !showRawFor[d.id];
    if (nextState && !rawBlobUrls[d.id]) {
      try {
        const blob = await fetchDokumentBlob(orderId, d.id, 'raw');
        const url = URL.createObjectURL(blob);
        setRawBlobUrls((prev) => ({ ...prev, [d.id]: url }));
      } catch (err) {
        toast.error(getErrorMessage(err));
        return;
      }
    }
    setShowRawFor((prev) => ({ ...prev, [d.id]: nextState }));
  };

  const handleOpenPdf = async (d: BauakteDokument) => {
    if (!orderId) return;
    try {
      const blob = await fetchDokumentBlob(orderId, d.id, 'file');
      const url = URL.createObjectURL(blob);
      window.open(url, '_blank', 'noopener');
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const handleOfflineCache = async (d: BauakteDokument) => {
    if (!orderId) return;
    try {
      const blob = await fetchDokumentBlob(orderId, d.id, 'file');
      localStorage.setItem(`bauakte_offline_${d.id}`, `${d.datei_name}:${blob.size}`);
      setOfflineSavedIds((prev) => ({ ...prev, [d.id]: true }));
      toast.success(
        `„${d.datei_name}“ für Offline-Einsatz vermerkt (${Math.round(blob.size / 1024)} KB).`
      );
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const handleLesebestaetigung = async (d: BauakteDokument) => {
    if (!orderId) return;
    try {
      await confirmDokumentLesebestaetigung(orderId, d.id);
      toast.success('Lesebestätigung gespeichert.');
      await lade();
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const handleConfirmStorno = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!orderId || !stornoTarget) return;
    const grund = stornoGrund.trim();
    if (grund.length < 5) {
      toast.error('Bitte eine GoBD-Begründung mit mindestens 5 Zeichen eingeben.');
      return;
    }
    setBusy(true);
    try {
      if (stornoTarget.kind === 'dokument') {
        await stornoBauakteDokument(orderId, stornoTarget.id, grund);
      } else {
        await stornoBauakteEintrag(orderId, stornoTarget.id, grund);
      }
      toast.success('GoBD-konform storniert und im Audit-Verlauf protokolliert.');
      setStornoTarget(null);
      setStornoGrund('');
      await lade();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const allDocs = useMemo(() => daten?.dokumente ?? [], [daten]);
  const filteredDocs = useMemo(
    () =>
      selectedOrdner === 'ALLE'
        ? allDocs
        : allDocs.filter((d) => (d.ordner || 'Allgemein') === selectedOrdner),
    [allDocs, selectedOrdner]
  );
  const fotos = filteredDocs.filter((d) => d.datei_typ === 'foto');
  const pdfs = filteredDocs.filter((d) => d.datei_typ === 'pdf');

  const doneCount = uploadQueue.filter((q) => q.status === 'done' || q.status === 'error').length;

  return (
    <MainLayout>
      <div className="mx-auto max-w-6xl space-y-5">
        {loading && !daten ? (
          <div className="rounded-lg border border-ink-border bg-surface py-14">
            <Spinner size="md" />
          </div>
        ) : error ? (
          <ErrorBanner message={error} />
        ) : daten ? (
          <>
            {/* Auftrags-Kopf */}
            <div className="rounded-lg border border-ink-border border-l-[3px] border-l-primary-600 bg-surface px-4 py-4 shadow-sm sm:px-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <FolderKanban className="h-5 w-5 text-primary-ink" aria-hidden="true" />
                    <h1 className="text-xl font-bold text-ink sm:text-2xl">
                      Bauakte: {daten.auftrag.name}
                    </h1>
                    {daten.auftrag.nummer && (
                      <span className="rounded border border-ink-border bg-surface-sunken px-2 py-0.5 text-xs font-semibold tabular-nums text-ink-muted">
                        {daten.auftrag.nummer}
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-xs text-ink-muted">
                    {daten.auftrag.kunde ? `Kunde: ${daten.auftrag.kunde}` : 'Interner Auftrag'}
                    {daten.auftrag.adresse ? ` · ${daten.auftrag.adresse}` : ''}
                    {daten.auftrag.is_backoffice && daten.auftrag.budget_stunden != null
                      ? ` · Budget: ${daten.auftrag.budget_stunden.toFixed(1)} h`
                      : ''}
                  </p>
                </div>

                <Link
                  to="/auftraege"
                  className="rounded border border-ink-strong/60 bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surface-sunken"
                >
                  ← Zurück zu Aufträgen
                </Link>
              </div>

              {/* Tabs */}
              <div
                role="tablist"
                aria-label="Bauakte Bereiche"
                className="mt-4 flex flex-wrap gap-1.5 border-t border-ink-border pt-3"
              >
                {(
                  [
                    {
                      id: 'uebersicht',
                      label: `Übersicht & Audit (${daten.audit_verlauf?.length ?? daten.eintraege.length})`,
                      icon: <FolderKanban className="h-3.5 w-3.5" />,
                    },
                    {
                      id: 'chat',
                      label: 'Projekt-Chat',
                      icon: <MessageSquare className="h-3.5 w-3.5" />,
                    },
                    {
                      id: 'plaene',
                      label: `Pläne / PDF (${pdfs.length})`,
                      icon: <FileText className="h-3.5 w-3.5" />,
                    },
                    {
                      id: 'fotos',
                      label: `Fotos & Markieren (${fotos.length})`,
                      icon: <Camera className="h-3.5 w-3.5" />,
                    },
                    {
                      id: 'regieberichte',
                      label: `Regieberichte (${daten.regieberichte.length})`,
                      icon: <FileSignature className="h-3.5 w-3.5" />,
                    },
                  ] as { id: BauakteTab; label: string; icon: React.ReactNode }[]
                ).map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    role="tab"
                    aria-selected={tab === item.id}
                    onClick={() => setTab(item.id)}
                    className={`inline-flex min-h-[38px] items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-semibold transition-colors ${
                      tab === item.id
                        ? 'border-primary-600 bg-primary-600 text-primary-contrast'
                        : 'border-ink-border bg-surface text-ink hover:bg-surface-sunken'
                    }`}
                  >
                    {item.icon}
                    {item.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Sichtbarkeits-Schalter & GoBD-Storno-Rechte-Transparenz */}
            <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-ink-border bg-surface px-4 py-2.5 text-xs lg:col-span-6">
                <span className="font-medium text-ink-muted">
                  Sichtbarkeit für neue Nachrichten / Uploads:
                </span>
                <div className="inline-flex overflow-hidden rounded-md border border-ink-border">
                  <button
                    type="button"
                    onClick={() => setSichtbarkeit('intern')}
                    className={
                      sichtbarkeit === 'intern'
                        ? 'bg-ink px-3 py-1 font-semibold text-surface'
                        : 'bg-surface px-3 py-1 text-ink'
                    }
                  >
                    Intern (Standard)
                  </button>
                  <button
                    type="button"
                    onClick={() => setSichtbarkeit('kundenrelevant')}
                    className={
                      sichtbarkeit === 'kundenrelevant'
                        ? 'bg-primary-600 px-3 py-1 font-semibold text-primary-contrast'
                        : 'bg-surface px-3 py-1 text-ink'
                    }
                  >
                    Kundenrelevant
                  </button>
                </div>
              </div>

              <div
                data-testid="bauakte-storno-rights-badge"
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-ink-border bg-surface-sunken px-4 py-2.5 text-xs lg:col-span-6"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-1.5 font-semibold text-ink">
                    <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-success-600" aria-hidden="true" />
                    <span>
                      GoBD-Rechte (
                      {daten.storno_rechte?.ist_backoffice ? 'Backoffice / Admin' : 'Eigene Uploads'}
                      )
                    </span>
                  </div>
                  <p className="mt-0.5 text-[11px] text-ink-muted">
                    {daten.storno_rechte?.beschreibung ??
                      'Fehlerhafte Uploads werden mit Pflichtbegründung GoBD-konform storniert statt physisch gelöscht.'}
                  </p>
                </div>
                <label className="inline-flex cursor-pointer items-center gap-1.5 whitespace-nowrap rounded border border-ink-border bg-surface px-2.5 py-1 text-[11px] font-medium text-ink">
                  <input
                    type="checkbox"
                    data-testid="bauakte-show-storniert-toggle"
                    checked={includeStorniert}
                    onChange={(e) => setIncludeStorniert(e.target.checked)}
                    className="h-3.5 w-3.5 rounded border-ink-strong text-primary-600"
                  />
                  <span>Stornierte anzeigen</span>
                </label>
              </div>
            </div>

            {/* Inline GoBD-Storno-Dialog mit Pflichtbegründung */}
            {stornoTarget && (
              <form
                onSubmit={(e) => void handleConfirmStorno(e)}
                data-testid="bauakte-storno-form"
                className="rounded-lg border border-danger-600/40 bg-danger-50 p-4 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="font-semibold text-danger-600">
                    GoBD-Storno bestätigen: „{stornoTarget.label}“
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setStornoTarget(null);
                      setStornoGrund('');
                    }}
                    className="rounded p-1 text-ink-muted hover:text-ink"
                    aria-label="Storno abbrechen"
                  >
                    <X className="h-4 w-4" aria-hidden="true" />
                  </button>
                </div>
                <p className="mt-1 text-[11px] text-ink-muted">
                  Physisches Löschen ist gesperrt. Der Storno-Vorgang wird mit Zeitstempel, Benutzer
                  und Begründung unveränderlich im Audit-Verlauf festgehalten.
                </p>
                <div className="mt-2 flex flex-col gap-2 sm:flex-row">
                  <input
                    type="text"
                    required
                    minLength={5}
                    maxLength={300}
                    value={stornoGrund}
                    onChange={(e) => setStornoGrund(e.target.value)}
                    placeholder="Pflichtbegründung (mind. 5 Zeichen, z. B. Doppel-Upload / falscher Plan)"
                    data-testid="bauakte-storno-grund-input"
                    className="min-h-[38px] flex-1 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs text-ink"
                  />
                  <Button
                    type="submit"
                    variant="danger"
                    size="sm"
                    isLoading={busy}
                    data-testid="bauakte-storno-confirm-btn"
                  >
                    Storno buchen
                  </Button>
                </div>
              </form>
            )}

            {/* Ordner-Struktur & Multi-Upload Dropzone (für Fotos, Pläne & Übersicht) */}
            {(tab === 'fotos' || tab === 'plaene' || tab === 'uebersicht') && (
              <div className="space-y-3 rounded-lg border border-ink-border bg-surface p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Folder className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                    <h2 className="text-sm font-semibold text-ink">
                      Ordner &amp; Gewerke (Großbaustellen-Struktur)
                    </h2>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    <input
                      type="text"
                      value={customOrdnerInput}
                      onChange={(e) => setCustomOrdnerInput(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault();
                          handleAddCustomOrdner();
                        }
                      }}
                      maxLength={80}
                      placeholder="Neuer Ordner (z. B. Elektro OG)"
                      data-testid="bauakte-new-folder-input"
                      className="min-h-[34px] w-48 rounded border border-ink-strong bg-surface px-2.5 py-1 text-xs text-ink"
                    />
                    <Button
                      type="button"
                      size="sm"
                      variant="secondary"
                      onClick={handleAddCustomOrdner}
                      data-testid="bauakte-add-folder-btn"
                    >
                      <FolderPlus className="me-1 h-3.5 w-3.5" aria-hidden="true" />
                      Ordner anlegen
                    </Button>
                  </div>
                </div>

                {/* Ordner Filter Tabs */}
                <div className="flex flex-wrap gap-1.5" data-testid="bauakte-folder-tabs">
                  <button
                    type="button"
                    onClick={() => setSelectedOrdner('ALLE')}
                    className={`inline-flex min-h-[32px] items-center gap-1.5 rounded border px-2.5 py-1 text-xs font-medium ${
                      selectedOrdner === 'ALLE'
                        ? 'border-primary-600 bg-primary-600 text-primary-contrast'
                        : 'border-ink-border bg-surface-sunken text-ink hover:bg-surface'
                    }`}
                  >
                    <span>Alle Ordner</span>
                    <span className="tabular-nums opacity-80">({allDocs.length})</span>
                  </button>
                  {alleOrdnerNamen.map((name) => {
                    const count = allDocs.filter((d) => (d.ordner || 'Allgemein') === name).length;
                    return (
                      <button
                        key={name}
                        type="button"
                        onClick={() => {
                          setSelectedOrdner(name);
                          setUploadOrdner(name);
                        }}
                        className={`inline-flex min-h-[32px] items-center gap-1.5 rounded border px-2.5 py-1 text-xs font-medium ${
                          selectedOrdner === name
                            ? 'border-primary-600 bg-primary-600 text-primary-contrast'
                            : 'border-ink-border bg-surface-sunken text-ink hover:bg-surface'
                        }`}
                      >
                        <Folder className="h-3 w-3" aria-hidden="true" />
                        <span>{name}</span>
                        <span className="tabular-nums opacity-80">({count})</span>
                      </button>
                    );
                  })}
                </div>

                {/* Drag & Drop Multi-File Dropzone */}
                <div
                  data-testid="bauakte-multi-dropzone"
                  onDragEnter={(e) => {
                    e.preventDefault();
                    setDragActive(true);
                  }}
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragActive(true);
                  }}
                  onDragLeave={(e) => {
                    e.preventDefault();
                    setDragActive(false);
                  }}
                  onDrop={handleDropFiles}
                  className={`flex flex-col gap-3 rounded-lg border-2 border-dashed p-4 transition-colors sm:flex-row sm:items-center sm:justify-between ${
                    dragActive
                      ? 'border-primary-600 bg-primary-50/40'
                      : 'border-ink-border bg-surface-sunken'
                  }`}
                >
                  <div className="space-y-1 text-xs">
                    <div className="font-semibold text-ink">
                      Mehrfach-Upload: Dateien hierher ziehen oder gemeinsam auswählen
                    </div>
                    <p className="text-ink-muted">
                      JPEG, PNG, WebP oder PDF bis je 10 MB — EXIF-/GPS-Metadaten werden automatisch
                      entfernt.
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <label className="text-[11px] font-medium text-ink-muted">
                      Ziel-Ordner:
                      <select
                        value={uploadOrdner}
                        onChange={(e) => setUploadOrdner(e.target.value)}
                        data-testid="bauakte-upload-folder-select"
                        className="ms-1.5 min-h-[36px] rounded border border-ink-strong bg-surface px-2 py-1 text-xs text-ink"
                      >
                        {alleOrdnerNamen.map((name) => (
                          <option key={name} value={name}>
                            {name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="inline-flex min-h-[38px] cursor-pointer items-center gap-1.5 rounded-md bg-primary-600 px-3 py-1.5 text-xs font-semibold text-primary-contrast hover:bg-primary-700">
                      <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                      Mehrere Dateien wählen
                      <input
                        type="file"
                        multiple
                        accept="image/jpeg,image/png,image/webp,application/pdf,.pdf"
                        className="sr-only"
                        disabled={busy}
                        data-testid="bauakte-multi-file-input"
                        onChange={(e) => {
                          void handleMultiUpload(e.target.files, 'auto');
                          e.target.value = '';
                        }}
                      />
                    </label>
                  </div>
                </div>

                {/* Upload-Fortschritt & Fehlerliste */}
                {uploadQueue.length > 0 && (
                  <div
                    data-testid="bauakte-upload-progress"
                    className="space-y-2 rounded-md border border-ink-border bg-surface-sunken p-3 text-xs"
                  >
                    <div className="flex items-center justify-between font-semibold text-ink">
                      <span>
                        Upload-Fortschritt: {doneCount} / {uploadQueue.length}
                      </span>
                      <button
                        type="button"
                        onClick={() => setUploadQueue([])}
                        className="text-[11px] text-ink-muted hover:text-ink"
                      >
                        Ausblenden
                      </button>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-ink-border/40">
                      <div
                        className="h-full bg-primary-600 transition-all"
                        style={{
                          width: `${Math.round((doneCount / uploadQueue.length) * 100)}%`,
                        }}
                      />
                    </div>
                    <ul className="max-h-36 space-y-1 overflow-y-auto">
                      {uploadQueue.map((q) => (
                        <li key={q.id} className="flex items-center justify-between gap-2 text-[11px]">
                          <span className="truncate text-ink">{q.name}</span>
                          {q.status === 'done' && (
                            <span className="inline-flex items-center gap-1 text-success-600">
                              <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                              OK
                            </span>
                          )}
                          {q.status === 'uploading' && (
                            <span className="text-primary-ink">Lädt…</span>
                          )}
                          {q.status === 'pending' && (
                            <span className="text-ink-muted">Wartend</span>
                          )}
                          {q.status === 'error' && (
                            <span className="inline-flex items-center gap-1 text-danger-600">
                              <AlertCircle className="h-3 w-3" aria-hidden="true" />
                              {q.error || 'Fehler'}
                            </span>
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}

            {/* TAB: FOTOS & MARKIEREN */}
            {tab === 'fotos' && (
              <div className="space-y-4">
                <Card>
                  <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
                    <CardTitle>Baustellenfotos, Markierungen &amp; DSGVO-Schwärzung</CardTitle>
                    <label className="inline-flex min-h-[38px] cursor-pointer items-center gap-1.5 rounded-md bg-primary-600 px-3 py-1.5 text-xs font-semibold text-primary-contrast hover:bg-primary-700">
                      <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                      Fotos hochladen (Mehrfach)
                      <input
                        type="file"
                        multiple
                        accept="image/jpeg,image/png,image/webp"
                        className="sr-only"
                        disabled={busy}
                        onChange={(e) => {
                          void handleMultiUpload(e.target.files, 'foto');
                          e.target.value = '';
                        }}
                      />
                    </label>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    {editingDok && blobUrls[editingDok.id] && (
                      <FotoAnnotationEditor
                        imageUrl={blobUrls[editingDok.id]}
                        dateiName={editingDok.datei_name}
                        rawSha256={editingDok.raw_sha256}
                        busy={busy}
                        onSave={handleSaveAnnotation}
                        onClose={() => setEditingDok(null)}
                      />
                    )}

                    {fotos.length === 0 ? (
                      <p className="text-sm text-ink-muted">
                        Keine Baustellenfotos in dieser Auswahl abgelegt.
                      </p>
                    ) : (
                      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                        {fotos.map((d) => {
                          const displayUrl =
                            showRawFor[d.id] && rawBlobUrls[d.id] ? rawBlobUrls[d.id] : blobUrls[d.id];
                          return (
                            <div
                              key={d.id}
                              data-testid={`bauakte-foto-${d.id}`}
                              className={`overflow-hidden rounded-lg border border-ink-border bg-surface-sunken ${
                                d.is_storniert ? 'opacity-70' : ''
                              }`}
                            >
                              {!d.is_storniert && (
                                <div className="flex aspect-video items-center justify-center overflow-hidden bg-ink/5">
                                  {displayUrl ? (
                                    <img
                                      src={displayUrl}
                                      alt={d.datei_name}
                                      className="h-full w-full object-contain"
                                    />
                                  ) : (
                                    <Spinner size="sm" />
                                  )}
                                </div>
                              )}
                              <div className="space-y-2 p-3 text-xs">
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <span
                                    className={`font-semibold text-ink ${
                                      d.is_storniert ? 'line-through' : ''
                                    }`}
                                  >
                                    {d.datei_name}
                                  </span>
                                  <div className="flex flex-wrap gap-1">
                                    <span className="inline-flex items-center gap-1 rounded border border-ink-border bg-surface px-1.5 py-0.5 text-[11px] font-medium text-ink">
                                      <Folder className="h-3 w-3 text-primary-ink" aria-hidden="true" />
                                      {d.ordner || 'Allgemein'}
                                    </span>
                                    <span className="inline-flex items-center gap-1 rounded bg-success-50 px-1.5 py-0.5 text-[11px] font-semibold text-success-600">
                                      <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                                      Original (GoBD)
                                    </span>
                                    {d.enthaelt_schwaerzung && (
                                      <span className="inline-flex items-center gap-1 rounded bg-ink px-1.5 py-0.5 text-[11px] font-semibold text-surface">
                                        <EyeOff className="h-3 w-3" aria-hidden="true" />
                                        DSGVO geschwärzt
                                      </span>
                                    )}
                                    {d.is_storniert && (
                                      <span className="inline-flex items-center gap-1 rounded bg-danger-50 px-1.5 py-0.5 text-[11px] font-semibold text-danger-600">
                                        Storniert
                                      </span>
                                    )}
                                  </div>
                                </div>
                                <p className="text-ink-muted">
                                  Von {d.uploaded_by_name} · Roh-Hash {d.raw_sha256.slice(0, 12)}
                                </p>
                                {d.is_storniert && d.storno_grund && (
                                  <p className="rounded border border-danger-600/30 bg-danger-50 px-2 py-1 text-[11px] text-danger-600">
                                    Storniert{d.storniert_von_name ? ` von ${d.storniert_von_name}` : ''}:{' '}
                                    {d.storno_grund}
                                  </p>
                                )}
                                {!d.is_storniert && (
                                  <div className="flex flex-wrap items-center gap-2 pt-1">
                                    <Button
                                      variant="primary"
                                      size="sm"
                                      disabled={!blobUrls[d.id]}
                                      onClick={() => setEditingDok(d)}
                                    >
                                      Markieren &amp; Schwärzen
                                    </Button>
                                    {!d.raw_gesperrt_fuer_rolle ? (
                                      <Button
                                        variant="secondary"
                                        size="sm"
                                        onClick={() => void handleToggleRaw(d)}
                                      >
                                        <Eye className="me-1 h-3.5 w-3.5" />
                                        {showRawFor[d.id] ? 'Bearbeitet anzeigen' : 'Original ansehen'}
                                      </Button>
                                    ) : (
                                      <span className="inline-flex items-center gap-1 rounded border border-ink-border bg-surface px-2 py-1 text-[11px] text-ink-muted">
                                        <Lock className="h-3 w-3" aria-hidden="true" />
                                        Rohbild durch DSGVO-Schwärzung geschützt
                                      </span>
                                    )}
                                    {d.kann_verschieben !== false && (
                                      <select
                                        aria-label={`Ordner für ${d.datei_name}`}
                                        value={d.ordner || 'Allgemein'}
                                        onChange={(e) => void handleMoveOrdner(d, e.target.value)}
                                        className="min-h-[32px] rounded border border-ink-border bg-surface px-2 py-1 text-[11px] text-ink"
                                      >
                                        {alleOrdnerNamen.map((o) => (
                                          <option key={o} value={o}>
                                            Ordner: {o}
                                          </option>
                                        ))}
                                      </select>
                                    )}
                                    {d.kann_stornieren ? (
                                      <Button
                                        variant="ghost"
                                        size="sm"
                                        data-testid={`bauakte-storno-btn-${d.id}`}
                                        onClick={() => {
                                          setStornoTarget({
                                            kind: 'dokument',
                                            id: d.id,
                                            label: d.datei_name,
                                          });
                                          setStornoGrund('');
                                        }}
                                        className="text-danger-600 hover:bg-danger-50"
                                      >
                                        <Trash2 className="me-1 h-3.5 w-3.5" aria-hidden="true" />
                                        Stornieren
                                      </Button>
                                    ) : (
                                      <span
                                        title="Fremde Dateien darf nur das Backoffice stornieren"
                                        className="inline-flex items-center gap-1 text-[11px] text-ink-muted"
                                      >
                                        <Lock className="h-3 w-3" aria-hidden="true" />
                                        Storno nur Backoffice
                                      </span>
                                    )}
                                  </div>
                                )}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </CardContent>
                </Card>
              </div>
            )}

            {/* TAB: PROJEKT-CHAT / UEBERSICHT */}
            {(tab === 'chat' || tab === 'uebersicht') && (
              <div className="space-y-4">
                <Card>
                  <CardHeader>
                    <CardTitle>
                      {tab === 'uebersicht'
                        ? 'Chronologischer Bauakte-Verlauf'
                        : 'Auftrags-Chat & Baustellen-Notizen'}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    <form
                      onSubmit={(e) => void handleSendChat(e)}
                      className="flex flex-col gap-2 sm:flex-row"
                    >
                      <input
                        type="text"
                        value={chatText}
                        onChange={(e) => setChatText(e.target.value)}
                        maxLength={2000}
                        placeholder={
                          sichtbarkeit === 'kundenrelevant'
                            ? 'Kundenrelevante Nachricht zur Baustelle…'
                            : 'Interne Nachricht ans Baustellen-Team…'
                        }
                        className="flex-1 rounded-md border border-ink-strong/60 bg-surface px-3 py-2 text-sm text-ink"
                      />
                      <Button type="submit" disabled={busy || !chatText.trim()}>
                        <Send className="me-1.5 h-4 w-4" />
                        Senden
                      </Button>
                    </form>

                    <div className="divide-y divide-ink-border rounded-lg border border-ink-border">
                      {daten.eintraege.length === 0 ? (
                        <p className="p-4 text-sm text-ink-muted">Noch keine Einträge vorhanden.</p>
                      ) : (
                        daten.eintraege.map((e) => (
                          <div
                            key={e.id}
                            className={`p-3 text-sm ${
                              e.is_storniert ? 'bg-surface-sunken opacity-65' : 'bg-surface'
                            }`}
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="flex flex-wrap items-center gap-2 text-xs">
                                <span className="font-semibold text-ink">{e.author_name}</span>
                                <span
                                  className={`rounded px-1.5 py-0.5 text-[11px] font-semibold ${
                                    e.sichtbarkeit === 'kundenrelevant'
                                      ? 'bg-primary-50 text-primary-ink'
                                      : 'bg-surface-sunken text-ink-muted'
                                  }`}
                                >
                                  {e.sichtbarkeit === 'kundenrelevant' ? 'Kundenrelevant' : 'Intern'}
                                </span>
                                {e.dokument?.ordner && (
                                  <span className="rounded border border-ink-border bg-surface-sunken px-1.5 py-0.5 text-[11px] text-ink-muted">
                                    {e.dokument.ordner}
                                  </span>
                                )}
                                {e.titel && <span className="font-medium text-ink-muted">{e.titel}</span>}
                              </div>
                              <div className="flex items-center gap-2 text-xs text-ink-muted">
                                <span>{new Date(e.created_at_utc).toLocaleString('de-DE')}</span>
                                {!e.is_storniert &&
                                  (e.kann_stornieren ?? e.typ === 'nachricht') && (
                                    <button
                                      type="button"
                                      onClick={() => {
                                        setStornoTarget({
                                          kind: 'eintrag',
                                          id: e.id,
                                          label: e.titel || e.inhalt_text.slice(0, 40),
                                        });
                                        setStornoGrund('');
                                      }}
                                      title="GoBD-Storno mit Pflichtbegründung"
                                      className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-danger-600 hover:bg-danger-50"
                                    >
                                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                                      <span>Stornieren</span>
                                    </button>
                                  )}
                              </div>
                            </div>
                            <p className={`mt-1 text-ink ${e.is_storniert ? 'line-through' : ''}`}>
                              {e.inhalt_text}
                            </p>
                            {e.is_storniert && e.storno_grund && (
                              <p className="mt-1 text-xs text-danger-600">
                                Storniert{e.storniert_von_name ? ` (${e.storniert_von_name})` : ''}:{' '}
                                {e.storno_grund}
                              </p>
                            )}
                          </div>
                        ))
                      )}
                    </div>
                  </CardContent>
                </Card>

                {/* GoBD Audit- & Storno-Verlauf */}
                <Card data-testid="bauakte-audit-panel">
                  <CardHeader>
                    <div className="flex items-center gap-2">
                      <History className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                      <CardTitle>Unveränderlicher GoBD-Audit- &amp; Storno-Verlauf</CardTitle>
                    </div>
                  </CardHeader>
                  <CardContent>
                    {!daten.audit_verlauf || daten.audit_verlauf.length === 0 ? (
                      <p className="text-xs text-ink-muted">
                        Noch keine protokollierten Änderungen (Uploads, Ordnerwechsel, Schwärzungen
                        oder Stornos erscheinen hier lückenlos).
                      </p>
                    ) : (
                      <ul className="divide-y divide-ink-border text-xs">
                        {daten.audit_verlauf.map((a) => (
                          <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                            <div className="min-w-0 flex-1 space-y-0.5">
                              <div className="flex flex-wrap items-center gap-1.5">
                                <span
                                  className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                                    a.action === 'STORNO'
                                      ? 'bg-danger-50 text-danger-600'
                                      : 'bg-surface-sunken text-ink'
                                  }`}
                                >
                                  {AUDIT_ACTION_LABELS[a.action] || a.action}
                                </span>
                                <span className="font-semibold text-ink">{a.entity_label}</span>
                                <span className="text-ink-muted">
                                  von {a.actor_name} ({a.actor_role})
                                </span>
                              </div>
                              {a.reason && <p className="text-ink-muted">{a.reason}</p>}
                            </div>
                            <span className="tabular-nums text-[11px] text-ink-muted">
                              {new Date(a.changed_at_utc).toLocaleString('de-DE')}
                            </span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </CardContent>
                </Card>
              </div>
            )}

            {/* TAB: PLAENE / PDF */}
            {tab === 'plaene' && (
              <Card>
                <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
                  <CardTitle>Baupläne, Montageanleitungen &amp; PDF-Dokumente</CardTitle>
                  <label className="inline-flex min-h-[38px] cursor-pointer items-center gap-1.5 rounded-md bg-ink px-3 py-1.5 text-xs font-semibold text-surface hover:opacity-90">
                    <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                    PDFs hochladen (Mehrfach)
                    <input
                      type="file"
                      multiple
                      accept="application/pdf,.pdf"
                      className="sr-only"
                      disabled={busy}
                      onChange={(e) => {
                        void handleMultiUpload(e.target.files, 'pdf');
                        e.target.value = '';
                      }}
                    />
                  </label>
                </CardHeader>
                <CardContent className="space-y-3">
                  {pdfs.length === 0 ? (
                    <p className="text-sm text-ink-muted">
                      Keine Pläne / PDFs in dieser Auswahl abgelegt.
                    </p>
                  ) : (
                    pdfs.map((d) => (
                      <div
                        key={d.id}
                        className={`flex flex-wrap items-center justify-between gap-3 rounded-lg border border-ink-border bg-surface-sunken p-3 text-xs ${
                          d.is_storniert ? 'opacity-70' : ''
                        }`}
                      >
                        <div className="min-w-0 flex-1 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <p
                              className={`text-sm font-semibold text-ink ${
                                d.is_storniert ? 'line-through' : ''
                              }`}
                            >
                              {d.datei_name}
                            </p>
                            <span className="inline-flex items-center gap-1 rounded border border-ink-border bg-surface px-1.5 py-0.5 text-[11px] font-medium text-ink">
                              <Folder className="h-3 w-3 text-primary-ink" aria-hidden="true" />
                              {d.ordner || 'Allgemein'}
                            </span>
                            {d.is_storniert && (
                              <span className="rounded bg-danger-50 px-1.5 py-0.5 text-[11px] font-semibold text-danger-600">
                                Storniert
                              </span>
                            )}
                          </div>
                          <p className="text-ink-muted">
                            {Math.max(1, Math.round(d.groesse_bytes / 1024))} KB · {d.uploaded_by_name}
                            {' · '}SHA {d.raw_sha256.slice(0, 10)}
                          </p>
                          {d.is_storniert && d.storno_grund && (
                            <p className="text-danger-600">
                              Storniert{d.storniert_von_name ? ` von ${d.storniert_von_name}` : ''}:{' '}
                              {d.storno_grund}
                            </p>
                          )}
                          {d.lesebestaetigungen.length > 0 && (
                            <p className="mt-1 flex items-center gap-1 text-success-600">
                              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                              Gelesen von: {d.lesebestaetigungen.map((l) => l.name).join(', ')}
                            </p>
                          )}
                        </div>
                        {!d.is_storniert && (
                          <div className="flex flex-wrap items-center gap-2">
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => void handleOpenPdf(d)}
                            >
                              PDF öffnen
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => void handleOfflineCache(d)}
                            >
                              {offlineSavedIds[d.id] ? 'Offline verfügbar ✓' : 'Offline vorhalten'}
                            </Button>
                            <Button
                              variant="primary"
                              size="sm"
                              onClick={() => void handleLesebestaetigung(d)}
                            >
                              Als gelesen bestätigen
                            </Button>
                            {d.kann_verschieben !== false && (
                              <select
                                aria-label={`Ordner für ${d.datei_name}`}
                                value={d.ordner || 'Allgemein'}
                                onChange={(e) => void handleMoveOrdner(d, e.target.value)}
                                className="min-h-[32px] rounded border border-ink-border bg-surface px-2 py-1 text-[11px] text-ink"
                              >
                                {alleOrdnerNamen.map((o) => (
                                  <option key={o} value={o}>
                                    Ordner: {o}
                                  </option>
                                ))}
                              </select>
                            )}
                            {d.kann_stornieren && (
                              <Button
                                variant="ghost"
                                size="sm"
                                data-testid={`bauakte-storno-btn-${d.id}`}
                                onClick={() => {
                                  setStornoTarget({
                                    kind: 'dokument',
                                    id: d.id,
                                    label: d.datei_name,
                                  });
                                  setStornoGrund('');
                                }}
                                className="text-danger-600 hover:bg-danger-50"
                              >
                                <Trash2 className="me-1 h-3.5 w-3.5" aria-hidden="true" />
                                Stornieren
                              </Button>
                            )}
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>
            )}

            {/* TAB: REGIEBERICHTE */}
            {tab === 'regieberichte' && (
              <Card>
                <CardHeader className="flex flex-row items-center justify-between gap-2">
                  <CardTitle>Kunden-Regieberichte zu diesem Auftrag</CardTitle>
                  <Link
                    to="/regieberichte"
                    className="text-xs font-semibold text-primary-ink hover:underline"
                  >
                    Alle Regieberichte öffnen →
                  </Link>
                </CardHeader>
                <CardContent className="space-y-3">
                  {daten.regieberichte.length === 0 ? (
                    <p className="text-sm text-ink-muted">Noch keine Regieberichte erstellt.</p>
                  ) : (
                    daten.regieberichte.map((rb) => (
                      <div
                        key={rb.id}
                        className="rounded-lg border border-ink-border bg-surface p-3 text-sm"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-ink">
                            {rb.bericht_nummer}
                            {rb.titel ? ` · ${rb.titel}` : ''}
                            {rb.created_at
                              ? ` (${new Date(rb.created_at).toLocaleDateString('de-DE')})`
                              : ''}
                          </span>
                          <span className="rounded bg-surface-sunken px-2 py-0.5 text-xs font-semibold text-ink">
                            {rb.status}
                          </span>
                        </div>
                        {rb.kunden_notiz && (
                          <p className="mt-1 text-xs text-primary-ink">
                            Kundennotiz: {rb.kunden_notiz}
                          </p>
                        )}
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>
            )}
          </>
        ) : null}
      </div>
    </MainLayout>
  );
};
