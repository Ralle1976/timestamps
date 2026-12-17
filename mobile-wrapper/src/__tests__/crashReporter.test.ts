import { describe, expect, it, vi } from 'vitest';
import {
  bootstrapMobileWrapper,
  CrashReporter,
  redactSensitiveText,
  requestForegroundCheckInPosition,
  SecureTokenStore,
  unlockWithBiometrics,
  type CapacitorRuntime,
  type CrashQueueStorage,
  type FetchLike,
} from '../index';

function createMemoryStorage(): CrashQueueStorage {
  const map = new Map<string, string>();
  return {
    getItem: (key) => map.get(key) ?? null,
    setItem: (key, value) => map.set(key, value),
    removeItem: (key) => map.delete(key),
  };
}

function createFakeEventTarget() {
  const listeners = new Map<string, Set<(event: unknown) => void>>();
  return {
    addEventListener(type: string, fn: (event: unknown) => void) {
      let set = listeners.get(type);
      if (!set) {
        set = new Set();
        listeners.set(type, set);
      }
      set.add(fn);
    },
    removeEventListener(type: string, fn: (event: unknown) => void) {
      listeners.get(type)?.delete(fn);
    },
    emit(type: string, event: unknown) {
      for (const fn of listeners.get(type) ?? []) {
        fn(event);
      }
    },
  };
}

describe('redactSensitiveText', () => {
  it('redacts bearer tokens, JWTs, passwords, emails and local paths', () => {
    const fakeJwt = ['eyJ' + 'hbGciOiJIUzI1NiJ9', 'eyJ' + 'zdWIiOiIxMjMifQ', 'sig987654'].join('.');
    const winPath = 'C:\\' + 'Users' + '\\worker\\dev\\secret.ts';
    const raw = `Authorization Bearer superSecretToken123 jwt=${fakeJwt} password=MyPass99 email=anna@example.com path=${winPath}`;

    const cleaned = redactSensitiveText(raw)!;
    expect(cleaned).not.toContain('superSecretToken123');
    expect(cleaned).not.toContain(fakeJwt);
    expect(cleaned).not.toContain('MyPass99');
    expect(cleaned).not.toContain('anna@example.com');
    expect(cleaned).not.toContain(winPath);
    expect(cleaned).toContain('[REDACTED_JWT]');
    expect(cleaned).toContain('[REDACTED_EMAIL]');
    expect(cleaned).toContain('[REDACTED_PATH]');
  });
});

describe('CrashReporter', () => {
  it('buffers errors offline and flushes in batches when connection returns', async () => {
    const storage = createMemoryStorage();
    let online = false;
    const sentBatches: Array<{ body: string }> = [];

    const fetchImpl: FetchLike = async (_url, init) => {
      sentBatches.push({ body: init.body });
      return { ok: true, status: 202 };
    };

    const reporter = new CrashReporter({
      storage,
      fetchImpl,
      maxBatchSize: 2,
      getRoute: () => '/stempel?token=leak123#anchor',
      getDeviceInfo: () => ({
        platform: 'android',
        app_version: '1.4.0',
        is_online: online,
        network_type: online ? 'wifi' : 'none',
      }),
    });

    reporter.addBreadcrumb('navigation', 'Opened /stempel?access_token=abc999');
    reporter.captureError(new Error('Sync failed with Bearer tok123456'), {
      source: 'network',
      component: 'SyncQueue',
    });
    reporter.captureError('Second error max@example.com', { source: 'manual' });
    reporter.captureError('Third error', { source: 'manual' });

    expect(reporter.getQueuedEvents()).toHaveLength(3);
    const offlineFlush = await reporter.flush();
    expect(offlineFlush.skippedOffline).toBe(true);
    expect(offlineFlush.sent).toBe(0);
    expect(offlineFlush.remaining).toBe(3);
    expect(sentBatches).toHaveLength(0);

    online = true;
    const onlineFlush = await reporter.flush();
    expect(onlineFlush.sent).toBe(3);
    expect(onlineFlush.remaining).toBe(0);
    expect(sentBatches).toHaveLength(2);

    const firstPayload = JSON.parse(sentBatches[0]!.body);
    expect(firstPayload.device.platform).toBe('android');
    expect(firstPayload.events).toHaveLength(2);
    expect(firstPayload.events[0].route).toBe('/stempel');
    expect(firstPayload.events[0].message).not.toContain('tok123456');
    expect(firstPayload.events[0].breadcrumbs[0].message).not.toContain('abc999');
  });

  it('retains queue on HTTP error and caps queue at maxQueueSize', async () => {
    const storage = createMemoryStorage();
    const fetchImpl: FetchLike = async () => ({ ok: false, status: 503 });

    const reporter = new CrashReporter({
      storage,
      fetchImpl,
      maxQueueSize: 3,
      getDeviceInfo: () => ({ platform: 'ios', is_online: true }),
    });

    for (let i = 1; i <= 5; i++) {
      reporter.captureError(`Failure ${i}`);
    }

    const queued = reporter.getQueuedEvents();
    expect(queued.map((e) => e.message)).toEqual(['Failure 3', 'Failure 4', 'Failure 5']);

    const res = await reporter.flush();
    expect(res.sent).toBe(0);
    expect(res.remaining).toBe(3);
  });

  it('hooks window error, unhandledrejection and online events', async () => {
    const storage = createMemoryStorage();
    const target = createFakeEventTarget();
    const fetchImpl = vi.fn<FetchLike>(async () => ({ ok: true, status: 202 }));

    const reporter = new CrashReporter({
      storage,
      fetchImpl,
      getDeviceInfo: () => ({ platform: 'web', is_online: true }),
    });

    const detach = reporter.installGlobalHandlers(target);
    target.emit('error', { error: new TypeError('Boom') });
    target.emit('unhandledrejection', { reason: 'Rejected promise' });
    await new Promise((r) => setTimeout(r, 10));

    expect(fetchImpl).toHaveBeenCalled();
    expect(reporter.getQueuedEvents()).toHaveLength(0);
    detach();
  });
});

