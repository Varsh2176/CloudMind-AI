# CloudMind AI — The Cloud-Cost Agent That Learns Why Not

> An intelligent FinOps agent that learns from engineering decisions, understands operational constraints, and prevents repeated unsafe cloud-cost recommendations.

> **Simulation Disclosure:** All cloud infrastructure records, utilization metrics, cost figures, 4-week simulation results, and 1 / 5 / 20 interaction curves are **synthetic data** created for hackathon demonstration. No real AWS credentials are required or accessed.

---

## Core Innovation

Existing cloud-cost optimization tools repeatedly flag low-utilization instances without learning *why* engineers reject them. **CloudMind AI** closes the loop:

1. **Deterministic Cost Engine (`backend/app/cost_engine.py`)** — All financial math (current cost, recommended cost, monthly/annual savings, reduction %, utilization scoring) runs strictly in Python, never inside the LLM.
2. **Natural-Language Constraint Extraction (`backend/app/llm_provider.py`)** — Converts engineer explanations (accept / reject / postpone) into Pydantic-validated JSON operational constraints. Supports **Grok (xAI)**, **OpenAI**, or any OpenAI-compatible API, with a transparent **Demo Mode** extractor when no API key is configured.
3. **Hindsight Memory Adapter (`backend/app/memory_adapter.py`)** — Integrates the verified **Vectorize `hindsight-client` SDK** (`retain`, `recall`, `reflect`) when `HINDSIGHT_ENABLED=true`, paired with a clearly separated **Local SQLite Memory Adapter** so the entire app works offline with full **Facts**, **Experiences**, and **Beliefs** tracking.
4. **Intelligent Generalization** — When a sibling resource shares the same team and pattern (e.g., `payments-reporting-db` after rejecting `payments-db`), the agent pauses and asks a **targeted question** instead of blindly assuming the constraint applies.
5. **Temporary Constraint Expiry & Time-Travel** — Freezes like *"Freeze all Platform production changes until January 5, 2027"* automatically suppress eligible recommendations and **reactivate them after expiry**. Use the date simulator on the **Constraints & Expiry** page to test jumping to `2027-01-06`.
6. **Outcome-Based Learning** — Logging a `latency_alert` or `rollback` lowers confidence and elevates risk on similar workloads (`Cautious (Outcome)`) without permanently blocking every optimization.
7. **Explainable AI Drawer (`Why?`)** — Shows deterministic math, decision status reasoning, matched constraints, and recalled memory evidence for every recommendation.
8. **Interactive 4-Week Simulation** — Head-to-head **Memory OFF vs. Memory ON** comparison across Weeks 1–4 with cumulative metrics and simulated 1 / 5 / 20 interaction charts.

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite, Tailwind CSS, Recharts, Lucide React |
| **Backend** | Python, FastAPI, Pydantic v2, httpx, SQLite |
| **AI & Memory** | Configurable Grok/OpenAI API (or Demo Extractor), Vectorize Hindsight SDK (`hindsight-client`) + Local SQLite Memory Adapter |
| **Deployment** | Vercel (Frontend), Render (Backend) |

---

## Project Structure

```text
CloudMind AI/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI entrypoint, CORS, startup seed
│   │   ├── config.py            # Environment settings
│   │   ├── database.py          # SQLite schema & connection helpers
│   │   ├── models.py            # Pydantic request/response schemas
│   │   ├── seed.py              # 16 synthetic cloud resources + initial memories
│   │   ├── cost_engine.py       # Deterministic Python FinOps calculations
│   │   ├── llm_provider.py      # Grok/OpenAI + transparent demo extractor
│   │   ├── memory_adapter.py    # Hindsight SDK + Local SQLite adapter
│   │   ├── agent_engine.py      # Core 11-step retrieve/evaluate/learn workflow
│   │   ├── simulation.py        # 4-week Memory OFF vs ON simulation
│   │   └── routers/             # REST API modules
│   ├── tests/test_api.py        # Pytest verification suite
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api.js               # REST API client
│   │   ├── components/          # Layout, KpiCard, StatusBadge, Modals, ExplainDrawer
│   │   └── pages/               # Overview, Simulation, Resources, Recommendations,
│   │                            # Memory, Decisions, Constraints, Analytics
│   ├── vercel.json
│   └── .env.example
├── render.yaml                  # Render backend Blueprint
├── vercel.json                  # Root Vercel config
├── .env.example
└── README.md
```

