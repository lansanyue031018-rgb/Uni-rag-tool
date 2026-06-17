# Vue Console Shell Design

## Scope

Phase 1.5 adds an independent browser console under `apps/console-web`.
It observes the existing FastAPI Console API without changing the RAG core,
database schema, or legacy Hermes dashboard.

## Architecture

- Vue 3 and TypeScript provide the UI and typed API contracts.
- Vite provides development and production builds.
- Vue Router uses hash history so the same build can later run from Electron
  without server-side route fallback.
- Pinia owns local UI state such as the selected module category.
- TanStack Vue Query owns server state, refresh, and error status.
- Element Plus supplies accessible administration UI primitives.
- The browser build uses `VITE_API_BASE_URL` or the Vite development proxy.
- A future Electron preload may expose `window.uniragDesktop.apiBaseUrl`.
  The renderer does not receive direct Node.js access.

## Data Flow

The dashboard requests `GET /health` and `GET /api/modules`. Health and module
queries are independent, but either request failing moves the shared console
surface into an offline state. Module category filtering is client-side because
Phase 1 currently returns only 11 records.

## Error Handling

Network, non-2xx, and malformed response failures become a visible offline
panel with the configured API endpoint and a retry action. Automatic query
retries are disabled so a disconnected local service fails fast and manual
reconnection always starts a new request. `coming_soon` modules remain visible
but disabled and display `敬请期待`.

## Verification

- Vitest covers runtime configuration, API behavior, Pinia filtering, online
  rendering, and offline rendering.
- `vue-tsc` verifies TypeScript and Vue templates.
- Vite production build verifies packaging readiness.
- Browser verification checks the running UI against the real FastAPI service.
