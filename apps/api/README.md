# ACE API

FastAPI backend for ACE Telemetry Coach. Runs natively on Windows next to the collector.

## What it does

- Serves the dashboard with telemetry data (sessions, laps, samples, corner detection).
- Spawns/kills the collector subprocess (`POST /collector/start|stop|restart`).
- Reads `logs/collector.status.json` to surface live collector state.
- Proxies the local Ollama server for AI coaching (analyze + chat), with response caching.
- Manages app settings (model choice, system prompt, thresholds).

## Install (Windows, with `uv`)

```powershell
cd apps\api
uv venv
uv pip install -e .
```

## Run

```powershell
uv run ace-api
# or
python -m ace_api
```

The API listens on `http://localhost:8000`. OpenAPI docs at `http://localhost:8000/docs`.

## Key endpoints

| Verb | Path                                  | Purpose                                       |
|------|---------------------------------------|-----------------------------------------------|
| GET  | `/health`                             | DB + Ollama + collector status                |
| GET  | `/sessions`                           | List sessions                                 |
| GET  | `/sessions/{id}/laps`                 | Laps in a session                             |
| GET  | `/laps/{id}`                          | Lap detail                                    |
| GET  | `/laps/{id}/samples?downsample=2`     | Telemetry samples (downsampled at DB level)   |
| GET  | `/laps/{id}/corners`                  | Detected corners                              |
| GET  | `/laps/{id}/summary`                  | Compact summary used as LLM input             |
| POST | `/collector/start`                    | Start the collector subprocess                |
| POST | `/collector/stop`                     | Stop the collector                            |
| GET  | `/collector/status`                   | Live status (PID, ACE state, current lap)     |
| GET  | `/collector/logs?lines=200`           | Tail collector log                            |
| GET  | `/ai/status`                          | Ollama health + installed models              |
| POST | `/ai/laps/{id}/analyze`               | Generate (or fetch cached) coaching analysis  |
| POST | `/ai/laps/{id}/chat`                  | Chat about a specific lap                     |
| GET  | `/settings`                           | All key/value app settings                    |
| PUT  | `/settings/{key}`                     | Update a setting                              |
