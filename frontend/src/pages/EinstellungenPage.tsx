/**
 * EinstellungenPage
 * Admin-Einstellungen des Mandanten: SMTP-Mailversand, Mindestlohn und 2FA
 * (GET /settings/mail, GET /settings/mindestlohn beim Laden), dazu die
 * BMF-Reisepauschalen (eigener Datenzugang in der Karte).
 */

import React, { useCallback, useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { AlertCircle } from 'lucide-react';
import { MainLayout } from '../layouts';
import { AuditChangeHistoryPanel, BereichsHistorieButton } from '../components/audit';
import { BereichsLeitfaden, Button, Spinner } from '../components/common';
import { ScenarioPickerLauncher } from '../components/hilfe';
import {
  ArbzgDriftSettingsCard,
  AussendienstCard,
  BmfPauschalenCard,
  DesignBrandingCard,
  GpsSettingsCard,
  HorizontCard,
  MailSettingsCard,
  MindestlohnCard,
  MfaStatusCard,
  MfaPolicyCard,
  PasskeyStatusCard,
  Ms13EinstellungenLinks,
} from '../components/settings';
import { fetchMailSettings, fetchMindestlohn, getErrorMessage } from '../services';
import type { MailSettings, MindestlohnSettings } from '../types';

export const EinstellungenPage: React.FC = () => {
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [mailSettings, setMailSettings] = useState<MailSettings | null>(null);
  const [mindestlohnSettings, setMindestlohnSettings] = useState<MindestlohnSettings | null>(null);
  const { hash } = useLocation();

  const loadSettings = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const [mail, mindestlohn] = await Promise.all([fetchMailSettings(), fetchMindestlohn()]);
      setMailSettings(mail);
      setMindestlohnSettings(mindestlohn);
    } catch (err) {
      setLoadError(getErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSettings();
  }, [loadSettings]);

  // Sprunganker wie #bmf-pauschalen (aus der Auswertung): die Karten stehen erst nach dem Laden
  useEffect(() => {
    if (!hash) return;
    document.getElementById(hash.slice(1))?.scrollIntoView({ block: 'start' });
  }, [hash, isLoading]);

  return (
    <MainLayout>
      <div className="mx-auto max-w-2xl space-y-8">
        <div>
          <h1 className="text-3xl font-bold text-ink">Einstellungen</h1>
          <p className="mt-1 text-ink-muted">
            Hier verwalten Sie mandantenbezogene Einstellungen für Design &amp; Kunden-Branding,
            den E-Mail-Versand, den Mindestlohn, die BMF-Reisepauschalen, Branche &amp; Module
            sowie die Pausenautomatik.
          </p>
        </div>

        <BereichsLeitfaden
          kurzbeschreibung="Alle zentralen Firmenregeln an einem Ort – jede Änderung wird automatisch im revisionssicheren Audit-Protokoll gespeichert."
          schritte={[
            'Unter „Design & Kunden-Branding“ passen Sie Farbschema, Akzentfarbe und Firmennamen im Header live und mandantenweit an.',
            'Unter „Branche & Module“ passen Sie die sichtbare Oberfläche an Ihren Betriebstyp an (mit Vorschau und Rückgängig-Funktion).',
            'Aktivieren Sie die 2FA-Pflicht für Administratoren; Admins melden sich getrennt über /admin/login an.',
            'SMTP-Mailversand und Mindestlohn (MiLoG) gelten mandantenweit für Hinweise, Passwort-Resets und Auswertungen.',
            'Unter „BMF-Reisepauschalen“ bestätigen Sie den Tabellenstand eines Jahres oder laden einen neuen Stand, bevor Auswertung und Export darauf aufbauen.',
          ]}
        />

        <div className="flex flex-wrap items-center gap-2">
          <BereichsHistorieButton bereich="einstellungen" label="Änderungshistorie Einstellungen & Sicherheit" />
          <ScenarioPickerLauncher variant="compact" initialCategory="admin" buttonLabel="Assistent" />
        </div>

        <Ms13EinstellungenLinks />

        <DesignBrandingCard />

        {isLoading && <Spinner size="lg" className="py-12" />}

        {loadError && (
          <div
            role="alert"
            className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
          >
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <div className="space-y-3">
                <p>{loadError}</p>
                <Button variant="secondary" size="sm" onClick={() => void loadSettings()}>
                  Erneut versuchen
                </Button>
              </div>
            </div>
          </div>
        )}

        {!isLoading && !loadError && mailSettings && mindestlohnSettings && (
          <>
            <MailSettingsCard initialSettings={mailSettings} />
            <MindestlohnCard initialSettings={mindestlohnSettings} />
            <HorizontCard />
            <MfaStatusCard />
            <PasskeyStatusCard />
            <MfaPolicyCard />
            <AussendienstCard />
          </>
        )}

        {/* laedt ihre eigenen Daten (siehe Dateikopf) und steht deshalb ausserhalb
            des Blocks: der Anker #bmf-pauschalen springt auch an, wenn GET
            /settings/mail oder /settings/mindestlohn scheitert */}
        <BmfPauschalenCard />

        {!isLoading && !loadError && mailSettings && mindestlohnSettings && (
          <>
            <GpsSettingsCard />
            <ArbzgDriftSettingsCard />
            <AuditChangeHistoryPanel title="Einstellungen & Stammdaten Historie" />
          </>
        )}
      </div>
    </MainLayout>
  );
};
