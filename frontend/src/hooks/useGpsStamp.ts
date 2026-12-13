/**
 * useGpsStamp — Steuert Mandanten-GPS-Policy, DSGVO-Consent-Prompt und
 * non-blocking Standorterfassung bei Kommen/Pause/Gehen/Auftragswechsel.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchGpsPolicy } from '../services';
import type { GpsCaptureFields, GpsPlatform, GpsPolicy } from '../types';
import {
  captureGpsForStamp,
  detectLocationPlatform,
  readGpsConsentChoice,
  saveGpsConsentChoice,
} from '../utils';

interface PendingPrompt {
  resolve: (consentGranted: boolean) => void;
}

export function useGpsStamp() {
  const [policy, setPolicy] = useState<GpsPolicy | null>(null);
  const [consentChoice, setConsentChoice] = useState<boolean | null>(() => readGpsConsentChoice());
  const [promptOpen, setPromptOpen] = useState(false);
  const [isCapturingGps, setIsCapturingGps] = useState(false);
  const pendingRef = useRef<PendingPrompt | null>(null);
  const platform: GpsPlatform = detectLocationPlatform();

  const reloadPolicy = useCallback(async () => {
    try {
      const next = await fetchGpsPolicy();
      setPolicy(next);
      return next;
    } catch {
      return null;
    }
  }, []);

  useEffect(() => {
    void reloadPolicy();
  }, [reloadPolicy]);

  const askConsentIfNeeded = useCallback((): Promise<boolean> => {
    if (consentChoice !== null) {
      return Promise.resolve(consentChoice);
    }
    return new Promise<boolean>((resolve) => {
      pendingRef.current = { resolve };
      setPromptOpen(true);
    });
  }, [consentChoice]);

  const confirmAllow = useCallback(() => {
    saveGpsConsentChoice(true);
    setConsentChoice(true);
    setPromptOpen(false);
    pendingRef.current?.resolve(true);
    pendingRef.current = null;
  }, []);

  const confirmSkip = useCallback(() => {
    saveGpsConsentChoice(false);
    setConsentChoice(false);
    setPromptOpen(false);
    pendingRef.current?.resolve(false);
    pendingRef.current = null;
  }, []);

  const cancelPrompt = useCallback(() => {
    setPromptOpen(false);
    pendingRef.current?.resolve(false);
    pendingRef.current = null;
  }, []);

  const setConsentPreference = useCallback((granted: boolean) => {
    saveGpsConsentChoice(granted);
    setConsentChoice(granted);
  }, []);

  const resolveGpsCapture = useCallback(
    async (zweck = 'Arbeitszeit- & Auftrags-Nachweis'): Promise<GpsCaptureFields> => {
      const activePolicy = policy ?? (await reloadPolicy());
      if (!activePolicy || !activePolicy.effective_enabled) {
        return {
          gps_status: 'disabled_by_policy',
          gps_source_hint: 'unavailable',
          gps_platform: platform,
          gps_consent: false,
        };
      }
      const consent = await askConsentIfNeeded();
      setIsCapturingGps(true);
      try {
        return await captureGpsForStamp({
          policy: activePolicy,
          consentGranted: consent,
          zweck,
        });
      } finally {
        setIsCapturingGps(false);
      }
    },
    [askConsentIfNeeded, platform, policy, reloadPolicy]
  );

  return {
    policy,
    platform,
    consentChoice,
    promptOpen,
    isCapturingGps,
    resolveGpsCapture,
    confirmAllow,
    confirmSkip,
    cancelPrompt,
    setConsentPreference,
    reloadPolicy,
  };
}