---

## Quick Start (Local Development)

### 1. Start the Backend (FastAPI)

```powershell
cd "backend"
python -m pip install -r requirements.txt
Copy-Item .env.example .env   # optional — works out of the box in Demo Mode
uvicorn app.main:app --reload --port 8000
```

- API Health: `http://127.0.0.1:8000/api/health`
- Interactive OpenAPI Docs: `http://127.0.0.1:8000/docs`
- SQLite database (`backend/cloudmind.db`) initializes and seeds automatically on first boot.

### 2. Start the Frontend (React + Vite)

Open a second terminal:

```powershell
cd "frontend"
npm install
npm run dev
```

Open **`http://localhost:5173`** (Vite automatically proxies `/api` requests to `http://127.0.0.1:8000`).

---

## Running Tests & Production Build

### Backend Tests (`pytest`)
```powershell
cd "backend"
python -m pytest -v
```

### Frontend Production Build
```powershell
cd "frontend"
npm run build
```

---

## Optional Environment Variables (Live Grok & Hindsight)

The app runs fully in **Demo Mode** without external API keys. To enable live services, update `backend/.env`:

| Variable | Description | Default |
|---|---|---|
| `LLM_PROVIDER` | `grok`, `openai`, or `demo` | `demo` |
| `LLM_API_KEY` | API key for Grok (`xAI`) or OpenAI | *(empty)* |
| `LLM_MODEL` | Model name (e.g., `grok-3-mini`, `gpt-4o-mini`) | `grok-3-mini` |
| `LLM_BASE_URL` | OpenAI-compatible base URL | `https://api.x.ai/v1` |
| `HINDSIGHT_ENABLED` | Enable live Vectorize Hindsight SDK | `false` |
| `HINDSIGHT_BASE_URL` | Hindsight server URL | `http://localhost:8888` |
| `HINDSIGHT_API_KEY` | Hindsight server API key (if required) | *(empty)* |
| `HINDSIGHT_BANK_ID` | Memory bank identifier | `cloudmind-finops-prod` |

To install the official Hindsight Python client when connecting to a live Hindsight server:
```powershell
pip install hindsight-client
```
Verified SDK methods used in `backend/app/memory_adapter.py`:
- `Hindsight(base_url=..., api_key=...)`
- `client.retain(bank_id=..., content=..., tags=...)`
- `client.recall(bank_id=..., query=...)`
- `client.reflect(bank_id=..., query=...)`

---

## Deployment

### Backend → Render
1. Push this repo to GitHub.
2. In Render, choose **New + → Blueprint** and point to `render.yaml` (or create a Web Service with Root Directory `backend`, Build Command `pip install -r requirements.txt`, Start Command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
3. Set `CORS_ORIGINS` to your deployed Vercel URL.
4. Optionally add `LLM_API_KEY`, `LLM_PROVIDER`, `HINDSIGHT_ENABLED`, and `HINDSIGHT_API_KEY`.

### Frontend → Vercel
1. Import the repo into Vercel.
2. Set Root Directory to `frontend` (or keep root using the included `vercel.json`).
3. Set environment variable `VITE_API_URL` to your Render backend URL (e.g., `https://cloudmind-finops-backend.onrender.com`).
4. Deploy.

---

## Known Limitations

- **SQLite on ephemeral hosting:** On Render's free tier, the local SQLite file resets on redeploy/spin-down unless you attach a persistent disk or migrate to PostgreSQL.
- **Demo Mode extraction:** Without `LLM_API_KEY`, natural-language parsing uses deterministic keyword/date heuristics (clearly labeled `demo` in API responses and UI badges).
- **Local Memory Adapter:** When `HINDSIGHT_ENABLED=false` (default), memory recall/reflect uses local multi-signal scoring (entity + team + token overlap + confidence weighting) rather than Hindsight's full server-side vector + BM25 + temporal graph + cross-encoder pipeline.
