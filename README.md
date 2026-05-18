# ACE Telemetry Coach

Plateforme **100% locale** d'analyse télémétrie pour **Assetto Corsa Evo**, avec coaching par IA via un LLM tournant en local sur ta machine (Ollama + GPU NVIDIA).

> Pas de cloud, pas d'API tierce, tes données restent chez toi.

---

## Architecture

```
┌─────────────────────────── PC Windows (où tourne ACE) ────────────────────────┐
│                                                                               │
│  PROCESSUS NATIFS                                                             │
│  ┌────────────────────┐  ┌────────────────────┐  ┌────────────────────┐       │
│  │ apps/collector     │  │ apps/api           │  │ Ollama             │       │
│  │ Python · 25 Hz     │  │ FastAPI · 8000     │  │ qwen3 · 11434      │       │
│  │ shared memory ACE  │  │ spawn collector    │  │ CUDA direct (5090) │       │
│  └─────────┬──────────┘  └────────┬───────────┘  └─────────▲──────────┘       │
│            │ INSERT               │ SELECT                 │ /api/chat        │
│            ▼                      ▼                        │                  │
│  ┌─────────────────────────────────────────────────────────┴──────────┐       │
│  │  DOCKER DESKTOP                                                    │       │
│  │  ┌────────────┐  ┌─────────────┐  ┌──────────────────────────────┐ │       │
│  │  │ MariaDB    │  │ Adminer     │  │ apps/dashboard (nginx)       │ │       │
│  │  │ 3306       │  │ 8080        │  │ React + shadcn — 5173        │ │       │
│  │  └────────────┘  └─────────────┘  └──────────────────────────────┘ │       │
│  └────────────────────────────────────────────────────────────────────┘       │
└───────────────────────────────────────────────────────────────────────────────┘
```

**Pourquoi cette répartition** :

| Composant | Où | Pourquoi |
|---|---|---|
| Collector | Natif Windows | Lit la shared memory Win32 d'ACE — impossible depuis un container |
| API | Natif Windows | Doit pouvoir spawn/kill le collector (host process) |
| Ollama | Natif Windows | Accès direct CUDA au RTX 5090, pas de tunneling GPU |
| MariaDB | Docker | Stockage isolé, sauvegardes faciles, pas d'install Windows |
| Dashboard | Docker (ou `npm run dev`) | Pur statique, déployable où on veut |

---

## Prérequis

