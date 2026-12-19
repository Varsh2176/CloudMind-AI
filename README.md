# CloudMind AI — The Cloud-Cost Agent That Learns Why Not

> An intelligent FinOps agent that learns from engineering decisions, understands operational constraints, and prevents repeated unsafe cloud-cost recommendations.

> **Live Demo:** *(Add your Vercel URL here after deploying)*

> **Simulation Disclosure:** All cloud infrastructure records, utilization metrics, cost figures, 4-week simulation results, and 1 / 5 / 20 interaction curves are **synthetic data** created for demonstration. No real AWS credentials are required or accessed.

---

## Core Innovation & Architecture

Existing cloud-cost optimization tools repeatedly flag low-utilization instances without learning *why* engineers reject them. **CloudMind AI** closes the loop:

1. **Deterministic Cost Engine (`backend/app/cost_engine.py`)** — All financial math (current cost, recommended cost, monthly/annual savings, reduction %, utilization scoring) runs strictly in Python, never inside the LLM.
2. **Natural-Language Constraint Extraction (`backend/app/llm_provider.py`)** — Converts engineer explanations (accept / reject / postpone) into Pydantic-validated JSON operational constraints. Supports **Grok (xAI)**, **OpenAI**, or any OpenAI-compatible API, with a transparent **Demo Mode** extractor when no API key is configured.
3. **Hindsight Memory Adapter (`backend/app/memory_adapter.py`)** — Integrates the optional **Vectorize `hindsight-client` SDK** (`retain`, `recall`, `reflect`) when `HINDSIGHT_ENABLED=true` and the server is reachable, paired with a clearly separated **Local SQLite Memory Adapter** so the entire app works offline with full **Facts**, **Experiences**, and **Beliefs** tracking.
4. **Intelligent Generalization** — When a sibling resource shares the same team and pattern (e.g., `payments-reporting-db` after rejecting `payments-db`), the agent pauses and asks a **targeted question** instead of blindly assuming the constraint applies.
5. **Temporary Constraint Expiry & Time-Travel** — Freezes like *"Freeze all Platform production changes until January 5, 2027"* automatically suppress eligible recommendations and **reactivate them after expiry**. Use the date simulator on the **Constraints & Expiry** page to test jumping to `2027-01-06`.
6. **Outcome-Based Learning** — Logging a `latency_alert` or `rollback` lowers confidence and elevates risk on similar workloads (`Cautious (Outcome)`) without permanently blocking every optimization.
7. **Explainable AI Drawer (`Why?`)** — Shows deterministic math, decision status reasoning, matched constraints, and recalled memory evidence for every recommendation.
8. **Interactive 4-Week Simulation** — Head-to-head **Memory OFF vs. Memory ON** comparison across Weeks 1–4 served instantaneously from a deterministic precomputed snapshot (`backend/app/data/simulation_default.json`).

### AI vs. Plain-Code Split

| Responsibility | Handled By | Why |
|---|---|---|
| Savings math, annualization, utilization thresholds, risk tiers | **Plain Python (`cost_engine.py`)** | Exact, auditable, zero hallucination risk |
| Constraint expiry dates, scope matching, sibling generalization | **Plain Python (`agent_engine.py`)** | Predictable, testable enforcement |
| Natural-language decision → structured constraint JSON | **LLM (`grok` / `openai`) or deterministic demo extractor (`llm_provider.py`)** | Translates messy human explanations into Pydantic-validated schema |
| Retain / recall / reflect operational memory | **Hindsight SDK (optional) or local SQLite scoring (`memory_adapter.py`)** | Learns across decisions and outcomes; falls back safely with warning logs |

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 5, Tailwind CSS 3, Recharts, Lucide React |
| **Backend** | Python 3.12 (target) / FastAPI, Pydantic v2, httpx, SQLite |
| **AI & Memory** | Configurable Grok/OpenAI API (or Demo Extractor), optional Vectorize Hindsight SDK (`hindsight-client`) + Local SQLite Memory Adapter |
| **Deployment** | Render (Backend), Vercel (Frontend), Docker (fallback) |

---

## Project Structure

