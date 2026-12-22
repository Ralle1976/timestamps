import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import path from 'path';

/**
 * Test-Konfiguration fuer die Unit-Tests.
 *
 * Getrennt von vite.config.ts, weil der PWA-Plugin (Workbox) im Testlauf
 * nichts zu tun hat und der Build-Output nicht erzeugt werden soll.
 */
// Vitest mit fixierter Ortszeit Europe/Berlin (S-UTC #272: lokale Tagesrechnung statt UTC)
process.env.TZ = 'Europe/Berlin';

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src'),
      '@components': path.resolve(import.meta.dirname, './src/components'),
      '@hooks': path.resolve(import.meta.dirname, './src/hooks'),
      '@services': path.resolve(import.meta.dirname, './src/services'),
      '@store': path.resolve(import.meta.dirname, './src/store'),
      '@types': path.resolve(import.meta.dirname, './src/types'),
      '@utils': path.resolve(import.meta.dirname, './src/utils'),
    },
  },
  test: {
    environment: 'node',
    include: ['src/**/*.{test,spec}.{ts,tsx}'],
    passWithNoTests: false,
  },
});
