# TimeStamps Frontend

Modern React + TypeScript PWA frontend for the **TimeStamps** multi-tenant time tracking, project management, GPS geofencing, shift planning, and compliance platform.

## Tech Stack

- **React 18** + **TypeScript** + **Vite**
- **React Router v7** — Client-side routing with strict Admin/Employee portal separation
- **Zustand** — State management
- **Tailwind CSS** + semantic `--zr-*` CSS design tokens (Light & Dark mode, multi-preset branding)
- **Leaflet + OpenStreetMap** — Multi-pin site geofencing, route timeline viewer, address geocoding
- **Axios** — Self-hosted REST API client with refresh-token rotation & offline outbox
- **IndexedDB + PWA** — Offline field stamping queue (FIFO replay)
- **Lucide React** & **React Hot Toast**

## Getting Started

```bash
cd zeitralle/frontend
npm ci
npm run dev
```

## Verification Commands

```bash
npx tsc --noEmit      # TypeScript check
npm run lint          # ESLint (--max-warnings 0)
npm run test:run      # Vitest unit tests
npm run build         # Production build + CSS budget check
```

For E2E tests (Playwright), see [`e2e/README.md`](e2e/README.md).
