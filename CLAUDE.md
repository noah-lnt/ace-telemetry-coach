# ACE Telemetry Coach — Instructions Claude

## Vue d'ensemble

Plateforme **100% locale** d'analyse télémétrie pour **Assetto Corsa Evo**.

**Stack** : Python (collector + API) · MariaDB · React + TS + shadcn (dashboard) · Ollama local (LLM)

Le user a un **RTX 5090** (32 GB VRAM) → modèles 32B en Q4 supportés.

---

## Architecture (qui tourne où)

| Composant | Emplacement | Raison |
|---|---|---|
| `apps/collector/` (Python) | **Natif Windows** | Lit la shared memory Win32 d'ACE — Docker impossible |
| `apps/api/` (FastAPI) | **Natif Windows** | Doit pouvoir spawn/kill le collector |
| Ollama (LLM) | **Natif Windows** | Accès CUDA direct au GPU |
| MariaDB | **Docker** | Stockage isolé |
| Dashboard (nginx) | **Docker** ou `npm run dev` | Pur statique |

**Réseau** : Tout sur `localhost`. La dashboard appelle l'API directement (proxy Vite en dev, CORS en prod).

---

## Layout du repo

```
ace-telemetry-coach/
├── .env.example                Toutes les variables d'env
├── docker-compose.yml          MariaDB + Adminer + dashboard (profil "prod")
├── infra/mariadb/init.sql      Schéma BDD (créé automatiquement au 1er run)
│
├── apps/
│   ├── collector/              Python · shared memory ACE → MariaDB
│   │   └── src/ace_collector/
│   │       ├── shared_memory.py    ctypes structs (Physics, Graphics, Static)
│   │       ├── db.py               SQLAlchemy core, bulk inserts
│   │       ├── collector.py        boucle principale, state machine session/lap
│   │       ├── status.py           écriture atomique du status JSON
│   │       ├── config.py           lecture .env
│   │       └── __main__.py
│   │
│   ├── api/                    FastAPI
│   │   └── src/ace_api/
│   │       ├── routes/
│   │       │   ├── health.py       /health
│   │       │   ├── sessions.py     /sessions[/{id}/laps]
│   │       │   ├── laps.py         /laps/{id}[/samples|corners|summary]
│   │       │   ├── collector.py    /collector/start|stop|restart|status|logs
│   │       │   ├── ai.py           /ai/status, /ai/laps/{id}/analyze|chat
│   │       │   └── settings.py     /settings[/{key}]
│   │       ├── services/
│   │       │   ├── corner_detection.py  algo de détection de virages
│   │       │   ├── lap_summary.py       construit la JSON consommée par le LLM
│   │       │   ├── ollama.py            client HTTP pour Ollama
│   │       │   ├── process_manager.py   spawn/kill collector (psutil + Popen)
│   │       │   └── settings_store.py    key/value DB-backed
│   │       ├── schemas.py          Pydantic — wire format
│   │       ├── db.py               session SQLAlchemy
│   │       └── config.py           pydantic-settings
│   │
│   └── dashboard/              Vite + React 19 + TS + Tailwind v4 + shadcn
│       └── src/
│           ├── routes/             TanStack Router file-based
│           │   ├── __root.tsx          layout (Sidebar + Header)
│           │   ├── index.tsx           redirect → /live
│           │   ├── live.tsx            contrôle collector + AI status
│           │   ├── sessions.index.tsx  liste
│           │   ├── sessions.$sessionId.tsx
│           │   ├── laps.$lapId.tsx     analyse complète + chat IA
│           │   └── settings.tsx
│           ├── components/
│           │   ├── ui/                 primitives shadcn-style
│           │   ├── charts/             InputsTrace, GForceTrace, TemperatureTrace, CircuitMap
│           │   ├── sidebar.tsx
│           │   ├── header.tsx
│           │   ├── collector-control.tsx
│           │   ├── ai-status-card.tsx
│           │   ├── ai-chat.tsx
│           │   ├── corner-card.tsx
│           │   ├── kpi-row.tsx
│           │   └── collector-logs.tsx
│           ├── hooks/use-collector-status.ts   polled status (1.5s)
│           ├── lib/
│           │   ├── api.ts              fetch client typé
│           │   ├── types.ts            types synchronisés avec schemas.py
│           │   ├── format.ts           formatLapTime, formatDate
│           │   └── utils.ts            cn() helper
│           └── styles/globals.css      Tailwind v4 + design tokens
│
├── archive/                    Anciens fichiers (avant refonte)
└── logs/                       collector.log, collector.status.json, collector.pid
```

