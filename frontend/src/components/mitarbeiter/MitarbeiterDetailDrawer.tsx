/**
 * MitarbeiterDetailDrawer (Wave 5)
 * 4 Tabs:
 *  1) Stammdaten & Merkmale (inkl. Ausscheiden mit Datum / Wiedereintritt + Custom Merkmale)
 *  2) Historie (Lebenszyklus: Eintritt, Austritt, Qualifikation, Abteilung, Rolle, Erfassungsmodus)
 *  3) Konten (+/- Ledger fuer Ueberstunden & Urlaub + GoBD-Storno)
 *  4) Berechtigungen (12 granulare Rechte inkl. Abteilungs-Abschottung Pro/Contra)
 */
import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Camera,
  History,
  Lock,
  PlusCircle,
  RotateCcw,
  Shield,
  Tag,
  Trash2,
  UserCheck,
  UserX,
  Wallet,
  X,
} from 'lucide-react';
import { Button, EmployeeAvatar, InlineAlert, Spinner } from '../common';
import {
  createArbeitszeitkontoBewegung,
  createUrlaubBewegung,
  deleteMitarbeiterFoto,
  getArbeitszeitkontoUebersicht,
  getErrorMessage,
  getMitarbeiterHistorie,
  listMerkmalDefinitionen,
  listMerkmalWerte,
  listUrlaubBewegungen,
  stornoArbeitszeitkontoBewegung,
  stornoUrlaubBewegung,
  updateMitarbeiter,
  updateMitarbeiterBerechtigungen,
  uploadMitarbeiterFoto,
  upsertMerkmalWerte,
} from '../../services';
import type {
  ArbeitszeitkontoUebersicht,
  BerechtigungsProfil,
  KontoBewegung,
  MerkmalDefinition,
  MitarbeiterHistorieEntry,
  MitarbeiterSummary,
} from '../../services';
import type { Qualifikation } from '../../types';
import { cn } from '../../utils';

export type DrawerTab = 'stammdaten' | 'historie' | 'konten' | 'berechtigungen';

interface Props {
  employee: MitarbeiterSummary;
  initialTab?: DrawerTab;
  qualifikationen: Qualifikation[];
  canEdit: boolean;
  canViewPrivate: boolean;
  canEditPermissions: boolean;
  canBookAccounts: boolean;
  onClose: () => void;
  onUpdated: (updated: MitarbeiterSummary) => void;
}

const HISTORIE_KATEGORIE_LABELS: Record<string, string> = {
  beschaeftigung: 'Beschäftigung',
  qualifikation: 'Qualifikation',
  abteilung: 'Abteilung',
  stammabteilung: 'Stammabteilung',
  rolle: 'Rolle',
  erfassungsmodus: 'Stempelmodus',
};

const HISTORIE_AKTION_LABELS: Record<string, string> = {
  eintritt: 'Eintritt',
  austritt: 'Austritt',
  wiedereintritt: 'Wiedereintritt',
  wechsel: 'Wechsel',
};

const VORGANG_LABELS: Record<string, string> = {
  auszahlung: 'Auszahlung',
  korrektur: 'Korrektur',
  uebertrag: 'Übertrag',
  verfall: 'Verfall',
  storno: 'Storno',
};

function fmtDeNum(val: number | string, digits = 2, signed = false): string {
  const num = Number(val);
  const abs = Math.abs(num).toFixed(digits).replace('.', ',');
  if (signed) {
    return `${num >= 0 ? '+' : '-'}${abs}`;
  }
  return num < 0 ? `-${abs}` : abs;
}

function fmtDateDE(iso?: string | null): string {
  if (!iso) return '';
  const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})/);
  return m ? `${m[3]}.${m[2]}.${m[1]}` : iso;
}

const DEFAULT_BERECHTIGUNGEN_BY_ROLLE: Record<string, BerechtigungsProfil> = {
  admin: {
    mitarbeiter_lesen: 'alle',
    mitarbeiter_bearbeiten: true,
    zeitmodelle_bearbeiten: true,
    auftraege_sichtbarkeit: 'alle',
    auftraege_bearbeiten: true,
    auswertung_sichtbarkeit: 'mandant',
    auswertung_export: true,
    lohn_auszahlung_buchen: true,
    konten_historie_sehen: true,
    merkmale_verwalten: true,
    api_schluessel_verwalten: true,
    audit_lesen: true,
  },
  sachbearbeiter_lohn: {
    mitarbeiter_lesen: 'alle',
    mitarbeiter_bearbeiten: false,
    zeitmodelle_bearbeiten: false,
    auftraege_sichtbarkeit: 'alle',
    auftraege_bearbeiten: false,
    auswertung_sichtbarkeit: 'mandant',
    auswertung_export: true,
    lohn_auszahlung_buchen: true,
    konten_historie_sehen: true,
    merkmale_verwalten: false,
    api_schluessel_verwalten: false,
    audit_lesen: true,
  },
  pruefer_readonly: {
    mitarbeiter_lesen: 'alle',
    mitarbeiter_bearbeiten: false,
    zeitmodelle_bearbeiten: false,
    auftraege_sichtbarkeit: 'alle',
    auftraege_bearbeiten: false,
    auswertung_sichtbarkeit: 'mandant',
    auswertung_export: false,
    lohn_auszahlung_buchen: false,
    konten_historie_sehen: true,
    merkmale_verwalten: false,
    api_schluessel_verwalten: false,
    audit_lesen: true,
  },
  projektleiter: {
    mitarbeiter_lesen: 'abteilung',
    mitarbeiter_bearbeiten: false,
    zeitmodelle_bearbeiten: false,
    auftraege_sichtbarkeit: 'abteilung',
    auftraege_bearbeiten: false,
    auswertung_sichtbarkeit: 'abteilung',
    auswertung_export: false,
    lohn_auszahlung_buchen: false,
    konten_historie_sehen: false,
    merkmale_verwalten: false,
    api_schluessel_verwalten: false,
    audit_lesen: false,
  },
  disponent: {
    mitarbeiter_lesen: 'abteilung',
    mitarbeiter_bearbeiten: false,
    zeitmodelle_bearbeiten: false,
    auftraege_sichtbarkeit: 'abteilung',
    auftraege_bearbeiten: false,
    auswertung_sichtbarkeit: 'abteilung',
    auswertung_export: false,
    lohn_auszahlung_buchen: false,
    konten_historie_sehen: false,
    merkmale_verwalten: false,
    api_schluessel_verwalten: false,
    audit_lesen: false,
  },
  kolonnenführer: {
    mitarbeiter_lesen: 'kolonne',
    mitarbeiter_bearbeiten: false,
    zeitmodelle_bearbeiten: false,
    auftraege_sichtbarkeit: 'kolonne',
    auftraege_bearbeiten: false,
    auswertung_sichtbarkeit: 'kolonne',
    auswertung_export: false,
    lohn_auszahlung_buchen: false,
    konten_historie_sehen: false,
    merkmale_verwalten: false,
    api_schluessel_verwalten: false,
    audit_lesen: false,
  },
  mitarbeiter: {
    mitarbeiter_lesen: 'keine',
    mitarbeiter_bearbeiten: false,
    zeitmodelle_bearbeiten: false,
    auftraege_sichtbarkeit: 'kolonne',
    auftraege_bearbeiten: false,
    auswertung_sichtbarkeit: 'eigene',
    auswertung_export: false,
    lohn_auszahlung_buchen: false,
    konten_historie_sehen: false,
    merkmale_verwalten: false,
    api_schluessel_verwalten: false,
    audit_lesen: false,
  },
};