```text
CloudMind AI/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI entrypoint, CORS, startup seed & precomputed sim check
│   │   ├── config.py            # Centralized validated settings & safe defaults
│   │   ├── database.py          # SQLite schema & writable-dir fallback helpers
│   │   ├── models.py            # Pydantic request/response schemas
│   │   ├── seed.py              # 16 synthetic cloud resources + initial memories
│   │   ├── cost_engine.py       # Deterministic Python FinOps calculations
│   │   ├── llm_provider.py      # Grok/OpenAI + transparent demo extractor
│   │   ├── memory_adapter.py    # Hindsight SDK + Local SQLite adapter
│   │   ├── agent_engine.py      # Core retrieve/evaluate/learn workflow
│   │   ├── simulation.py        # 4-week Memory OFF vs ON simulation & JSON loader
│   │   ├── data/
│   │   │   └── simulation_default.json  # Deterministic precomputed snapshot
│   │   └── routers/             # REST API modules
│   ├── scripts/
│   │   └── generate_simulation.py       # CLI to regenerate simulation_default.json
│   ├── tests/
│   │   ├── test_api.py                  # Core API & agent workflow tests
│   │   └── test_deploy_readiness.py     # Fallback, CORS, seeding & determinism tests
│   ├── requirements.txt         # Pinned production dependencies
│   ├── requirements-dev.txt     # Test dependencies (pytest)
│   ├── Dockerfile               # Python 3.12-slim non-root container fallback
│   ├── .dockerignore
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api.js               # REST API client (uses VITE_API_URL)
│   │   ├── components/          # Layout, KpiCard, StatusBadge, Modals, ExplainDrawer
│   │   └── pages/               # Overview, Simulation, Resources, Recommendations,
│   │                            # Memory, Decisions, Constraints, Analytics
│   ├── vercel.json              # Used when Vercel Root Directory = frontend
│   └── .env.example
├── pytest.ini                   # Allows pytest from repo root or backend/
├── render.yaml                  # Render backend Blueprint (native Python 3.12)
├── .env.example
└── README.md
```

---

## Quick Start (Local Development)

No `.env` file or API keys are required for the default **Demo + Local** experience.

### Windows PowerShell

**1. Backend (FastAPI):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
# Optional: Copy-Item backend\.env.example backend\.env
python -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

**2. Frontend (React + Vite) — second terminal:**
```powershell
cd frontend
npm ci
npm run dev
```

### Mac / Linux

**1. Backend (FastAPI):**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
# Optional: cp backend/.env.example backend/.env
python -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

**2. Frontend (React + Vite) — second terminal:**
```bash
cd frontend
npm ci
npm run dev
```

- Frontend: `http://localhost:5173` (Vite proxies `/api` requests to `http://127.0.0.1:8000`)
- API Health: `http://127.0.0.1:8000/api/health`
- Interactive OpenAPI Docs: `http://127.0.0.1:8000/docs`
- SQLite database (`backend/cloudmind.db`) initializes and seeds automatically on first boot.

---

## Running Tests, Regenerating Simulation & Building

### Backend Tests (`pytest`)
Install dev dependencies (includes `requirements.txt`):
```bash
pip install -r backend/requirements-dev.txt
python -m pytest -q
```
Works identically from both the repository root and `backend/`.

### Regenerate Precomputed Simulation JSON
```bash
python backend/scripts/generate_simulation.py --seed 42
```
Writes `backend/app/data/simulation_default.json`. `GET /api/simulation/latest` serves this file without inserting rows into SQLite; `POST /api/simulation/run` persists an explicit new run.

### Frontend Production Build
```bash
cd frontend
npm ci
npm run build
```

---

## Environment Variables

All variables are optional. Missing optional keys or invalid values safely fall back to **Demo + Local** mode with a warning log (never crashing the app).