---

## Conventions clés

### Synchronisation API ↔ Dashboard
- Wire types : `apps/api/.../schemas.py` (Pydantic) ↔ `apps/dashboard/src/lib/types.ts`.
- Si on touche l'un, on touche l'autre.

### Détection de virages
- Apex = minimum local de vitesse sur fenêtre ±5 samples, vitesse < seuil (par défaut 160 km/h).
- Brake start = on remonte tant que `brake > 0.05`.
- Exit = on avance jusqu'à 5 samples consécutifs à throttle > 85%.
- Seuil de vitesse modifiable dans **Réglages**.

### Spawn du collector
- L'API utilise `psutil` + `subprocess.Popen` avec `DETACHED_PROCESS` (Windows) pour survivre à un redémarrage de l'API.
- PID stocké dans `logs/collector.pid`.
- Status temps réel via `logs/collector.status.json` (écrit atomiquement à chaque tick).

### Modèle LLM par défaut
- `qwen3:32b` (~20 GB VRAM en Q4) — modifiable dans **Réglages**.
- System prompt par défaut : coach pro, FR, ton ingénieur de course.
- Les analyses sont **mises en cache** par `(lap_id, model)` dans la table `ai_analyses`. Forcer le refresh avec le bouton 🔄.

### Tailwind v4
- Variables dans `globals.css` via `@theme {}`.
- Palette racing : `--color-accent: #e8ff3a` (jaune racing), `--color-bg: #0a0a0f`, etc.
- Pas de `tailwind.config.ts`.

---

## Commandes habituelles

```bash
# Démarrer l'infra
docker compose up -d mariadb adminer

# Backend (Windows natif)
cd apps/api && uv run ace-api

# Frontend (dev)
cd apps/dashboard && npm run dev

# Le collector se démarre DEPUIS la dashboard (onglet Live)
```

---

## Pièges à éviter

- **Ne JAMAIS conteneuriser le collector** : la shared memory ACE est Win32-only, inaccessible depuis Docker.
- **Ne pas appeler l'API Anthropic** : tout passe par Ollama local. C'est volontaire (privacy, coût zéro, GPU dispo).
- **Lap detection** : `gfx.completedLaps` s'incrémente APRÈS le passage de la ligne. Le temps du tour fraîchement complété est dans `gfx.iLastTime`.
- **`normalizedCarPosition` wrap** : peut lire 0.99x juste avant l'incrément du compteur de tours — le `_finalize_current_lap` doit être appelé sur l'incrément, pas sur la position.
- **Status check `gfx.status == 2`** : seul l'état LIVE (2) doit déclencher l'enregistrement. REPLAY/PAUSE/OFF → skip.
- **Caractère terminator** : les `ctypes.c_wchar * 33` peuvent contenir des \\0 — toujours `.strip()` avant d'écrire en DB.

---

## Langue & style

- Code, identifiants, commits, commentaires → **anglais**
- UI labels (badges, titres, KPIs), réponses IA, system prompt → **français**
- Python : type hints, ruff configuré, `uv` pour les venvs
- TS : strict, `noUncheckedIndexedAccess`, alias `@/` → `src/`

---

## Tâches courantes pour l'assistant

| Demande | Démarche |
|---|---|
| Ajouter un champ de télémétrie | (1) Migration SQL dans `init.sql` + ALTER (2) Schéma Pydantic (3) Type TS (4) `_sample_row()` collector (5) Affichage |
| Nouveau endpoint | Route dans `apps/api/src/ace_api/routes/`, schéma Pydantic, méthode dans `lib/api.ts` |
| Nouveau type de chart | `apps/dashboard/src/components/charts/`, importer dans la route concernée |
| Changer la détection de virages | `apps/api/src/ace_api/services/corner_detection.py` |
| Modifier le system prompt par défaut | `infra/mariadb/init.sql` (pour les nouvelles installs) ET la dashboard pour l'existant |