const READONLY_LOCKED_FALSE_KEYS = new Set<keyof BerechtigungsProfil>([
  'mitarbeiter_bearbeiten',
  'zeitmodelle_bearbeiten',
  'auftraege_bearbeiten',
  'auswertung_export',
  'lohn_auszahlung_buchen',
  'merkmale_verwalten',
  'api_schluessel_verwalten',
]);

const BOOLEAN_PERM_LABELS: { key: keyof BerechtigungsProfil; label: string; desc: string }[] = [
  { key: 'mitarbeiter_bearbeiten', label: 'Mitarbeiter bearbeiten', desc: 'Stammdaten, Qualifikation und Abteilungen ändern' },
  { key: 'zeitmodelle_bearbeiten', label: 'Zeitmodelle bearbeiten', desc: 'Arbeitszeitmodelle und Zuweisungen anpassen' },
  { key: 'auftraege_bearbeiten', label: 'Aufträge bearbeiten', desc: 'Aufträge anlegen, Leistungen ändern, Standorte pflegen' },
  { key: 'auswertung_export', label: 'Auswertungen exportieren', desc: 'CSV/Excel/DATEV-Berichte aus Analytics herunterladen' },
  { key: 'lohn_auszahlung_buchen', label: 'Konten & Auszahlung buchen (+/-)', desc: 'Überstunden-/Urlaubskorrekturen & GoBD-Stornos buchen' },
  { key: 'konten_historie_sehen', label: 'Konten- & Lohn-Historie sehen', desc: 'Überstunden- und Urlaubs-Bewegungen anderer einsehen' },
  { key: 'merkmale_verwalten', label: 'Merkmale definieren', desc: 'Mandantenspezifische eigene Merkmale verwalten' },
  { key: 'api_schluessel_verwalten', label: 'API-Schlüssel verwalten', desc: 'Externe REST-API-Tokens erzeugen oder widerrufen' },
  { key: 'audit_lesen', label: 'Audit-Log einsehen', desc: 'GoBD-Änderungsprotokolle lesen (unveränderlich)' },
];

