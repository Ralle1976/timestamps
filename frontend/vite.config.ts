import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'
import { execSync } from 'child_process'
import path from 'path'

function resolveGitMeta(cmd: string, fallback: string): string {
  try {
    const out = execSync(cmd, { cwd: import.meta.dirname, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim()
    return out || fallback
  } catch {
    return fallback
  }
}

const envSha = (process.env.VITE_BUILD_SHA || '').trim()
const envDate = (process.env.VITE_BUILD_DATE || '').trim()
const envCacheDir = (process.env.VITE_CACHE_DIR || '').trim()
const resolvedSha = envSha && envSha !== 'dev' ? envSha.slice(0, 7) : resolveGitMeta('git rev-parse --short HEAD', 'lokal')
const resolvedDate = envDate && envDate !== 'unknown' ? envDate : resolveGitMeta('git show -s --format=%cs HEAD', new Date().toISOString().slice(0, 10))
const apiTarget = process.env.VITE_API_URL || 'http://localhost:8000'

// https://vitejs.dev/config/
export default defineConfig({
  ...(envCacheDir ? { cacheDir: path.resolve(import.meta.dirname, envCacheDir) } : {}),
  define: {
    'import.meta.env.VITE_BUILD_SHA': JSON.stringify(resolvedSha),
    'import.meta.env.VITE_BUILD_DATE': JSON.stringify(resolvedDate),
  },
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['favicon.ico', 'apple-touch-icon.png', 'robots.txt', 'icons/*.png'],
      manifest: {
        name: 'TimeStamps - Zeiterfassung',
        short_name: 'TimeStamps',
        description: 'Multi-Tenant Zeiterfassungssystem mit Offline-Support',
        theme_color: '#047857',
        background_color: '#F4F8F6',
        display: 'standalone',
        orientation: 'any',
        scope: '/',
        start_url: '/',
        icons: [
          {
            src: '/icons/icon-72x72.png',
            sizes: '72x72',
            type: 'image/png'
          },
          {
            src: '/icons/icon-96x96.png',
            sizes: '96x96',
            type: 'image/png'
          },
          {
            src: '/icons/icon-128x128.png',
            sizes: '128x128',
            type: 'image/png'
          },
          {
            src: '/icons/icon-144x144.png',
            sizes: '144x144',
            type: 'image/png'
          },
          {
            src: '/icons/icon-152x152.png',
            sizes: '152x152',
            type: 'image/png'
          },
          {
            src: '/icons/icon-192x192.png',
            sizes: '192x192',
            type: 'image/png'
          },
          {
            src: '/icons/icon-384x384.png',
            sizes: '384x384',
            type: 'image/png'
          },
          {
            src: '/icons/icon-512x512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'any maskable'
          }
        ]
      },
      workbox: {
        // KEIN Runtime-Cache fuer die eigene API: die Antworten enthalten
        // personenbezogene Daten (Arbeitszeiten, Antraege, Einstellungen)
        // und laegen nach dem Abmelden weiter auf dem Geraet. Der
        // Offline-Pfad laeuft ueber den Sync-Service, nicht ueber Cache.
        // Alte Caches aus vorherigen Versionen werden beim Activate
        // entfernt.
        importScripts: ['/sw-push.js'],
        globIgnores: ['videos/**'],
        cleanupOutdatedCaches: true,
        navigateFallback: null,
      }
    })
  ],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src'),
      '@components': path.resolve(import.meta.dirname, './src/components'),
      '@hooks': path.resolve(import.meta.dirname, './src/hooks'),
      '@services': path.resolve(import.meta.dirname, './src/services'),
      '@store': path.resolve(import.meta.dirname, './src/store'),
      '@types': path.resolve(import.meta.dirname, './src/types'),
      '@utils': path.resolve(import.meta.dirname, './src/utils')
    }
  },
  server: {
    port: 5173,
    host: true,
    proxy: {
      '/api': {
        target: apiTarget,
        changeOrigin: true
      },
      // /health too, as the nginx vhost and the Caddyfile pass it on: without
      // it the preview answers with the page (SPA fallback), a 200 that says
      // nothing
      '/health': {
        target: apiTarget,
        changeOrigin: true
      }
    }
  },
  build: {
    outDir: 'dist',
    // Keine Sourcemaps im Produktiv-Build: die .map-Dateien werden neben den
    // Assets ausgeliefert und enthalten den vollstaendigen Quelltext.
    sourcemap: false,
    rollupOptions: {
      output: {
        // Vite 8 bündelt mit Rolldown; dessen manualChunks erwartet eine
        // Funktion (die Objektform aus Rollup wird nicht unterstützt).
        // react-router-dom ist in v7 nur ein Re-Export von react-router -
        // beide gehören in denselben Vendor-Chunk.
        manualChunks(id: string) {
          if (/node_modules[\\/](react|react-dom|react-router|react-router-dom|scheduler)[\\/]/.test(id)) {
            return 'react-vendor';
          }
          if (/node_modules[\\/](react-hot-toast|lucide-react)[\\/]/.test(id)) {
            return 'ui';
          }
          if (/node_modules[\\/]leaflet[\\/]/.test(id)) {
            return 'map';
          }
          if (/node_modules[\\/](recharts|victory-vendor|d3-[^\\/]+)[\\/]/.test(id)) {
            return 'charts';
          }
          if (/node_modules[\\/](date-fns|axios|zustand|@radix-ui|qrcode|clsx|tailwind-merge)[\\/]/.test(id)) {
            return 'vendor';
          }
        }
      }
    }
  }
})
