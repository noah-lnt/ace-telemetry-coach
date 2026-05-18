# ACE Dashboard

Vite + React 19 + TypeScript + Tailwind v4 + shadcn-style primitives + TanStack Router/Query + Recharts.

## Dev

```bash
cd apps/dashboard
npm install
npm run dev      # http://localhost:5173
```

The dev server proxies `/api/*` → `http://localhost:8000`. Make sure the FastAPI backend is running.

## Build

```bash
npm run build
npm run preview  # serve the built bundle locally
```

## Docker (production)

```bash
# From the project root
docker compose --profile prod up -d dashboard
# → served on http://localhost:5173
```

Override the API base URL at build time:

```bash
docker build --build-arg VITE_API_BASE=http://192.168.1.42:8000 -t ace-dashboard .
```

## Routes

| Path                    | Page                                                 |
|-------------------------|------------------------------------------------------|
| `/`                     | Redirect → `/live`                                   |
| `/live`                 | Collector control, AI status, current session        |
| `/sessions`             | Sessions list                                        |
| `/sessions/$sessionId`  | Laps in a session                                    |
| `/laps/$lapId`          | Lap analysis: charts, corners, AI coach chat         |
| `/settings`             | App settings (model, prompt, thresholds)             |