export const MitarbeiterDetailDrawer: React.FC<Props> = ({
  employee,
  initialTab = 'stammdaten',
  qualifikationen,
  canEdit,
  canViewPrivate,
  canEditPermissions,
  canBookAccounts,
  onClose,
  onUpdated,
}) => {
  const [tab, setTab] = useState<DrawerTab>(initialTab);
  const [fehler, setFehler] = useState<string | null>(null);
  const [hinweis, setHinweis] = useState<string | null>(null);

  // Tab 1: Stammdaten + Merkmale
  const [vorname, setVorname] = useState(employee.vorname ?? '');
  const [nachname, setNachname] = useState(employee.nachname ?? '');
  const [namenskuerzel, setNamenskuerzel] = useState(employee.namenskuerzel ?? '');
  const [personalnummer, setPersonalnummer] = useState(employee.personalnummer ?? '');
  const [abteilung, setAbteilung] = useState(employee.abteilung ?? '');
  const [stammabteilung, setStammabteilung] = useState(employee.stammabteilung ?? '');
  const [telefon, setTelefon] = useState(employee.telefon ?? '');
  const [qualifikationId, setQualifikationId] = useState(employee.qualifikation_id ?? '');
  const [eintrittsdatum, setEintrittsdatum] = useState(employee.eintrittsdatum ?? '');
  const [austrittsdatum, setAustrittsdatum] = useState(
    employee.austrittsdatum ?? new Date().toISOString().slice(0, 10)
  );
  const [emailPrivat, setEmailPrivat] = useState(employee.email_privat ?? '');
  const [telefonPrivat, setTelefonPrivat] = useState(employee.telefon_privat ?? '');
  const [savingStamm, setSavingStamm] = useState(false);
  const [fotoBusy, setFotoBusy] = useState(false);
  const [fotoConsent, setFotoConsent] = useState(true);

  const [merkmalDefs, setMerkmalDefs] = useState<MerkmalDefinition[]>([]);
  const [merkmalValues, setMerkmalValues] = useState<Record<string, string | boolean | null>>({});
  const [savingMerkmale, setSavingMerkmale] = useState(false);

  // Tab 2: Historie
  const [historie, setHistorie] = useState<MitarbeiterHistorieEntry[]>([]);
  const [loadingHistorie, setLoadingHistorie] = useState(false);

  // Tab 3: Konten (+/-)
  const [kontoJahr, setKontoJahr] = useState(new Date().getFullYear());
  const [kontoTyp, setKontoTyp] = useState<'ueberstunden' | 'urlaub'>('ueberstunden');
  const [azkUebersicht, setAzkUebersicht] = useState<ArbeitszeitkontoUebersicht | null>(null);
  const [urlaubBew, setUrlaubBew] = useState<KontoBewegung[]>([]);
  const [loadingKonten, setLoadingKonten] = useState(false);
  const [vorgangsart, setVorgangsart] = useState<'auszahlung' | 'korrektur' | 'uebertrag' | 'verfall'>('auszahlung');
  const [betragStr, setBetragStr] = useState('-8.00');
  const [gueltigAm, setGueltigAm] = useState(new Date().toISOString().slice(0, 10));
  const [periodeMonat, setPeriodeMonat] = useState<string>(String(new Date().getMonth() + 1));
  const [kontoGrund, setKontoGrund] = useState('');
  const [bookingKonto, setBookingKonto] = useState(false);
  const [stornoTargetId, setStornoTargetId] = useState<string | null>(null);
  const [stornoGrund, setStornoGrund] = useState('');

  // Tab 4: Berechtigungen
  const roleDefaults =
    DEFAULT_BERECHTIGUNGEN_BY_ROLLE[employee.rolle] ?? DEFAULT_BERECHTIGUNGEN_BY_ROLLE.mitarbeiter;
  const [permState, setPermState] = useState<BerechtigungsProfil>({
    ...roleDefaults,
    ...(employee.effektive_berechtigungen ?? {}),
  });
  const [savingPerms, setSavingPerms] = useState(false);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onClose]);

  // Merkmale laden
  const ladeMerkmale = useCallback(async () => {
    try {
      const [defs, werte] = await Promise.all([
        listMerkmalDefinitionen({ ziel_typ: 'mitarbeiter' }),
        listMerkmalWerte('mitarbeiter', employee.id),
      ]);
      setMerkmalDefs(defs);
      const map: Record<string, string | boolean | null> = {};
      for (const d of defs) {
        map[d.schluessel] = d.datentyp === 'boolean' ? false : '';
      }
      for (const w of werte) {
        map[w.schluessel] = w.datentyp === 'boolean' ? Boolean(w.wert_bool) : w.wert_text ?? '';
      }
      setMerkmalValues(map);
    } catch {
      // Optional falls Rolle keinen Zugriff auf Merkmale hat
    }
  }, [employee.id]);

  const ladeHistorie = useCallback(async () => {
    setLoadingHistorie(true);
    try {
      const rows = await getMitarbeiterHistorie(employee.id);
      setHistorie(rows);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setLoadingHistorie(false);
    }
  }, [employee.id]);

  const ladeKonten = useCallback(async () => {
    setLoadingKonten(true);
    try {
      const [azk, urlaub] = await Promise.all([
        getArbeitszeitkontoUebersicht({ user_id: employee.id, jahr: kontoJahr }),
        listUrlaubBewegungen({ user_id: employee.id, jahr: kontoJahr }),
      ]);
      setAzkUebersicht(azk);
      setUrlaubBew(urlaub);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setLoadingKonten(false);
    }
  }, [employee.id, kontoJahr]);

  useEffect(() => {
    void ladeMerkmale();
  }, [ladeMerkmale]);

  useEffect(() => {
    if (tab === 'historie') void ladeHistorie();
    if (tab === 'konten') void ladeKonten();
  }, [tab, ladeHistorie, ladeKonten]);

  const handleSaveStammdaten = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingStamm(true);
    setFehler(null);
    setHinweis(null);
    try {
      const updated = await updateMitarbeiter(employee.id, {
        vorname: vorname.trim(),
        nachname: nachname.trim(),
        namenskuerzel: namenskuerzel.trim() || null,
        personalnummer: personalnummer.trim() || null,
        abteilung: abteilung.trim() || null,
        stammabteilung: stammabteilung.trim() || null,
        telefon: telefon.trim() || null,
        qualifikation_id: qualifikationId || null,
        clear_qualifikation: !qualifikationId && Boolean(employee.qualifikation_id),
        eintrittsdatum: eintrittsdatum || null,
        ...(canViewPrivate
          ? {
              email_privat: emailPrivat.trim() || null,
              telefon_privat: telefonPrivat.trim() || null,
            }
          : {}),
      });
      onUpdated(updated);
      setHinweis('Stammdaten gespeichert.');
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setSavingStamm(false);
    }
  };

  const handleFotoUpload = async (file: File | null | undefined) => {
    if (!file) return;
    if (!fotoConsent) {
      setFehler('Bitte bestätigen Sie zunächst die freiwillige DSGVO-Einwilligung für das Profilfoto.');
      return;
    }
    setFotoBusy(true);
    setFehler(null);
    setHinweis(null);
    try {
      const updated = await uploadMitarbeiterFoto(employee.id, file, true);
      onUpdated(updated);
      setHinweis('Optionales Profilfoto gespeichert (EXIF-Metadaten entfernt).');
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setFotoBusy(false);
    }
  };

  const handleFotoDelete = async () => {
    setFotoBusy(true);
    setFehler(null);
    setHinweis(null);
    try {
      const updated = await deleteMitarbeiterFoto(employee.id);
      onUpdated(updated);
      setHinweis('Profilfoto spurlos entfernt.');
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setFotoBusy(false);
    }
  };

  const handleSaveMerkmale = async () => {
    if (merkmalDefs.length === 0) return;
    setSavingMerkmale(true);
    setFehler(null);
    setHinweis(null);
    try {
      const payload: Record<string, string | boolean | null> = {};
      for (const d of merkmalDefs) {
        const val = merkmalValues[d.schluessel];
        if (d.datentyp === 'boolean') {
          payload[d.schluessel] = Boolean(val);
        } else {
          const strVal = typeof val === 'string' ? val.trim() : '';
          payload[d.schluessel] = strVal || null;
        }
      }
      await upsertMerkmalWerte('mitarbeiter', employee.id, payload);
      setHinweis('Mitarbeiter-Merkmale gespeichert.');
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setSavingMerkmale(false);
    }
  };

  const handleLifecycleChange = async (aktiv: boolean) => {
    setSavingStamm(true);
    setFehler(null);
    setHinweis(null);
    try {
      const updated = await updateMitarbeiter(employee.id, {
        is_active: aktiv,
        ...(!aktiv ? { austrittsdatum: austrittsdatum || new Date().toISOString().slice(0, 10) } : {}),
      });
      onUpdated(updated);
      setHinweis(
        aktiv
          ? 'Wiedereintritt aktiviert.'
          : 'Mitarbeiter deaktiviert; offene Zeitmodelle wurden automatisch zum Austrittsdatum beendet.'
      );
      if (tab === 'historie') await ladeHistorie();
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setSavingStamm(false);
    }
  };

  const handleBookBewegung = async (e: React.FormEvent) => {
    e.preventDefault();
    const betragNum = Number(betragStr.replace(',', '.'));
    if (!Number.isFinite(betragNum) || betragNum === 0) {
      setFehler('Bitte einen Betrag ungleich 0 angeben (+ für Gutschrift, - für Auszahlung/Abzug).');
      return;
    }
    if (kontoGrund.trim().length < 3) {
      setFehler('Bitte eine Begründung mit mindestens 3 Zeichen angeben.');
      return;
    }
    setBookingKonto(true);
    setFehler(null);
    setHinweis(null);
    try {
      const monatNum = periodeMonat ? Number(periodeMonat) : undefined;
      if (kontoTyp === 'ueberstunden') {
        const art = vorgangsart === 'korrektur' ? 'korrektur' : 'auszahlung';
        await createArbeitszeitkontoBewegung({
          user_id: employee.id,
          vorgangsart: art,
          betrag: betragNum,
          gueltig_am: gueltigAm,
          periode_jahr: Number(gueltigAm.slice(0, 4)) || kontoJahr,
          periode_monat: monatNum,
          grund: kontoGrund.trim(),
        });
      } else {
        await createUrlaubBewegung({
          user_id: employee.id,
          vorgangsart,
          betrag: betragNum,
          gueltig_am: gueltigAm,
          periode_jahr: Number(gueltigAm.slice(0, 4)) || kontoJahr,
          periode_monat: monatNum,
          grund: kontoGrund.trim(),
        });
      }
      setKontoGrund('');
      setHinweis('Konto-Bewegung GoBD-konform gebucht.');
      await ladeKonten();
    } catch (err) {
      setFehler(getErrorMessage(err));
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

  const handleSavePermissions = async () => {
    setSavingPerms(true);
    setFehler(null);
    setHinweis(null);
    try {
      const updated = await updateMitarbeiterBerechtigungen(employee.id, permState);
      onUpdated(updated);
      setHinweis('Granulare Berechtigungen gespeichert.');
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setSavingPerms(false);
    }
  };

  const handleResetPermissions = async () => {
    setSavingPerms(true);
    setFehler(null);
    setHinweis(null);
    try {
      const updated = await updateMitarbeiterBerechtigungen(employee.id, null);
      setPermState(roleDefaults);
      onUpdated(updated);
      setHinweis('Berechtigungen auf Rollen-Standard zurückgesetzt.');
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setSavingPerms(false);
    }
  };

  const isAdminTarget = employee.rolle === 'admin';
  const isReadonlyTarget = employee.rolle === 'pruefer_readonly';
  const aktivStornierteIds = new Set(
    [...(azkUebersicht?.bewegungen ?? []), ...urlaubBew]
      .map((b) => b.storniert_bewegung_id)
      .filter(Boolean)
  );

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/45"
      role="dialog"
      aria-modal="true"
      aria-labelledby="drawer-ma-title"
    >
      <div className="h-full w-full max-w-3xl overflow-y-auto border-l border-ink-border bg-surface shadow-lg">
        {/* Kopf */}
        <div className="sticky top-0 z-10 border-b border-ink-border bg-surface px-6 py-4">
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-center gap-3.5">
              <EmployeeAvatar
                mitarbeiterId={employee.id}
                name={employee.name}
                namenskuerzel={employee.namenskuerzel}
                hatFoto={Boolean(employee.hat_foto)}
                fotoVersion={employee.foto_einwilligung_am ?? String(Boolean(employee.hat_foto))}
                size="md"
              />
              <div>
                <div className="flex items-center gap-2">
                  <h2 id="drawer-ma-title" className="text-xl font-bold text-ink">
                    {employee.name}
                  </h2>
                {employee.namenskuerzel && (
                  <span className="rounded bg-surface-sunken px-2 py-0.5 font-mono text-xs font-semibold text-ink">
                    {employee.namenskuerzel}
                  </span>
                )}
                <span
                  className={cn(
                    'rounded px-2 py-0.5 text-xs font-medium',
                    employee.is_active ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
                  )}
                >
                  {employee.is_active ? 'Aktiv' : 'Ausgeschieden'}
                </span>
              </div>
              <p className="mt-0.5 text-xs text-ink-muted">
                {employee.email} · Personal-Nr.: {employee.personalnummer || '—'} · Abteilung:{' '}
                {employee.abteilung || '—'}
              </p>
              </div>
            </div>
            <button
              type="button"
              onClick={onClose}
              aria-label="Detailansicht schließen"
              className="inline-flex h-11 w-11 items-center justify-center rounded-md border border-ink-border text-ink hover:bg-surface-sunken"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          {/* 4 Tabs */}
          <div className="mt-4 flex flex-wrap gap-1.5 border-t border-ink-border pt-3">
            {[
              { id: 'stammdaten' as const, label: 'Stammdaten & Merkmale', icon: Tag },
              { id: 'historie' as const, label: 'Historie', icon: History },
              { id: 'konten' as const, label: 'Konten (+/-)', icon: Wallet },
              { id: 'berechtigungen' as const, label: 'Berechtigungen', icon: Shield },
            ].map((t) => {
              const Icon = t.icon;
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setTab(t.id)}
                  className={cn(
                    'inline-flex min-h-[40px] items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-colors',
                    tab === t.id
                      ? 'bg-primary-600 text-primary-contrast'
                      : 'border border-ink-border bg-surface-sunken text-ink hover:bg-surface'
                  )}
                >
                  <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                  {t.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="space-y-5 p-6">
          {fehler && <InlineAlert variant="danger" title="Hinweis / Fehler">{fehler}</InlineAlert>}
          {hinweis && <InlineAlert variant="success" title="Erledigt">{hinweis}</InlineAlert>}

          {/* TAB 1: STAMMDATEN & MERKMALE */}
          {tab === 'stammdaten' && (
            <div className="space-y-6">
              {/* Optionales Profilfoto (DSGVO Art. 6 Abs. 1 lit. a - keine Biometrie) */}
              <div className="flex flex-col gap-3 rounded-lg border border-ink-border bg-surface-canvas p-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-center gap-3.5">
                  <EmployeeAvatar
                    mitarbeiterId={employee.id}
                    name={employee.name}
                    namenskuerzel={employee.namenskuerzel}
                    hatFoto={Boolean(employee.hat_foto)}
                    fotoVersion={employee.foto_einwilligung_am ?? String(Boolean(employee.hat_foto))}
                    size="lg"
                  />
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <h3 className="text-sm font-semibold text-ink">
                        Profilfoto (optional)
                      </h3>
                      <span className="rounded bg-surface-sunken px-1.5 py-0.5 text-[11px] font-medium text-ink-muted">
                        Freiwillig · Keine Biometrie
                      </span>
                    </div>
                    <p className="text-xs text-ink-muted">
                      Dient ausschließlich der Orientierung in Liste, Planer und nach Terminal-Login
                      (Art. 6 Abs. 1 lit. a DSGVO). JPEG/PNG/WebP bis 5 MB; EXIF-/GPS-Daten werden entfernt.
                    </p>
                    {canEdit && (
                      <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-ink">
                        <input
                          type="checkbox"
                          checked={fotoConsent}
                          onChange={(e) => setFotoConsent(e.target.checked)}
                          className="h-3.5 w-3.5 accent-primary-600"
                        />
                        <span>Freiwillige Einwilligung liegt vor (jederzeit widerrufbar)</span>
                      </label>
                    )}
                  </div>
                </div>
                {canEdit && (
                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <label
                      className={cn(
                        'inline-flex min-h-[40px] cursor-pointer items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surface-sunken',
                        (fotoBusy || !fotoConsent) && 'pointer-events-none opacity-60'
                      )}
                    >
                      <Camera className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
                      <span>{employee.hat_foto ? 'Foto ersetzen' : 'Foto hochladen'}</span>
                      <input
                        type="file"
                        accept="image/jpeg,image/png,image/webp"
                        data-testid="drawer-foto-upload"
                        disabled={fotoBusy || !fotoConsent}
                        onChange={(e) => {
                          const f = e.target.files?.[0] ?? null;
                          e.target.value = '';
                          void handleFotoUpload(f);
                        }}
                        className="sr-only"
                      />
                    </label>
                    {employee.hat_foto && (
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        disabled={fotoBusy}
                        data-testid="drawer-foto-delete"
                        onClick={() => void handleFotoDelete()}
                      >
                        <Trash2 className="mr-1 h-3.5 w-3.5 text-danger-600" aria-hidden="true" />
                        Entfernen
                      </Button>
                    )}
                  </div>
                )}
              </div>

              <form onSubmit={handleSaveStammdaten} className="space-y-4 rounded-lg border border-ink-border p-4">
                <h3 className="font-semibold text-ink">Stammdaten &amp; Erreichbarkeit</h3>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-ink">Vorname</label>
                    <input
                      type="text"
                      disabled={!canEdit}
                      value={vorname}
                      onChange={(e) => setVorname(e.target.value)}
                      className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink disabled:opacity-60"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-ink">Nachname</label>
                    <input
                      type="text"
                      disabled={!canEdit}
                      value={nachname}
                      onChange={(e) => setNachname(e.target.value)}
                      className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink disabled:opacity-60"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-ink">Namenskürzel</label>
                    <input
                      type="text"
                      maxLength={16}
                      disabled={!canEdit}
                      value={namenskuerzel}
                      onChange={(e) => setNamenskuerzel(e.target.value)}
                      placeholder="z. B. TW"
                      className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink disabled:opacity-60"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-ink">Personalnummer (Schnittstellen)</label>
                    <input
                      type="text"
                      disabled={!canEdit}
                      value={personalnummer}
                      onChange={(e) => setPersonalnummer(e.target.value)}
                      className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink disabled:opacity-60"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-ink">Aktuelle Abteilung</label>
                    <input
                      type="text"
                      disabled={!canEdit}
                      value={abteilung}
                      onChange={(e) => setAbteilung(e.target.value)}
                      className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink disabled:opacity-60"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-ink">Stammabteilung</label>
                    <input
                      type="text"
                      disabled={!canEdit}
                      value={stammabteilung}
                      onChange={(e) => setStammabteilung(e.target.value)}
                      className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink disabled:opacity-60"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-ink">Qualifikation</label>
                    <select
                      disabled={!canEdit}
                      value={qualifikationId}
                      onChange={(e) => setQualifikationId(e.target.value)}
                      className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink disabled:opacity-60"
                    >
                      <option value="">— Keine Qualifikation —</option>
                      {qualifikationen.map((q) => (
                        <option key={q.id} value={q.id}>
                          {q.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-ink">Telefon (Firma)</label>
                    <input
                      type="text"
                      disabled={!canEdit}
                      value={telefon}
                      onChange={(e) => setTelefon(e.target.value)}
                      className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink disabled:opacity-60"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-ink">Eintrittsdatum</label>
                    <input
                      type="date"
                      disabled={!canEdit}
                      value={eintrittsdatum}
                      onChange={(e) => setEintrittsdatum(e.target.value)}
                      className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink disabled:opacity-60"
                    />
                  </div>
                </div>

                {canViewPrivate && (
                  <div className="mt-2 rounded-md border border-amber-300 bg-amber-50 p-3">
                    <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-amber-900">
                      <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                      Private Kontaktdaten (nur Admin &amp; Sachbearbeitung Lohn sichtbar)
                    </div>
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <div>
                        <label className="mb-1 block text-xs font-medium text-ink">E-Mail (Privat)</label>
                        <input
                          type="email"
                          disabled={!canEdit}
                          value={emailPrivat}
                          onChange={(e) => setEmailPrivat(e.target.value)}
                          className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                        />
                      </div>
                      <div>
                        <label className="mb-1 block text-xs font-medium text-ink">Telefon (Privat)</label>
                        <input
                          type="text"
                          disabled={!canEdit}
                          value={telefonPrivat}
                          onChange={(e) => setTelefonPrivat(e.target.value)}
                          className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                        />
                      </div>
                    </div>
                  </div>
                )}

                {canEdit && (
                  <div className="flex justify-end">
                    <Button type="submit" isLoading={savingStamm}>
                      Stammdaten speichern
                    </Button>
                  </div>
                )}
              </form>

              {/* Ausscheiden / Wiedereintritt */}
              {canEdit && (
                <div className="rounded-lg border border-ink-border p-4">
                  <h3 className="flex items-center gap-2 font-semibold text-ink">
                    {employee.is_active ? (
                      <>
                        <UserX className="h-4 w-4 text-red-600" aria-hidden="true" />
                        Ausscheiden erfassen (GoBD-sicher statt Löschen)
                      </>
                    ) : (
                      <>
                        <UserCheck className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                        Wiedereintritt aktivieren
                      </>
                    )}
                  </h3>
                  {employee.is_active ? (
                    <div className="mt-3 flex flex-wrap items-end gap-3">
                      <div>
                        <label className="mb-1 block text-xs font-medium text-ink">Austrittsdatum</label>
                        <input
                          type="date"
                          value={austrittsdatum}
                          onChange={(e) => setAustrittsdatum(e.target.value)}
                          className="min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                        />
                      </div>
                      <Button
                        type="button"
                        variant="danger"
                        isLoading={savingStamm}
                        onClick={() => void handleLifecycleChange(false)}
                      >
                        Ausscheiden speichern &amp; Konto sperren
                      </Button>
                      <p className="w-full text-xs text-ink-muted">
                        Beendet offene Zeitmodell-Zuweisungen sauber zum Austrittsdatum und sperrt aktive Sitzungen sofort. Alle historischen Stempelzeiten bleiben erhalten.
                      </p>
                    </div>
                  ) : (
                    <div className="mt-3 flex flex-wrap items-center gap-3">
                      <Button
                        type="button"
                        variant="success"
                        isLoading={savingStamm}
                        onClick={() => void handleLifecycleChange(true)}
                      >
                        Wiedereintritt durchführen (Konto reaktivieren)
                      </Button>
                    </div>
                  )}
                </div>
              )}

              {/* Individuelle Merkmale */}
              <div className="rounded-lg border border-ink-border p-4">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-semibold text-ink">Individuelle Mitarbeiter-Merkmale</h3>
                  <span className="text-xs text-ink-muted">{merkmalDefs.length} Definitionen</span>
                </div>
                {merkmalDefs.length === 0 ? (
                  <p className="mt-2 text-sm text-ink-muted">
                    Keine aktiven Mitarbeiter-Merkmale definiert. Unter „Einstellungen → Merkmale“ können Sie eigene Felder anlegen.
                  </p>
                ) : (
                  <div className="mt-3 space-y-3">
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      {merkmalDefs.map((d) => (
                        <div key={d.id}>
                          <label className="mb-1 block text-xs font-medium text-ink">
                            {d.bezeichnung}
                            {d.dsgvo_relevant && (
                              <span className="ml-1.5 rounded bg-amber-100 px-1 py-0.5 text-[10px] text-amber-900">
                                DSGVO
                              </span>
                            )}
                          </label>
                          {d.datentyp === 'boolean' ? (
                            <label className="inline-flex min-h-[44px] cursor-pointer items-center gap-2 text-sm text-ink">
                              <input
                                type="checkbox"
                                disabled={!canEdit}
                                checked={Boolean(merkmalValues[d.schluessel])}
                                onChange={(e) =>
                                  setMerkmalValues((prev) => ({ ...prev, [d.schluessel]: e.target.checked }))
                                }
                                className="h-4 w-4 accent-primary-600"
                              />
                              Ja / Vorhanden
                            </label>
                          ) : d.datentyp === 'select' ? (
                            <select
                              disabled={!canEdit}
                              value={typeof merkmalValues[d.schluessel] === 'string' ? String(merkmalValues[d.schluessel]) : ''}
                              onChange={(e) =>
                                setMerkmalValues((prev) => ({ ...prev, [d.schluessel]: e.target.value }))
                              }
                              className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                            >
                              <option value="">— Auswählen —</option>
                              {(d.optionen || []).map((opt) => (
                                <option key={opt} value={opt}>
                                  {opt}
                                </option>
                              ))}
                            </select>
                          ) : (
                            <input
                              type="text"
                              disabled={!canEdit}
                              value={typeof merkmalValues[d.schluessel] === 'string' ? String(merkmalValues[d.schluessel]) : ''}
                              onChange={(e) =>
                                setMerkmalValues((prev) => ({ ...prev, [d.schluessel]: e.target.value }))
                              }
                              className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                            />
                          )}
                        </div>
                      ))}
                    </div>
                    {canEdit && (
                      <div className="flex justify-end">
                        <Button type="button" onClick={() => void handleSaveMerkmale()} isLoading={savingMerkmale}>
                          Merkmale speichern
                        </Button>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* TAB 2: HISTORIE */}
          {tab === 'historie' && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-ink">Lebenszyklus- &amp; Wechsel-Historie</h3>
                <Button variant="secondary" size="sm" onClick={() => void ladeHistorie()}>
                  Aktualisieren
                </Button>
              </div>
              {loadingHistorie ? (
                <Spinner size="md" className="py-8" />
              ) : historie.length === 0 ? (
                <p className="rounded-lg border border-ink-border p-4 text-sm text-ink-muted">
                  Noch keine Lebenszyklus-Einträge protokolliert.
                </p>
              ) : (
                <ol className="space-y-2.5 border-l-2 border-ink-border pl-4">
                  {historie.map((h) => (
                    <li key={h.id} className="rounded-lg border border-ink-border bg-surface-sunken p-3 text-sm">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-ink">
                          {HISTORIE_KATEGORIE_LABELS[h.kategorie] ?? h.kategorie} ·{' '}
                          {HISTORIE_AKTION_LABELS[h.aktion] ?? h.aktion}
                        </span>
                        <span className="font-mono text-xs text-ink-muted">
                          {fmtDateDE(h.gueltig_ab || h.gueltig_bis || (h.created_at ? h.created_at.slice(0, 10) : ''))}
                        </span>
                      </div>
                      {(h.alter_wert || h.neuer_wert) && (
                        <div className="mt-1 text-xs text-ink">
                          {h.alter_wert ? <span className="line-through text-ink-muted">{h.alter_wert}</span> : null}
                          {h.alter_wert && h.neuer_wert ? ' → ' : null}
                          {h.neuer_wert ? <span className="font-medium">{h.neuer_wert}</span> : null}
                        </div>
                      )}
                      {h.grund && <p className="mt-1 text-xs text-ink-muted">{h.grund}</p>}
                    </li>
                  ))}
                </ol>
              )}
            </div>
          )}

          {/* TAB 3: KONTEN (+/- LEDGER) */}
          {tab === 'konten' && (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setKontoTyp('ueberstunden')}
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
                    onClick={() => setKontoTyp('urlaub')}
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
                  <label className="text-xs font-medium text-ink">Jahr:</label>
                  <input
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
                        <div className="mt-1 font-mono text-lg font-bold text-ink">
                          {fmtDeNum(azkUebersicht.soll_stunden_gesamt)} Std
                        </div>
                      </div>
                      <div className="rounded-lg border border-ink-border bg-surface-sunken p-3">
                        <div className="text-xs text-ink-muted">Ist gesamt</div>
                        <div className="mt-1 font-mono text-lg font-bold text-ink">
                          {fmtDeNum(azkUebersicht.ist_stunden_gesamt)} Std
                        </div>
                      </div>
                      <div className="rounded-lg border border-ink-border bg-surface-sunken p-3">
                        <div className="text-xs text-ink-muted">Bewegungen (+/-)</div>
                        <div className="mt-1 font-mono text-lg font-bold text-ink">
                          {fmtDeNum(azkUebersicht.bewegungen_summe_stunden, 2, true)} Std
                        </div>
                      </div>
                      <div className="rounded-lg border border-primary-600/40 bg-surface-sunken p-3">
                        <div className="text-xs text-ink-muted">Aktueller Saldo</div>
                        <div className="mt-1 font-mono text-lg font-bold text-primary-ink">
                          {fmtDeNum(azkUebersicht.aktueller_saldo_stunden)} Std
                        </div>
                      </div>
                    </div>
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
                          <label className="mb-1 block text-xs font-medium text-ink">Vorgangsart</label>
                          <select
                            value={vorgangsart}
                            onChange={(e) => setVorgangsart(e.target.value as typeof vorgangsart)}
                            className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                          >
                            <option value="auszahlung">Auszahlung (z. B. - Stunden/Tage)</option>
                            <option value="korrektur">Korrektur (+/-)</option>
                            {kontoTyp === 'urlaub' && <option value="uebertrag">Übertrag (+)</option>}
                            {kontoTyp === 'urlaub' && <option value="verfall">Verfall (-)</option>}
                          </select>
                        </div>
                        <div>
                          <label className="mb-1 block text-xs font-medium text-ink">
                            Betrag ({kontoTyp === 'ueberstunden' ? 'Std +/-' : 'Tage +/-'}) *
                          </label>
                          <input
                            type="text"
                            required
                            value={betragStr}
                            onChange={(e) => setBetragStr(e.target.value)}
                            placeholder="-8.00 oder +4.50"
                            className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 font-mono text-sm text-ink"
                          />
                        </div>
                        <div>
                          <label className="mb-1 block text-xs font-medium text-ink">Gültig am</label>
                          <input
                            type="date"
                            required
                            value={gueltigAm}
                            onChange={(e) => setGueltigAm(e.target.value)}
                            className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-sm text-ink"
                          />
                        </div>
                        <div>
                          <label className="mb-1 block text-xs font-medium text-ink">Periode Monat (für Lohn-Sperrprüfung)</label>
                          <select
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
                          <label className="mb-1 block text-xs font-medium text-ink">Begründung *</label>
                          <input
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
                    </form>
                  )}

                  {/* Ledger Tabelle */}
                  <div className="overflow-x-auto rounded-lg border border-ink-border">
                    <table className="min-w-full divide-y divide-ink-border text-sm">
                      <thead className="bg-surface-sunken text-left text-xs font-semibold text-ink-muted">
                        <tr>
                          <th className="px-3 py-2">Datum</th>
                          <th className="px-3 py-2">Vorgang</th>
                          <th className="px-3 py-2 text-right">Betrag</th>
                          <th className="px-3 py-2">Begründung</th>
                          <th className="px-3 py-2 text-right">GoBD-Storno</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-ink-border">
                        {(kontoTyp === 'ueberstunden'
                          ? azkUebersicht?.bewegungen ?? []
                          : urlaubBew
                        ).map((b) => {
                          const isStornoRow = b.vorgangsart === 'storno';
                          const alreadyStorniert = aktivStornierteIds.has(b.id);
                          return (
                            <tr key={b.id}>
                              <td className="px-3 py-2 font-mono text-xs text-ink">{fmtDateDE(b.gueltig_am)}</td>
                              <td className="px-3 py-2 text-xs font-semibold text-ink">
                                {VORGANG_LABELS[b.vorgangsart] ?? b.vorgangsart}
                              </td>
                              <td
                                className={cn(
                                  'px-3 py-2 text-right font-mono font-semibold',
                                  Number(b.betrag) >= 0 ? 'text-emerald-700' : 'text-red-700'
                                )}
                              >
                                {fmtDeNum(b.betrag, 2, true)}{' '}
                                {kontoTyp === 'ueberstunden' ? 'Std' : 'Tage'}
                              </td>
                              <td className="px-3 py-2 text-xs text-ink">{b.grund}</td>
                              <td className="px-3 py-2 text-right">
                                {canBookAccounts && !isStornoRow && !alreadyStorniert ? (
                                  stornoTargetId === b.id ? (
                                    <div className="flex items-center justify-end gap-1.5">
                                      <input
                                        type="text"
                                        value={stornoGrund}
                                        onChange={(e) => setStornoGrund(e.target.value)}
                                        placeholder="Stornogrund..."
                                        className="w-36 rounded border border-ink-border bg-surface px-2 py-1 text-xs"
                                      />
                                      <Button
                                        size="sm"
                                        variant="danger"
                                        onClick={() => void handleStorno(b)}
                                      >
                                        OK
                                      </Button>
                                      <Button
                                        size="sm"
                                        variant="secondary"
                                        onClick={() => setStornoTargetId(null)}
                                      >
                                        ×
                                      </Button>
                                    </div>
                                  ) : (
                                    <Button
                                      size="sm"
                                      variant="secondary"
                                      onClick={() => {
                                        setStornoTargetId(b.id);
                                        setStornoGrund('');
                                      }}
                                    >
                                      <RotateCcw className="mr-1 h-3 w-3" aria-hidden="true" />
                                      Stornieren
                                    </Button>
                                  )
                                ) : (
                                  <span className="text-xs text-ink-muted">
                                    {isStornoRow ? 'Stornobuchung' : alreadyStorniert ? 'Storniert' : '—'}
                                  </span>
                                )}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
            </div>
          )}

          {/* TAB 4: GRANULARE BERECHTIGUNGEN */}
          {tab === 'berechtigungen' && (
            <div className="space-y-4">
              <div className="rounded-lg border border-sky-300 bg-sky-50 p-4 text-sm text-sky-950">
                <div className="flex items-start gap-2">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-sky-700" aria-hidden="true" />
                  <div>
                    <strong>Datenschutz &amp; Abteilungs-Abschottung — Pro &amp; Contra:</strong>
                    <p className="mt-1 text-xs leading-relaxed">
                      <strong>Pro:</strong> Große Betriebe schützen Personaldaten, Stundensätze und fremde Baustellen — Mitarbeiter und Abteilungsleiter sehen nur ihre eigene Abteilung bzw. Kolonne.
                      <br />
                      <strong>Contra:</strong> Strenge Abschottung erschwert vertretungsweise Aushilfe über Abteilungsgrenzen hinweg und erfordert bewusste Freigaben bei Projektwechseln.
                    </p>
                  </div>
                </div>
              </div>

              {(isAdminTarget || isReadonlyTarget) && (
                <InlineAlert variant="warning" title="Rollen-Invariante aktiv">
                  {isAdminTarget
                    ? 'Administratoren behalten systemseitig immer vollen Mandantenzugriff.'
                    : 'Die Rolle „Prüfer (read-only)“ bleibt schreibgeschützt — Schreibrechte sind dauerhaft gesperrt.'}
                </InlineAlert>
              )}

              <div className="grid grid-cols-1 gap-3 rounded-lg border border-ink-border p-4 sm:grid-cols-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-ink">Mitarbeiter einsehen</label>
                  <select
                    disabled={!canEditPermissions || isAdminTarget}
                    value={permState.mitarbeiter_lesen}
                    onChange={(e) =>
                      setPermState((p) => ({
                        ...p,
                        mitarbeiter_lesen: e.target.value as BerechtigungsProfil['mitarbeiter_lesen'],
                      }))
                    }
                    className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-2.5 py-2 text-sm text-ink"
                  >
                    <option value="alle">Alle (Mandant)</option>
                    <option value="abteilung">Eigene Abteilung</option>
                    <option value="kolonne">Eigene Kolonne</option>
                    <option value="keine">Keine (nur selbst)</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-ink">Aufträge Sichtbarkeit</label>
                  <select
                    disabled={!canEditPermissions || isAdminTarget}
                    value={permState.auftraege_sichtbarkeit}
                    onChange={(e) =>
                      setPermState((p) => ({
                        ...p,
                        auftraege_sichtbarkeit: e.target.value as BerechtigungsProfil['auftraege_sichtbarkeit'],
                      }))
                    }
                    className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-2.5 py-2 text-sm text-ink"
                  >
                    <option value="alle">Alle Aufträge</option>
                    <option value="abteilung">Eigene Abteilung</option>
                    <option value="kolonne">Eigene Kolonne</option>
                    <option value="eigene">Nur eigene / gebuchte</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-ink">Auswertung / Analytics</label>
                  <select
                    disabled={!canEditPermissions || isAdminTarget}
                    value={permState.auswertung_sichtbarkeit}
                    onChange={(e) =>
                      setPermState((p) => ({
                        ...p,
                        auswertung_sichtbarkeit: e.target.value as BerechtigungsProfil['auswertung_sichtbarkeit'],
                      }))
                    }
                    className="w-full min-h-[44px] rounded-md border border-ink-border bg-surface px-2.5 py-2 text-sm text-ink"
                  >
                    <option value="mandant">Gesamter Mandant</option>
                    <option value="abteilung">Eigene Abteilung</option>
                    <option value="kolonne">Eigene Kolonne</option>
                    <option value="eigene">Nur eigene Zeiten</option>
                    <option value="keine">Gesperrt (keine)</option>
                  </select>
                </div>
              </div>

              <div className="divide-y divide-ink-border rounded-lg border border-ink-border">
                {BOOLEAN_PERM_LABELS.map((item) => {
                  const locked = isAdminTarget || (isReadonlyTarget && READONLY_LOCKED_FALSE_KEYS.has(item.key));
                  const val = Boolean(permState[item.key]);
                  const defaultVal = Boolean(roleDefaults[item.key]);
                  return (
                    <label
                      key={item.key}
                      className="flex min-h-[52px] cursor-pointer items-center justify-between gap-4 px-4 py-2.5 hover:bg-surface-sunken"
                    >
                      <div>
                        <div className="flex items-center gap-2 text-sm font-medium text-ink">
                          <span>{item.label}</span>
                          {val !== defaultVal && (
                            <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[11px] font-medium text-amber-900">
                              Überschrieben
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-ink-muted">{item.desc}</p>
                      </div>
                      <input
                        type="checkbox"
                        disabled={!canEditPermissions || locked}
                        checked={val}
                        onChange={(e) =>
                          setPermState((p) => ({ ...p, [item.key]: e.target.checked }))
                        }
                        className="h-5 w-5 shrink-0 accent-primary-600 disabled:opacity-50"
                      />
                    </label>
                  );
                })}
              </div>

              {canEditPermissions && (
                <div className="sticky bottom-0 z-10 -mx-6 flex flex-wrap items-center justify-between gap-3 border-t border-ink-border bg-surface px-6 py-3 shadow-sm">
                  <Button
                    type="button"
                    variant="secondary"
                    isLoading={savingPerms}
                    onClick={() => void handleResetPermissions()}
                  >
                    <RotateCcw className="mr-1.5 h-4 w-4" aria-hidden="true" />
                    Auf Rollen-Standard zurücksetzen
                  </Button>
                  <Button type="button" isLoading={savingPerms} onClick={() => void handleSavePermissions()}>
                    Berechtigungen speichern
                  </Button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
