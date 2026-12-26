# OSAI Mission Control & Network Topology Dashboard

Implementation of [DESIGN.md](DESIGN.md): a Dockerized human-in-the-loop operational console and interactive topology visualizer for OffSec OSAI challenge labs and the 24-hour exam.

## Architecture

- **`collector/kali-collector.py`**: Zero-dependency Python 3 stdlib daemon that runs inside Kali against the VMware shared folder (`/mnt/hgfs/<share>`). Handles startup Pre-Flight verification (`preflight.json`), live OS network telemetry (`kali-net.json`), agent log adapters (`opencode`, `mistral-vibe`, `generic` -> `agent-events.jsonl`), and guarded `.dashboard/inbox/nudges.jsonl` -> `tmux` delivery (`nudge-acks.jsonl`).
- **`backend/`**: FastAPI + WebSocket server with HGFS/NTFS-safe `1.5s` stat-based polling, tolerant `targets.txt` + `activity-log-*.md` + `working-report-*.md` parsers, `report-agent/osai-report-skill.md` compliance linter, repeated-failure loop heuristics, topology auto-extraction + `topology-overrides.json` merger, and pluggable Observer AI (`deterministic`, `openai_compat`, `cli_runner`, `antigravity`).
- **`frontend/`**: React + TypeScript + Vite + Tailwind CSS 4 + daisyUI 5 (`abyss` theme) + `lucide-react` + `@xyflow/react` SPA.

## Quick Start (Windows Host via Docker Compose)

1. Copy `.env.example` to `.env` and point `HOST_SHARED_DIR` to your private VMware shared folder (e.g. `C:/ExamShare`):
   ```powershell
   Copy-Item .env.example .env
   ```
2. Drop a `targets.txt` into your shared folder based on `templates/targets.txt.example`.
3. Add the pre-flight and operator-nudge rules from `templates/AGENTS-nudge-preflight.md` to your Kali workspace `AGENTS.md`.
4. Start the dashboard (bound strictly to `127.0.0.1:8080`):
   ```powershell
   docker compose up --build
   ```
5. Inside Kali, run Pre-Flight verification and launch the collector:
   ```bash
   python3 kali-collector.py --targets /mnt/hgfs/osai-exam/targets.txt --check-preflight
   python3 kali-collector.py --targets /mnt/hgfs/osai-exam/targets.txt --agent auto
   ```
6. Open `http://127.0.0.1:8080`.

## Local Dry-Run (Without Docker)

```powershell
# 1. Seed a realistic dry-run shared workspace
python scripts/seed_dry_run.py

# 2. Build the React frontend
cd frontend
npm install
npm run build
cd ..

# 3. Install backend deps & run FastAPI serving both API and built SPA
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
$env:WORKSPACE_DIR = (Resolve-Path .\sample-workspace)
$env:STATIC_DIR = (Resolve-Path .\frontend\dist)
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8080
```
