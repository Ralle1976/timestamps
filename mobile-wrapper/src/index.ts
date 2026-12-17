import { CrashReporter, type CrashReporterOptions } from './crashReporter';
import {
  collectAnonymizedDeviceInfo,
  getCapacitorRuntime,
  SecureTokenStore,
  unlockWithBiometrics,
  type CapacitorRuntime,
} from './nativeBridge';

export * from './crashReporter';
export * from './nativeBridge';

export interface MobileWrapperBootstrapOptions {
  ingestEndpoint?: string;
  releaseChannel?: string;
  requireBiometricOnResume?: boolean;
  runtime?: CapacitorRuntime;
  crashReporterOptions?: Omit<CrashReporterOptions, 'endpoint' | 'releaseChannel' | 'getDeviceInfo'>;
}

export interface MobileWrapperHandle {
  crashReporter: CrashReporter;
  tokenStore: SecureTokenStore;
  dispose: () => Promise<void>;
}

export async function bootstrapMobileWrapper(
  options: MobileWrapperBootstrapOptions = {}
): Promise<MobileWrapperHandle> {
  const runtime = options.runtime ?? getCapacitorRuntime();
  const crashReporter = new CrashReporter({
    ...options.crashReporterOptions,
    endpoint: options.ingestEndpoint ?? '/api/v1/client-errors',
    releaseChannel: options.releaseChannel,
    getDeviceInfo: () => collectAnonymizedDeviceInfo(runtime),
  });

  crashReporter.installGlobalHandlers();
  const tokenStore = new SecureTokenStore(runtime);

  const listeners: Array<{ remove: () => Promise<void> }> = [];

  if (runtime?.Plugins?.Network?.addListener) {
    const handle = await runtime.Plugins.Network.addListener('networkStatusChange', (status) => {
      crashReporter.addBreadcrumb(
        'network',
        `status=${status.connected ? 'online' : 'offline'} type=${status.connectionType}`
      );
      if (status.connected) {
        void crashReporter.flush();
      }
    });
    listeners.push(handle);
  }

  if (runtime?.Plugins?.App?.addListener) {
    const handle = await runtime.Plugins.App.addListener('appStateChange', (state) => {
      crashReporter.addBreadcrumb('lifecycle', state.isActive ? 'foreground' : 'background');
      if (state.isActive) {
        void crashReporter.flush();
        if (options.requireBiometricOnResume) {
          void unlockWithBiometrics('TimeStamps entsperren', runtime);
        }
      }
    });
    listeners.push(handle);
  }

  await crashReporter.flush();

  return {
    crashReporter,
    tokenStore,
    dispose: async () => {
      crashReporter.uninstallGlobalHandlers();
      for (const listener of listeners) {
        await listener.remove();
      }
    },
  };
}
