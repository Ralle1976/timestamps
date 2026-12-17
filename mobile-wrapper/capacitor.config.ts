import type { CapacitorConfig } from '@capacitor/cli';

const rawServerUrl = process.env.CAPACITOR_SERVER_URL?.trim();
const isLocalDev = Boolean(
  rawServerUrl &&
    (rawServerUrl.startsWith('http://localhost') || rawServerUrl.startsWith('http://127.0.0.1'))
);

const serverUrl = rawServerUrl || 'https://zeit.example.com';

let allowedHost = 'zeit.example.com';
try {
  allowedHost = new URL(serverUrl).hostname;
} catch {
  // Fallback stays on placeholder hostname if CAPACITOR_SERVER_URL is malformed
}

const config: CapacitorConfig = {
  appId: process.env.CAPACITOR_APP_ID?.trim() || 'com.example.timestamps',
  appName: process.env.CAPACITOR_APP_NAME?.trim() || 'TimeStamps',
  webDir: 'www',
  server: {
    url: serverUrl,
    cleartext: isLocalDev,
    androidScheme: 'https',
    errorPath: 'offline.html',
    allowNavigation: [allowedHost],
  },
  plugins: {
    SplashScreen: {
      launchAutoHide: true,
      androidScaleType: 'CENTER_CROP',
    },
  },
  ios: {
    contentInset: 'automatic',
    limitsNavigationsToAppBoundDomains: true,
  },
  android: {
    allowMixedContent: false,
    captureInput: true,
  },
};

export default config;
