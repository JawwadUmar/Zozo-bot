# Zozo-bot — LinkedIn Easy Apply Full-Stack Control Center

Zozo-bot is a locally runnable full-stack application that automates LinkedIn Easy Apply job applications using **LangGraph** + **Playwright** + **Groq / Gemini LLM**, backed by **FastAPI**, **SQLite** (zero-setup local DB, with optional MySQL support), and a **React + TypeScript** dashboard.

---

## Architecture

- **Frontend (`frontend/`):** React 19, Vite, TypeScript, Tailwind CSS v4, TanStack Query, Recharts.
- **Backend (`app/api/`, `app/services/`):** FastAPI REST API + `/ws/events` WebSocket stream, SQLAlchemy 2.x, Alembic migrations, atomic `.env` sync, and AI resume parser.
- **Database (`app/db/`):** Local SQLite (`data/zozo_bot.db`, WAL mode) out of the box — no Docker or external DB server required. (Set `DATABASE_URL` in `.env` if you ever want to switch to MySQL.)
- **Automation Engine (`app/agent/`, `app/worker/`):** LangGraph state machine running in an isolated child subprocess (`app.worker.runner`) driving a visible Chromium session (`data/session`) with Human-in-the-Loop (HITL) UI checkpoints.

---

## Quick Local Setup (Windows, macOS, Linux)

### 1. Prerequisites
- Python 3.11+ (tested on 3.13)
- Node.js 20+ (`npm`)

### 2. Install Dependencies

**Windows (PowerShell or CMD):**
```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium

cd frontend
npm install
npm run build
cd ..
```

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
playwright install chromium

cd frontend
npm install
npm run build
cd ..
```

### 3. Launch the Application
Works in Windows PowerShell, Windows CMD, macOS Terminal, and Linux shells (automatically detects `venv` / `.venv` even if not activated):
```bash
python dashboard.py
```
*(Use `python3 dashboard.py` on macOS/Linux if `python` is not aliased.)*

Open **http://127.0.0.1:8000** in your browser.

`dashboard.py` automatically initializes `data/zozo_bot.db` via Alembic, seeds default filters/settings, builds the frontend if `frontend/dist/index.html` is missing, and starts the server at `API_HOST:API_PORT` (defaults to `http://127.0.0.1:8000`). The legacy `scripts/start.ps1` and `scripts/start.sh` scripts remain as thin wrappers calling `dashboard.py`.

On first launch, use the UI to:
1. Enter your **LinkedIn credentials**, **search URL**, and choose your **LLM provider** (`groq` or `gemini`) with its **API key** in **Settings & .env** (secrets are written exclusively to `.env`, never stored in the database).
2. Upload your PDF/DOCX resume in **Profile & Resume**, run **Parse with AI**, review the non-destructive merge diff, and fill in manual preferences (notice period, expected CTC, preferred tech stack).
3. Review or customize exclusions and keyword rules in **Filters & Keywords**.
4. Start a run (supports **Dry-Run Mode** and **Max Applications** cap) from **Live Monitor & Logs** and watch real-time pipeline progress and logs.

### Development Mode (Hot Reload)
```powershell
.\scripts\dev.ps1
```
Runs FastAPI (`--reload`) on `127.0.0.1:8000` and Vite on `127.0.0.1:5173`.

### Legacy CLI Mode
The standalone LangGraph CLI entry point remains available:
```powershell
python main.py
```
