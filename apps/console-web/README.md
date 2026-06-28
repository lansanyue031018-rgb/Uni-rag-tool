# UniRAG Console Web

Vue 3 administration shell for the standalone FastAPI Console API.

## Stack

- Vue 3 + TypeScript + Vite
- Vue Router with hash history
- Pinia for local UI state
- TanStack Vue Query for server state
- Element Plus components imported on demand

The hash router and `window.uniragDesktop` runtime bridge are reserved for a
future Electron preload integration. This phase does not include Electron
main-process or packaging code.

## Local Development

Start the backend from the repository root:

```powershell
python -m uvicorn veccore.console_api.app:app --host 127.0.0.1 --port 8765
```

When the backend is launched manually from the repository root without
`VECCORE_*` path overrides, it stores development data under the source tree:

```txt
data/sqlite/rag-demo.db
data/raw-md/
```

Start the frontend in another terminal:

```powershell
cd apps/console-web
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. Vite proxies `/health` and `/api` to
`http://127.0.0.1:8765`, so the backend does not need development CORS.

## Configuration

Frontend-only Vite overrides can be placed in `apps/console-web/.env` when
needed:

```env
VITE_API_BASE_URL=
VITE_API_PROXY_TARGET=http://127.0.0.1:8765
```

- Keep `VITE_API_BASE_URL` empty for the local Vite proxy.
- Set it to an explicit origin when the frontend and API are served separately.
- A future Electron preload can inject `window.uniragDesktop.apiBaseUrl`, which
  has priority over the Vite environment value.

Packaged desktop builds and the MCP stdio server share the runtime root at
`%APPDATA%/UniRAG Local Tool`. Development launchers intentionally use the
source tree `data/` directory instead.

## Verification

```powershell
npm test
npm run build
npm run preview
```

The preview server uses the same API proxy and listens on
`http://127.0.0.1:4173`.

## LAN Demo

For temporary LAN access, explicitly override Vite's host:

```powershell
npm run dev -- --host 0.0.0.0
```

Run FastAPI with `--host 0.0.0.0` and restrict access at the host firewall.
Authentication, rate limiting, and audit logging are not part of Phase 1.5;
do not expose this mode to an untrusted network.
