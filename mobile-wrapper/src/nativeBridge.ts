import type { ClientDeviceInfo, ClientErrorPlatform } from './crashReporter';

export interface BiometricAuthPlugin {
  checkBiometry(): Promise<{ isAvailable: boolean; biometryType?: string; reason?: string }>;
  authenticate(options: {
    reason: string;
    allowDeviceCredential?: boolean;
  }): Promise<void>;
}

export interface SecureStoragePlugin {
  get(options: { key: string }): Promise<{ value: string }>;
  set(options: { key: string; value: string }): Promise<{ value: boolean }>;
  remove(options: { key: string }): Promise<{ value: boolean }>;
}

export interface NetworkPlugin {
  getStatus(): Promise<{ connected: boolean; connectionType: string }>;
  addListener?(
    eventName: 'networkStatusChange',
    listenerFunc: (status: { connected: boolean; connectionType: string }) => void
  ): Promise<{ remove: () => Promise<void> }>;
}

export interface AppPlugin {
  getInfo(): Promise<{ name: string; id: string; version: string; build: string }>;
  addListener?(
    eventName: 'appStateChange',
    listenerFunc: (state: { isActive: boolean }) => void
  ): Promise<{ remove: () => Promise<void> }>;
}

export interface GeolocationPlugin {
  checkPermissions(): Promise<{ location: string; coarseLocation?: string }>;
  requestPermissions(options?: {
    permissions?: Array<'location' | 'coarseLocation'>;
  }): Promise<{ location: string }>;
  getCurrentPosition(options?: {
    enableHighAccuracy?: boolean;
    timeout?: number;
    maximumAge?: number;
  }): Promise<{
    coords: { latitude: number; longitude: number; accuracy: number };
    timestamp: number;
  }>;
}

export interface CameraPlugin {
  checkPermissions(): Promise<{ camera: string; photos?: string }>;
  requestPermissions(options?: {
    permissions?: Array<'camera' | 'photos'>;
  }): Promise<{ camera: string }>;
}

export interface CapacitorRuntime {
  getPlatform?: () => string;
  isNativePlatform?: () => boolean;
  Plugins?: {
    App?: AppPlugin;
    Network?: NetworkPlugin;
    BiometricAuth?: BiometricAuthPlugin;
    SecureStoragePlugin?: SecureStoragePlugin;
    Geolocation?: GeolocationPlugin;
    Camera?: CameraPlugin;
  };
}

const TOKEN_STORAGE_KEY = 'timestamps_refresh_token_v1';

export function getCapacitorRuntime(): CapacitorRuntime | undefined {
  return (globalThis as { Capacitor?: CapacitorRuntime }).Capacitor;
}

export function normalizePlatform(raw?: string): ClientErrorPlatform {
  if (raw === 'ios' || raw === 'android') {
    return raw;
  }
  return 'web';
}

export async function collectAnonymizedDeviceInfo(
  runtime: CapacitorRuntime | undefined = getCapacitorRuntime()
): Promise<ClientDeviceInfo> {
  const platform = normalizePlatform(runtime?.getPlatform?.());
  const info: ClientDeviceInfo = {
    platform,
    locale: typeof globalThis.navigator !== 'undefined' ? globalThis.navigator.language : undefined,
    is_online: typeof globalThis.navigator !== 'undefined' ? globalThis.navigator.onLine : undefined,
  };

  try {
    const appInfo = await runtime?.Plugins?.App?.getInfo();
    if (appInfo) {
      info.app_version = appInfo.version;
      info.build_number = appInfo.build;
    }
  } catch {
    // App info unavailable in plain web runtime
  }

  try {
    const net = await runtime?.Plugins?.Network?.getStatus();
    if (net) {
      info.is_online = net.connected;
      info.network_type = net.connectionType;
    }
  } catch {
    // Network plugin unavailable
  }

  return info;
}

export async function unlockWithBiometrics(
  reason = 'Sitzung für TimeStamps entsperren',
  runtime: CapacitorRuntime | undefined = getCapacitorRuntime()
): Promise<{ unlocked: boolean; mode: 'biometric' | 'unavailable' | 'denied' }> {
  const plugin = runtime?.Plugins?.BiometricAuth;
  if (!plugin) {
    return { unlocked: false, mode: 'unavailable' };
  }

  try {
    const check = await plugin.checkBiometry();
    if (!check.isAvailable) {
      return { unlocked: false, mode: 'unavailable' };
    }
    await plugin.authenticate({ reason, allowDeviceCredential: true });
    return { unlocked: true, mode: 'biometric' };
  } catch {
    return { unlocked: false, mode: 'denied' };
  }
}

export class SecureTokenStore {
  constructor(
    private readonly runtime: CapacitorRuntime | undefined = getCapacitorRuntime(),
    private readonly key: string = TOKEN_STORAGE_KEY
  ) {}

  isNativeVaultAvailable(): boolean {
    return Boolean(this.runtime?.Plugins?.SecureStoragePlugin);
  }

  async saveRefreshToken(token: string): Promise<boolean> {
    const plugin = this.runtime?.Plugins?.SecureStoragePlugin;
    if (!plugin) {
      return false;
    }
    const result = await plugin.set({ key: this.key, value: token });
    return result.value;
  }

  async readRefreshToken(): Promise<string | null> {
    const plugin = this.runtime?.Plugins?.SecureStoragePlugin;
    if (!plugin) {
      return null;
    }
    try {
      const result = await plugin.get({ key: this.key });
      return result.value || null;
    } catch {
      return null;
    }
  }

  async clearRefreshToken(): Promise<void> {
    const plugin = this.runtime?.Plugins?.SecureStoragePlugin;
    if (!plugin) {
      return;
    }
    try {
      await plugin.remove({ key: this.key });
    } catch {
      // Ignore missing key on logout
    }
  }
}

/**
 * Foreground-only GPS reading triggered exclusively by explicit user action
 * (e.g. site check-in). Never runs background location tracking (BetrVG / DSGVO).
 */
export async function requestForegroundCheckInPosition(
  runtime: CapacitorRuntime | undefined = getCapacitorRuntime()
): Promise<{ latitude: number; longitude: number; accuracy: number } | null> {
  const geo = runtime?.Plugins?.Geolocation;
  if (!geo) {
    return null;
  }

  const current = await geo.checkPermissions();
  if (current.location !== 'granted' && current.coarseLocation !== 'granted') {
    const requested = await geo.requestPermissions({ permissions: ['location'] });
    if (requested.location !== 'granted') {
      return null;
    }
  }

  const pos = await geo.getCurrentPosition({
    enableHighAccuracy: true,
    timeout: 10_000,
    maximumAge: 15_000,
  });

  return {
    latitude: pos.coords.latitude,
    longitude: pos.coords.longitude,
    accuracy: pos.coords.accuracy,
  };
}

export async function ensureCameraPermission(
  runtime: CapacitorRuntime | undefined = getCapacitorRuntime()
): Promise<boolean> {
  const camera = runtime?.Plugins?.Camera;
  if (!camera) {
    return false;
  }
  const status = await camera.checkPermissions();
  if (status.camera === 'granted') {
    return true;
  }
  const next = await camera.requestPermissions({ permissions: ['camera'] });
  return next.camera === 'granted';
}