describe('nativeBridge & bootstrapMobileWrapper', () => {
  it('supports biometric lock, Keychain/Keystore storage, foreground GPS and network flush', async () => {
    const secureMap = new Map<string, string>();
    let networkCb: ((s: { connected: boolean; connectionType: string }) => void) | undefined;
    const authenticate = vi.fn(async () => undefined);

    const runtime: CapacitorRuntime = {
      getPlatform: () => 'ios',
      isNativePlatform: () => true,
      Plugins: {
        App: {
          getInfo: async () => ({
            name: 'TimeStamps',
            id: 'com.example.timestamps',
            version: '1.4.0',
            build: '140',
          }),
        },
        Network: {
          getStatus: async () => ({ connected: true, connectionType: 'wifi' }),
          addListener: async (_evt, cb) => {
            networkCb = cb;
            return { remove: async () => undefined };
          },
        },
        BiometricAuth: {
          checkBiometry: async () => ({ isAvailable: true, biometryType: 'faceId' }),
          authenticate,
        },
        SecureStoragePlugin: {
          set: async ({ key, value }) => {
            secureMap.set(key, value);
            return { value: true };
          },
          get: async ({ key }) => ({ value: secureMap.get(key) ?? '' }),
          remove: async ({ key }) => {
            secureMap.delete(key);
            return { value: true };
          },
        },
        Geolocation: {
          checkPermissions: async () => ({ location: 'granted' }),
          requestPermissions: async () => ({ location: 'granted' }),
          getCurrentPosition: async () => ({
            coords: { latitude: 52.52, longitude: 13.405, accuracy: 8 },
            timestamp: Date.now(),
          }),
        },
      },
    };

    const storage = createMemoryStorage();
    const fetchImpl = vi.fn<FetchLike>(async () => ({ ok: true, status: 202 }));

    const handle = await bootstrapMobileWrapper({
      runtime,
      crashReporterOptions: { storage, fetchImpl },
    });

    const bio = await unlockWithBiometrics('Entsperren', runtime);
    expect(bio).toEqual({ unlocked: true, mode: 'biometric' });
    expect(authenticate).toHaveBeenCalledTimes(1);

    const store = new SecureTokenStore(runtime);
    expect(store.isNativeVaultAvailable()).toBe(true);
    await store.saveRefreshToken('rt-12345');
    expect(await store.readRefreshToken()).toBe('rt-12345');
    await store.clearRefreshToken();
    expect(await store.readRefreshToken()).toBeNull();

    const pos = await requestForegroundCheckInPosition(runtime);
    expect(pos).toEqual({ latitude: 52.52, longitude: 13.405, accuracy: 8 });

    handle.crashReporter.captureError(new Error('Native bridge warning'), {
      source: 'native_bridge',
    });
    networkCb?.({ connected: true, connectionType: 'cellular' });
    await new Promise((r) => setTimeout(r, 10));
    expect(fetchImpl).toHaveBeenCalled();

    await handle.dispose();
  });
});
