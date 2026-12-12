/**
 * AuftragAktePage — § 5.4 Auftrags-Bauakte (/auftraege/:orderId)
 * Tabs: Uebersicht | Projekt-Chat | Plaene / PDF | Fotos & Markieren | Regieberichte
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import toast from 'react-hot-toast';
import {
  Camera,
  CheckCircle2,
  Eye,
  EyeOff,
  FileSignature,
  FileText,
  FolderKanban,
  Lock,
  MessageSquare,
  Send,
  ShieldCheck,
  Trash2,
  Upload,
} from 'lucide-react';
import { MainLayout } from '../layouts';
import { FotoAnnotationEditor } from '../components/auftrag/FotoAnnotationEditor';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorBanner, Spinner } from '../components/common';
import { getErrorMessage } from '../services/api';
import {
  confirmDokumentLesebestaetigung,
  fetchBauakte,
  fetchDokumentBlob,
  postBauakteNachricht,
  saveFotoAnnotation,
  stornoBauakteEintrag,
  uploadBauakteDokument,
  type BauakteDokument,
  type BauakteSichtbarkeit,
  type BauakteUebersicht,
} from '../services/bauakteService';

type BauakteTab = 'uebersicht' | 'chat' | 'plaene' | 'fotos' | 'regieberichte';

export const AuftragAktePage: React.FC = () => {
  const { orderId } = useParams<{ orderId: string }>();
  const [tab, setTab] = useState<BauakteTab>('fotos');
  const [daten, setDaten] = useState<BauakteUebersicht | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Chat composer
  const [chatText, setChatText] = useState('');
  const [sichtbarkeit, setSichtbarkeit] = useState<BauakteSichtbarkeit>('intern');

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
      const res = await fetchBauakte(orderId);
      setDaten(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [orderId]);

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
        if (d.datei_typ !== 'foto') continue;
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

  const handleUpload = async (files: FileList | null, erwartung: 'foto' | 'pdf') => {
    if (!orderId || !files || files.length === 0) return;
    const file = files[0];
    setBusy(true);
    try {
      await uploadBauakteDokument(orderId, file, sichtbarkeit, file.name);
      toast.success(erwartung === 'foto' ? 'Foto hochgeladen.' : 'Bauplan / PDF abgelegt.');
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
      toast.success(`"${d.datei_name}" für Offline-Einsatz vermerkt (${Math.round(blob.size / 1024)} KB).`);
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

  const handleStorno = async (eintragId: string) => {
    if (!orderId) return;
    setBusy(true);
    try {
      await stornoBauakteEintrag(orderId, eintragId, 'Korrektur / Rücknahme in Bauakte');
      toast.success('Eintrag GoBD-konform storniert.');
      await lade();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const fotos = (daten?.dokumente ?? []).filter((d) => d.datei_typ === 'foto');
  const pdfs = (daten?.dokumente ?? []).filter((d) => d.datei_typ === 'pdf');

  return (
    <MainLayout>
      <div className="mx-auto max-w-6xl space-y-5">
        {loading && !daten ? (
          <div className="rounded-lg border border-[#D8D2C6] bg-white py-14">
            <Spinner size="md" />
          </div>
        ) : error ? (
          <ErrorBanner message={error} />
        ) : daten ? (
          <>
            {/* Auftrags-Kopf */}
            <div className="rounded-lg border border-[#D8D2C6] border-l-[3px] border-l-[#C2410C] bg-white px-4 py-4 shadow-sm sm:px-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <FolderKanban className="h-5 w-5 text-[#C2410C]" aria-hidden="true" />
                    <h1 className="text-xl font-bold text-[#1C1B18] sm:text-2xl">
                      Bauakte: {daten.auftrag.name}
                    </h1>
                    {daten.auftrag.nummer && (
                      <span className="rounded border border-[#D8D2C6] bg-[#F7F5F0] px-2 py-0.5 text-xs font-semibold tabular-nums text-[#5E5A50]">
                        {daten.auftrag.nummer}
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-xs text-[#5E5A50]">
                    {daten.auftrag.kunde ? `Kunde: ${daten.auftrag.kunde}` : 'Interner Auftrag'}
                    {daten.auftrag.adresse ? ` · ${daten.auftrag.adresse}` : ''}
                    {daten.auftrag.is_backoffice && daten.auftrag.budget_stunden != null
                      ? ` · Budget: ${daten.auftrag.budget_stunden.toFixed(1)} h`
                      : ''}
                  </p>
                </div>

                <Link
                  to="/auftraege"
                  className="rounded border border-[#8A8375]/60 bg-white px-3 py-1.5 text-xs font-semibold text-[#1C1B18] hover:bg-[#EFEBE3]"
                >
                  ← Zurück zu Aufträgen
                </Link>
              </div>

              {/* Tabs */}
              <div
                role="tablist"
                aria-label="Bauakte Bereiche"
                className="mt-4 flex flex-wrap gap-1.5 border-t border-[#D8D2C6] pt-3"
              >
                {(
                  [
                    { id: 'uebersicht', label: 'Übersicht', icon: <FolderKanban className="h-3.5 w-3.5" /> },
                    { id: 'chat', label: 'Projekt-Chat', icon: <MessageSquare className="h-3.5 w-3.5" /> },
                    { id: 'plaene', label: `Pläne / PDF (${pdfs.length})`, icon: <FileText className="h-3.5 w-3.5" /> },
                    { id: 'fotos', label: `Fotos & Markieren (${fotos.length})`, icon: <Camera className="h-3.5 w-3.5" /> },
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
                        ? 'border-[#C2410C] bg-[#C2410C] text-white'
                        : 'border-[#D8D2C6] bg-white text-[#1C1B18] hover:bg-[#EFEBE3]'
                    }`}
                  >
                    {item.icon}
                    {item.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Sichtbarkeits-Schalter fuer Uploads/Nachrichten */}
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#D8D2C6] bg-white px-4 py-2.5 text-xs">
              <span className="font-medium text-[#5E5A50]">
                Sichtbarkeit für neue Nachrichten / Uploads:
              </span>
              <div className="inline-flex overflow-hidden rounded-md border border-[#D8D2C6]">
                <button
                  type="button"
                  onClick={() => setSichtbarkeit('intern')}
                  className={
                    sichtbarkeit === 'intern'
                      ? 'bg-[#1C1B18] px-3 py-1 font-semibold text-white'
                      : 'bg-white px-3 py-1 text-[#1C1B18]'
                  }
                >
                  Intern (Standard)
                </button>
                <button
                  type="button"
                  onClick={() => setSichtbarkeit('kundenrelevant')}
                  className={
                    sichtbarkeit === 'kundenrelevant'
                      ? 'bg-[#1E3A8A] px-3 py-1 font-semibold text-white'
                      : 'bg-white px-3 py-1 text-[#1C1B18]'
                  }
                >
                  Kundenrelevant
                </button>
              </div>
            </div>

            {/* TAB: FOTOS & MARKIEREN */}
            {tab === 'fotos' && (
              <div className="space-y-4">
                <Card>
                  <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
                    <CardTitle>Baustellenfotos, Markierungen &amp; DSGVO-Schwärzung</CardTitle>
                    <label className="inline-flex min-h-[38px] cursor-pointer items-center gap-1.5 rounded-md bg-[#C2410C] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#9A3412]">
                      <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                      Foto hochladen (JPEG/PNG/WebP)
                      <input
                        type="file"
                        accept="image/jpeg,image/png,image/webp"
                        className="sr-only"
                        disabled={busy}
                        onChange={(e) => void handleUpload(e.target.files, 'foto')}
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
                      <p className="text-sm text-[#5E5A50]">Noch keine Baustellenfotos abgelegt.</p>
                    ) : (
                      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                        {fotos.map((d) => {
                          const displayUrl =
                            showRawFor[d.id] && rawBlobUrls[d.id] ? rawBlobUrls[d.id] : blobUrls[d.id];
                          return (
                            <div
                              key={d.id}
                              data-testid={`bauakte-foto-${d.id}`}
                              className="overflow-hidden rounded-lg border border-[#D8D2C6] bg-[#F7F5F0]"
                            >
                              <div className="aspect-video bg-[#1C1B18]/5 flex items-center justify-center overflow-hidden">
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
                              <div className="space-y-2 p-3 text-xs">
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <span className="font-semibold text-[#1C1B18]">{d.datei_name}</span>
                                  <div className="flex flex-wrap gap-1">
                                    <span className="inline-flex items-center gap-1 rounded bg-[#ECFDF5] px-1.5 py-0.5 text-[11px] font-semibold text-[#15803D]">
                                      <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                                      Original erhalten (GoBD)
                                    </span>
                                    {d.enthaelt_schwaerzung && (
                                      <span className="inline-flex items-center gap-1 rounded bg-[#0F172A] px-1.5 py-0.5 text-[11px] font-semibold text-white">
                                        <EyeOff className="h-3 w-3" aria-hidden="true" />
                                        DSGVO geschwärzt
                                      </span>
                                    )}
                                  </div>
                                </div>
                                <p className="text-[#5E5A50]">
                                  Von {d.uploaded_by_name} · Roh-Hash {d.raw_sha256.slice(0, 12)}
                                </p>
                                <div className="flex flex-wrap gap-2 pt-1">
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
                                    <span className="inline-flex items-center gap-1 rounded border border-[#D8D2C6] bg-white px-2 py-1 text-[11px] text-[#5E5A50]">
                                      <Lock className="h-3 w-3" aria-hidden="true" />
                                      Rohbild durch DSGVO-Schwärzung geschützt
                                    </span>
                                  )}
                                </div>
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
              <Card>
                <CardHeader>
                  <CardTitle>
                    {tab === 'uebersicht' ? 'Chronologischer Bauakte-Verlauf' : 'Auftrags-Chat & Baustellen-Notizen'}
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <form onSubmit={(e) => void handleSendChat(e)} className="flex flex-col gap-2 sm:flex-row">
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
                      className="flex-1 rounded-md border border-[#8A8375]/60 px-3 py-2 text-sm"
                    />
                    <Button type="submit" disabled={busy || !chatText.trim()}>
                      <Send className="me-1.5 h-4 w-4" />
                      Senden
                    </Button>
                  </form>

                  <div className="divide-y divide-[#D8D2C6] rounded-lg border border-[#D8D2C6]">
                    {daten.eintraege.length === 0 ? (
                      <p className="p-4 text-sm text-[#5E5A50]">Noch keine Einträge vorhanden.</p>
                    ) : (
                      daten.eintraege.map((e) => (
                        <div
                          key={e.id}
                          className={`p-3 text-sm ${e.is_storniert ? 'bg-[#F7F5F0] opacity-60' : 'bg-white'}`}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex flex-wrap items-center gap-2 text-xs">
                              <span className="font-semibold text-[#1C1B18]">{e.author_name}</span>
                              <span
                                className={`rounded px-1.5 py-0.5 text-[11px] font-semibold ${
                                  e.sichtbarkeit === 'kundenrelevant'
                                    ? 'bg-[#DBEAFE] text-[#1E40AF]'
                                    : 'bg-[#EFEBE3] text-[#5E5A50]'
                                }`}
                              >
                                {e.sichtbarkeit === 'kundenrelevant' ? 'Kundenrelevant' : 'Intern'}
                              </span>
                              {e.titel && <span className="font-medium text-[#5E5A50]">{e.titel}</span>}
                            </div>
                            <div className="flex items-center gap-2 text-xs text-[#5E5A50]">
                              <span>{new Date(e.created_at_utc).toLocaleString('de-DE')}</span>
                              {!e.is_storniert && e.typ === 'nachricht' && (
                                <button
                                  type="button"
                                  onClick={() => void handleStorno(e.id)}
                                  title="GoBD-Storno"
                                  className="text-[#B91C1C] hover:underline"
                                >
                                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                                </button>
                              )}
                            </div>
                          </div>
                          <p className={`mt-1 text-[#1C1B18] ${e.is_storniert ? 'line-through' : ''}`}>
                            {e.inhalt_text}
                          </p>
                          {e.is_storniert && e.storno_grund && (
                            <p className="mt-1 text-xs text-[#B91C1C]">Storniert: {e.storno_grund}</p>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                </CardContent>
              </Card>
            )}

            {/* TAB: PLAENE / PDF */}
            {tab === 'plaene' && (
              <Card>
                <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
                  <CardTitle>Baupläne, Montageanleitungen &amp; PDF-Dokumente</CardTitle>
                  <label className="inline-flex min-h-[38px] cursor-pointer items-center gap-1.5 rounded-md bg-[#1C1B18] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#3A3832]">
                    <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                    PDF hochladen
                    <input
                      type="file"
                      accept="application/pdf,.pdf"
                      className="sr-only"
                      disabled={busy}
                      onChange={(e) => void handleUpload(e.target.files, 'pdf')}
                    />
                  </label>
                </CardHeader>
                <CardContent className="space-y-3">
                  {pdfs.length === 0 ? (
                    <p className="text-sm text-[#5E5A50]">Noch keine Pläne / PDFs abgelegt.</p>
                  ) : (
                    pdfs.map((d) => (
                      <div
                        key={d.id}
                        className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#D8D2C6] bg-[#F7F5F0] p-3 text-xs"
                      >
                        <div>
                          <p className="text-sm font-semibold text-[#1C1B18]">{d.datei_name}</p>
                          <p className="text-[#5E5A50]">
                            {Math.max(1, Math.round(d.groesse_bytes / 1024))} KB · {d.uploaded_by_name}
                          </p>
                          {d.lesebestaetigungen.length > 0 && (
                            <p className="mt-1 flex items-center gap-1 text-[#15803D]">
                              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                              Gelesen von: {d.lesebestaetigungen.map((l) => l.name).join(', ')}
                            </p>
                          )}
                        </div>
                        <div className="flex flex-wrap gap-2">
                          <Button variant="secondary" size="sm" onClick={() => void handleOpenPdf(d)}>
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
                        </div>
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
                    className="text-xs font-semibold text-[#1E3A8A] hover:underline"
                  >
                    Alle Regieberichte öffnen →
                  </Link>
                </CardHeader>
                <CardContent className="space-y-3">
                  {daten.regieberichte.length === 0 ? (
                    <p className="text-sm text-[#5E5A50]">Noch keine Regieberichte erstellt.</p>
                  ) : (
                    daten.regieberichte.map((rb) => (
                      <div key={rb.id} className="rounded-lg border border-[#D8D2C6] bg-white p-3 text-sm">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-[#1C1B18]">
                            {rb.bericht_nummer}
                            {rb.titel ? ` · ${rb.titel}` : ''}
                            {rb.created_at ? ` (${new Date(rb.created_at).toLocaleDateString('de-DE')})` : ''}
                          </span>
                          <span className="rounded bg-[#EFEBE3] px-2 py-0.5 text-xs font-semibold">
                            {rb.status}
                          </span>
                        </div>
                        {rb.kunden_notiz && (
                          <p className="mt-1 text-xs text-[#1E3A8A]">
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