| Logiciel | Version | Note |
|---|---|---|
| **Windows 10/11** | — | Le collector et l'API doivent tourner sous Windows |
| **Assetto Corsa Evo** | — | Doit être installé et lancé pour collecter |
| **Docker Desktop** | ≥ 4.30 | Pour MariaDB + Adminer + dashboard |
| **Python** | ≥ 3.11 | Recommandé : installer [`uv`](https://docs.astral.sh/uv/) |
| **Node.js** | ≥ 20 | Pour développer/build la dashboard |
| **Ollama** | dernière | [ollama.com/download/windows](https://ollama.com/download/windows) |
| **NVIDIA GPU** | RTX 30/40/50 série | Driver à jour. Le RTX 5090 (32 GB) permet de faire tourner du 32B en Q4 |

---

## Installation pas à pas

### 1. Cloner et configurer l'environnement

```bash
git clone <ce-repo>
cd ace-telemetry-coach
copy .env.example .env       # Windows
# (ou `cp .env.example .env` sur macOS/Linux)
```

Édite `.env` :
- Change `DB_PASSWORD` et `DB_ROOT_PASSWORD`.
- Laisse le reste tel quel (les valeurs par défaut marchent pour une install locale).

### 2. Démarrer la base MariaDB

```bash
docker compose up -d mariadb adminer
```

Vérifications :
- MariaDB sur `localhost:3306`.
- Adminer sur [http://localhost:8080](http://localhost:8080) (serveur : `mariadb`, user : `ace`, db : `ace_telemetry`).
- Le schéma est créé automatiquement par `infra/mariadb/init.sql`.

### 3. Installer Ollama et télécharger un modèle

```powershell
# Après avoir installé Ollama
ollama pull qwen3:32b           # Recommandé sur RTX 5090 — ~20 GB VRAM en Q4
# Alternatives :
# ollama pull mistral-small:24b  # Plus rapide, ~14 GB VRAM
# ollama pull qwen2.5:32b         # Si qwen3 n'est pas dispo
```

Test :
```powershell
ollama run qwen3:32b "Tu es prêt ?"
```

### 4. Installer et démarrer le collector

```powershell
cd apps\collector
uv venv
uv pip install -e .
```

Le collector sera **lancé depuis la dashboard**, pas la peine de le démarrer manuellement.

### 5. Installer et démarrer l'API

```powershell
cd ..\api
uv venv
uv pip install -e .
uv run ace-api
# → http://localhost:8000 (docs : http://localhost:8000/docs)
```

> Laisse ce terminal ouvert.

### 6. Démarrer la dashboard

**Mode dev (recommandé pendant qu'on développe)** :

```powershell
cd ..\dashboard
npm install
npm run dev
# → http://localhost:5173
```

**Mode prod (Docker)** :

```bash
docker compose --profile prod up -d dashboard
# → http://localhost:5173 (servie par nginx)
```

### 7. Lance ACE et démarre une session

1. Lance Assetto Corsa Evo.
2. Charge une session libre / hot lap / course.
3. Ouvre la dashboard → onglet **Live** → bouton **Démarrer** dans la carte Collector.
4. Roule.
5. Une fois tes tours en boîte → onglet **Sessions** → ouvre un tour → bouton **Analyser** dans le panneau Coach IA.

---

## Structure

```
ace-telemetry-coach/
├── .env.example              ← copier en .env et remplir
├── docker-compose.yml        ← MariaDB, Adminer, dashboard (prod)
├── infra/mariadb/init.sql    ← schéma initial DB
│
├── apps/
│   ├── collector/            ← Python · shared memory → MariaDB
│   ├── api/                  ← FastAPI · contrôle, télémétrie, IA
│   └── dashboard/            ← Vite + React + shadcn
│
├── archive/                  ← anciens fichiers conservés pour référence
└── logs/                     ← logs collector + status JSON
```

---

## Commandes utiles

```bash
# Lifecycle des services Docker
docker compose up -d                      # MariaDB + Adminer
docker compose --profile prod up -d       # + dashboard
docker compose down                       # arrêt
docker compose down -v                    # ⚠ supprime la BDD

# Sauvegarder la BDD
docker exec ace-mariadb sh -c 'mariadb-dump -uroot -p"$MARIADB_ROOT_PASSWORD" ace_telemetry' > backup.sql

# Restaurer
docker exec -i ace-mariadb sh -c 'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD" ace_telemetry' < backup.sql

# Logs en temps réel
docker compose logs -f mariadb

# Voir ce qui tourne côté collector
type logs\collector.log              # Windows
tail -f logs/collector.log           # macOS/Linux
```

---

## Choix du modèle LLM

Pour un RTX 5090 (32 GB VRAM) :

| Modèle | VRAM Q4 | Vitesse | Points forts | Commande |
|---|---|---|---|---|
| **qwen3:32b** | ~20 GB | Moyen | Raisonnement, FR excellent | `ollama pull qwen3:32b` |
| **mistral-small:24b** | ~14 GB | Rapide | FR natif, top sur instructions | `ollama pull mistral-small:24b` |
| **qwen2.5:32b** | ~20 GB | Moyen | Fallback si qwen3 absent | `ollama pull qwen2.5:32b` |
| **llama3.3:70b-q3_K_M** | ~30 GB | Lent | Capacité brute, moins bon FR | `ollama pull llama3.3:70b-q3_K_M` |

Le modèle se change à chaud dans **Réglages** depuis la dashboard.

---

## Roadmap

- [x] Collecte télémétrie → MariaDB
- [x] API REST complète (sessions, laps, samples, corners)
- [x] Détection automatique des virages
- [x] Coaching IA via Ollama (analyse + chat, mise en cache)
- [x] Dashboard : Live, Sessions, Lap detail, Réglages
- [x] Carte du circuit colorée par vitesse
- [ ] WebSocket pour le live streaming pendant la session
- [ ] Comparaison multi-tours (delta time par track position)
- [ ] Export PDF d'une analyse
- [ ] Audio coaching TTS pendant la session

---

## Troubleshooting

| Symptôme | Cause probable | Fix |
|---|---|---|
| Collector → "Could not open ACE shared memory" | ACE pas lancé / pas en session | Démarre ACE et entre en session (pas le menu) |
| Collector → "DB unreachable" | MariaDB pas démarrée | `docker compose up -d mariadb` |
| AI status → "DOWN" | Ollama pas lancé | Vérifie l'icône Ollama dans la barre des tâches |
| AI status → "model not found" | Modèle pas installé | `ollama pull <nom>` |
| Dashboard ne se charge pas | API down ou mauvais `VITE_API_BASE` | Vérifie `http://localhost:8000/docs` |
| Erreur "fk_telemetry_lap" | Schéma corrompu | `docker compose down -v` puis `up -d` |

---

## Licence

MIT.
