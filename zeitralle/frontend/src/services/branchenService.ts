/**
 * Branchen Service (MS 13)
 * Branchen-Presets und wirksame Modul-Flags des Mandanten (/branchen).
 * Preset waehlen und Flags setzen liefert beide den neuen Stand zurueck.
 */

import { apiClient } from './api';
import type {
  BranchenEinstellungen,
  ModuleFlagsSetzenRequest,
  PresetKatalogResponse,
  PresetWaehlenRequest,
} from '../types';

export function fetchPresetKatalog(): Promise<PresetKatalogResponse> {
  return apiClient.get<PresetKatalogResponse>('/branchen/presets').then((res) => res.data);
}

export function fetchBranchenEinstellungen(): Promise<BranchenEinstellungen> {
  return apiClient.get<BranchenEinstellungen>('/branchen/einstellungen').then((res) => res.data);
}

/** Loescht die Ueberschreibungen einzelner Module und setzt den Preset-Stand. */
export function presetWaehlen(request: PresetWaehlenRequest): Promise<BranchenEinstellungen> {
  return apiClient.put<BranchenEinstellungen>('/branchen/preset', request).then((res) => res.data);
}

export function moduleFlagsSetzen(request: ModuleFlagsSetzenRequest): Promise<BranchenEinstellungen> {
  return apiClient.put<BranchenEinstellungen>('/branchen/flags', request).then((res) => res.data);
}