| Variable | Scope | Description | Default |
|---|---|---|---|
| `APP_ENV` | Backend | Environment label (`development` / `production`) | `development` |
| `LOG_LEVEL` | Backend | `DEBUG` \| `INFO` \| `WARNING` \| `ERROR` \| `CRITICAL` | `INFO` |
| `SIMULATION_SEED` | Backend | Integer seed recorded in simulation snapshots | `42` |
| `DATABASE_PATH` | Backend | SQLite file path (relative paths resolve against `backend/`) | `./cloudmind.db` |
| `CORS_ORIGINS` | Backend | Comma-separated explicit allowed origins (trailing slashes trimmed; `*` ignored with credentials) | `http://localhost:5173,http://127.0.0.1:5173` |
| `LLM_PROVIDER` | Backend | `demo`, `grok`, `openai`, or `openai-compatible` | `demo` |
| `LLM_API_KEY` | Backend | API key for Grok (`xAI`) or OpenAI (optional) | *(empty)* |
| `LLM_MODEL` | Backend | Model name (e.g., `grok-3-mini`, `gpt-4o-mini`) | `grok-3-mini` |
| `LLM_BASE_URL` | Backend | OpenAI-compatible base URL | `https://api.x.ai/v1` |
| `HINDSIGHT_ENABLED` | Backend | Enable optional Vectorize Hindsight SDK (`true`/`false`) | `false` |
| `HINDSIGHT_BASE_URL` | Backend | Reachable Hindsight server URL | `http://localhost:8888` |
| `HINDSIGHT_API_KEY` | Backend | Hindsight server API key (optional) | *(empty)* |
| `HINDSIGHT_BANK_ID` | Backend | Memory bank identifier (used by both seed & adapter) | `cloudmind-finops-prod` |
| `VITE_API_URL` | Frontend | Deployed Render backend base URL (no trailing slash) | *(empty — uses Vite proxy in dev)* |

To enable a live Hindsight server, install the optional client:
```bash
pip install hindsight-client
```

---

## Deployment (Render + Vercel)

Deploy in this exact order so CORS matches your real Vercel origin:

1. **Push to GitHub:** Create a new GitHub repository and push your branch (`main` or `deploy-readiness`).
2. **Deploy Backend → Render:**
   - In Render, choose **New + → Blueprint** and select `render.yaml` (or create a Web Service with Root Directory `backend`, Build Command `pip install -r requirements.txt`, Start Command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, Health Check Path `/api/health`).
   - `render.yaml` pins `PYTHON_VERSION` (Render reads `PYTHON_VERSION` / `.python-version`, not `runtime.txt`) and sets safe defaults (`APP_ENV=production`, `LLM_PROVIDER=demo`, `HINDSIGHT_ENABLED=false`).
   - Optionally add `LLM_API_KEY` / `HINDSIGHT_API_KEY` (`sync: false` in Blueprint).
   - Copy your Render backend URL (e.g., `https://cloudmind-finops-backend.onrender.com`) and verify `GET /api/health` returns `{"status":"ok",...}`.
3. **Deploy Frontend → Vercel:**
   - Import the GitHub repository into Vercel.
   - Set **Root Directory** to `frontend` (uses `frontend/vercel.json` for SPA rewrites).
   - Set environment variable `VITE_API_URL` to your Render backend URL (no trailing slash).
   - Deploy and copy the exact Vercel URL (e.g., `https://your-project.vercel.app`).
4. **Update `CORS_ORIGINS` on Render:**
   - In Render → your backend service → **Environment**, set `CORS_ORIGINS` to your exact Vercel URL (e.g., `https://your-project.vercel.app,http://localhost:5173`).
   - Save / redeploy the backend, then verify the live app in a private/incognito browser window.

### Docker Fallback (Backend)
```bash
docker build -t cloudmind-backend ./backend
docker run -p 8000:8000 -e PORT=8000 -e CORS_ORIGINS=http://localhost:5173 cloudmind-backend
```

---

## Known Limitations

- **Synthetic data:** All resources, costs, utilization metrics, 4-week simulation numbers, and 1 / 5 / 20 progression curves are synthetic demonstration data — not production cloud telemetry.
- **Crowded FinOps market:** Many established commercial tools already offer cloud rightsizing and anomaly detection. CloudMind AI is **not** claiming to be "first of its kind" — its specific wedge is the **human-feedback learning loop** (remembering *why* engineers say no, generalizing cautiously via clarifying questions, and tracking expiring freezes).
- **Render free-tier sleep & ephemeral SQLite:** Free-tier Render services spin down when idle (first request takes ~30–60s) and reset local disk on redeploy/restart. The app automatically recreates and re-seeds `cloudmind.db` and regenerates the simulation snapshot if missing; user-entered decisions are lost on restart unless you attach a persistent disk or migrate to PostgreSQL.
- **Demo Mode extraction:** Without `LLM_API_KEY`, natural-language parsing uses deterministic keyword/date heuristics (clearly labeled `demo` in `/api/health`, API responses, and UI badges).
- **Local Memory Adapter:** When `HINDSIGHT_ENABLED=false` (default) or the Hindsight server is unreachable, recall/reflect uses local multi-signal SQLite scoring rather than a live Hindsight server's full pipeline. Live Hindsight also requires a publicly reachable URL from Render.
