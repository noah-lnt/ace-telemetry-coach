# ACE Collector

Python package that reads Assetto Corsa Evo shared memory and writes telemetry to MariaDB.

## Why it must run natively on Windows

ACE exposes its data through Win32 named shared memory pages (`Local\acpmf_*`).
These cannot be accessed from inside a Docker container — neither from a Linux container
(no Win32 API) nor easily from a Windows container (named sections aren't shared with the host).

The collector therefore runs as a native Windows process, launched and supervised by the API.

## Install (Windows, with `uv`)

```powershell
# from the project root
cd apps\collector
uv venv
uv pip install -e .
```

> If you don't have `uv`: `pip install uv` first, or fall back to a regular venv + `pip install -e .`.

## Run

The collector is normally **started/stopped from the dashboard**. Manual run:

```powershell
# from apps\collector
uv run ace-collector
# or
python -m ace_collector
```

Make sure:
1. ACE is running and in a session (not main menu).
2. MariaDB is up (`docker compose up -d mariadb` from the project root).
3. `.env` is filled in at the project root.

## What it writes

- Inserts one row in `sessions` at startup.
- Inserts one row in `laps` per detected lap.
- Inserts ~25 rows/sec in `telemetry`.
- Updates `logs/collector.status.json` every tick — read by the API for live status.
