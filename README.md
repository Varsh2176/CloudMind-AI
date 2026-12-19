# CloudMind AI

**An AI-powered FinOps decision-support agent that remembers why engineers reject cloud-cost recommendations.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168.3-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18.3.1-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-5.4.11-646CFF?logo=vite&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3.4.15-06B6D4?logo=tailwindcss&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)
![Hindsight Cloud](https://img.shields.io/badge/Hindsight_Client-1.3.3-4F46E5)

**Live Backend API:** https://cloudmind-ai-mycd.onrender.com  
**Swagger API Docs:** https://cloudmind-ai-mycd.onrender.com/docs  
**Live Frontend:** *(Add your Vercel URL here)*

> **Data Disclosure:** All cloud infrastructure records, utilization metrics, cost figures, 4-week simulation scenarios, and interaction progression curves in this repository are **synthetic demonstration data**. No real AWS credentials or live cloud billing accounts are accessed.

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Key Features](#key-features)
3. [System Architecture](#system-architecture)
4. [Technology Stack](#technology-stack)
5. [Application Workflow](#application-workflow)
6. [Project Structure](#project-structure)
7. [Getting Started](#getting-started)
8. [Environment Variables](#environment-variables)
9. [API Documentation](#api-documentation)
10. [Hindsight Cloud Integration](#hindsight-cloud-integration)
11. [Deployment](#deployment)
12. [Testing](#testing)
13. [Security Considerations](#security-considerations)
14. [Limitations and Future Enhancements](#limitations-and-future-enhancements)
15. [Contributing](#contributing)
16. [License](#license)
17. [Author](#author)

---

## Project Overview

CloudMind AI is a full-stack cloud cost optimization and decision-support platform built with **FastAPI**, **React/Vite**, **SQLite**, **Groq (or OpenAI-compatible) LLM extraction**, and **Hindsight Cloud** persistent memory.

### The Problem It Solves

Conventional cloud cost tools flag low-utilization compute, database, and storage resources using static metric thresholds. When an engineer rejects a recommendation (for example, *"this database spikes to 94% CPU during month-end settlement"* or *"Platform production is frozen until January 5"*), that context is discarded when the ticket closes. The next weekly scan re-raises the same unsafe suggestion, creating alert fatigue and eroding trust in FinOps tooling.

### How Memory-Driven Decision Intelligence Helps

CloudMind AI separates **deterministic financial math** from **operational memory**:

- **Plain Python** calculates current cost, recommended cost, monthly/annual savings, utilization thresholds, constraint expiration, and risk tiers (`backend/app/cost_engine.py`, `backend/app/agent_engine.py`).
- **LLM Extraction** converts natural-language engineer explanations into Pydantic-validated operational constraint JSON (`backend/app/llm_provider.py`).
- **Persistent Memory (Hindsight Cloud + SQLite)** retains facts, engineering experiences, and evolving beliefs, recalls prior context during future evaluations, and synthesizes answers via `reflect()`.

When a similar resource belongs to the same team and workload pattern, the agent **asks a targeted clarification question** before assuming a prior constraint applies, rather than blindly suppressing or re-flagging it.

---

## Key Features

All features below are implemented in this repository:

- **Deterministic Cost Analysis Engine (`cost_engine.py`)** — Computes composite utilization (60% CPU / 40% memory for compute and databases; storage utilization for S3/EBS), downsizing catalog matches, monthly/annual savings, and reduction percentages strictly in Python.
- **8-Page Interactive Dashboard (`frontend/src/pages/`)**:
  - **Overview** — KPI cards (monthly spend, potential savings, recommendations generated/accepted, repeated rejections avoided, active constraints), team spend vs. savings chart, service distribution chart, learning progression curve, status breakdown, utilization chart, and recent decisions/outcomes.
  - **4-Week Simulation** — Interactive Week 1–4 side-by-side **Memory OFF vs. Memory ON** comparison served from a deterministic precomputed snapshot (`backend/app/data/simulation_default.json`), with simulated 1 / 5 / 20 interaction progression charts.
  - **Cloud Resources** — Searchable and filterable inventory of 16 seeded synthetic EC2, RDS, S3, and EBS resources with utilization and optimization status.
  - **Recommendations** — Queue with status/team filters, **Accept / Reject / Postpone** decision modal, **Clarification** modal for sibling-resource questions, **Outcome** logging modal (`successful_downsize`, `savings_achieved`, `latency_alert`, `rollback`, `failed_deployment`), and **Explainable AI (`Why?`)** drawer showing deterministic math, matched constraints, and recalled memory evidence.
  - **Agent Memory** — Filterable view of stored **Facts**, **Experiences**, and **Beliefs**, plus live **Recall** and **Reflect** query panels showing the active adapter mode (`hindsight_live`, `local`, or `local_fallback`).
  - **Decision History** — Audit log of engineer decisions, extracted constraints, LLM mode used, and post-decision outcomes.
  - **Constraints & Expiry** — Create/delete manual constraints (resource, team, or global scope) and run **date time-travel simulation** (e.g., jumping to `2027-01-06` to observe a temporary freeze expiring and reactivating `checkout-api-prod`).
  - **Agent Analytics** — Memory confidence histogram, memory type distribution, team caution index, constraint type breakdown, and savings by status.
- **Hindsight Cloud Memory Integration (`memory_adapter.py`)** — Uses the official `hindsight-client==1.3.3` SDK with authenticated connectivity verification (`get_bank_config`), `retain()`, `recall()`, and `reflect()`. Runs safely in both sync and async FastAPI contexts.
- **Reliable SQLite Fallback** — Automatically stores and queries memories locally in SQLite when Hindsight is disabled, unreachable, fails authentication, or returns empty results.
- **Configurable LLM Provider (`llm_provider.py`)** — Supports **Groq**, **Grok (xAI)**, **OpenAI**, or any OpenAI-compatible `/chat/completions` endpoint, with automatic fallback to a deterministic rule-based **Demo Mode** extractor when no API key is set or a remote call fails.
- **Safe Startup & Reset** — Automatically initializes and seeds SQLite if the database file is missing or wiped (such as on ephemeral cloud hosts), regenerates the precomputed simulation JSON if missing/corrupt, and provides `POST /api/reset-demo` to restore the initial seed state.

---

## System Architecture

```mermaid
flowchart TD
    UI["React + Vite Frontend (Vercel)"] -->|"HTTPS REST / JSON (VITE_API_URL)"| API["FastAPI Backend (Render)"]

    subgraph Backend["FastAPI Application (backend/app)"]
        API --> R1["Routers: dashboard, resources, recommendations, memory, constraints, decisions, simulation"]
        R1 --> AE["Agent Engine (agent_engine.py)"]
        AE --> CE["Deterministic Cost Engine (cost_engine.py)"]
        AE --> LLM["LLM Provider (llm_provider.py)"]
        AE --> MA["Memory Adapter (memory_adapter.py)"]
        R1 --> SIM["Simulation Engine (simulation.py)"]
        SIM --> JSON["Precomputed Snapshot (simulation_default.json)"]
        AE --> DB["SQLite Database (database.py)"]
        MA --> DB
    end

    LLM -->|"OpenAI-compatible /chat/completions"| EXT_LLM["Groq / Grok / OpenAI API (optional)"]
    LLM -.->|"Fallback if no key or error"| DEMO["Rule-Based Demo Extractor"]

    MA -->|"hindsight-client 1.3.3 (Bearer auth)"| HS["Hindsight Cloud (api.hindsight.ai)"]
    MA -.->|"Fallback if disabled, unreachable, 401/403, or empty"| DB
```

### Data Flow

1. The **React frontend** calls REST endpoints via `frontend/src/api.js` using `VITE_API_URL` (or the Vite `/api` dev proxy in local development).
2. **FastAPI routers** delegate business logic to `agent_engine.py`, `cost_engine.py`, `simulation.py`, and `memory_adapter.py`.
3. **Deterministic evaluation** (`generate_recommendations`) loads resources, expires temporary constraints past the active `evaluation_date`, recalls relevant memories, suppresses direct constraint matches, flags sibling resources as `needs_clarification`, and applies caution (`modified`, elevated risk, `-0.18` confidence) after negative outcomes.
4. **Engineer decisions** (`reject` / `postpone`) pass the natural-language explanation to `llm_provider.py`, validate the output against `ExtractedConstraint` (Pydantic), save the constraint in SQLite, retain an experience and reinforced belief in memory, and immediately re-evaluate all recommendations.
5. **Memory adapter** persists every memory in SQLite and, when `HINDSIGHT_ENABLED=true` and authenticated against Hindsight Cloud, forwards `retain()`, `recall()`, and `reflect()` to `https://api.hindsight.ai`.

---

## Technology Stack

Verified directly from `backend/requirements.txt`, `backend/requirements-dev.txt`, `frontend/package.json`, `render.yaml`, and `frontend/vercel.json`:

| Layer | Technologies |
|---|---|
| **Frontend** | React `18.3.1`, Vite `5.4.11`, Tailwind CSS `3.4.15`, Recharts `2.13.3`, Lucide React `0.460.0` |
| **Backend** | Python `3.12` (Render target: `3.12.11`), FastAPI `0.168.3`, Uvicorn (`uvicorn[standard]==0.58.0`), Pydantic `2.14.4`, `pydantic-settings==2.16.4`, `httpx==0.29.0`, `python-dotenv==1.2.4` |
| **AI / LLM** | OpenAI-compatible HTTP client (`httpx`) supporting Groq (`openai/gpt-oss-120b` tested live), Grok (xAI), and OpenAI, plus built-in deterministic Demo extractor |
| **Database & Memory** | SQLite 3 (local relational store & memory fallback), Vectorize / Hindsight AI `hindsight-client==1.3.3` |
| **Testing** | `pytest==9.2.0` (with FastAPI `TestClient`) |
| **Deployment** | Render (backend web service, Blueprint via `render.yaml`), Vercel (frontend static SPA via `frontend/vercel.json`), Docker (`backend/Dockerfile` fallback) |

---

## Application Workflow

1. **Seed & Dashboard Load** — On startup, `main.py` initializes SQLite (`resources`, `constraints`, `recommendations`, `decisions`, `outcomes`, `memories`, `simulation_runs`, `app_meta`), seeds 16 synthetic resources and initial operational facts/experiences/beliefs if empty, ensures `simulation_default.json` exists, and runs `generate_recommendations()`.
2. **Resource Analysis** — `cost_engine.py` evaluates each resource against deterministic thresholds (VM CPU < 30% & memory < 55%; DB CPU < 28% & memory < 60%; storage utilization < 25%) and computes exact savings from `DOWNSIZE_CATALOG`.
3. **Decision & Constraint Extraction** — Engineers accept, reject, or postpone recommendations with natural-language reasoning. Rejections/postponements extract a structured constraint (`constraint_type`, `scope`, `validity`, `expires_at`, `confidence`, `workload_pattern`).
4. **Generalization & Clarification** — If another production resource shares the same team and pattern (for example, `payments-reporting-db` after `payments-db` is rejected for month-end settlement), its recommendation enters `needs_clarification` with a targeted yes/no question.
5. **Memory Retention, Recall & Reflection** — Confirmed decisions and post-decision outcomes are written to SQLite and retained in Hindsight Cloud (when live). Subsequent evaluations recall relevant memories, and `POST /api/memory/reflect` synthesizes guidance across historical context.
6. **Constraint Expiry Simulation** — Moving the evaluation date past a temporary freeze's `expires_at` (`POST /api/constraints/simulate-date`) deactivates the expired constraint and reactivates affected recommendations.

---

## Project Structure

```text
CloudMind AI/
├── backend/
│   ├── app/
│   │   ├── data/
│   │   │   └── simulation_default.json   # Deterministic precomputed 4-week simulation
│   │   ├── routers/
│   │   │   ├── constraints.py            # Constraint CRUD & date time-travel endpoint
│   │   │   ├── dashboard.py              # Overview KPIs & analytics endpoints
│   │   │   ├── decisions.py              # Decisions & outcomes history endpoint
│   │   │   ├── memory.py                 # Memory list, recall & reflect endpoints
│   │   │   ├── recommendations.py        # List, reevaluate, decide, clarify & outcome
│   │   │   ├── resources.py              # Cloud resource inventory endpoints
│   │   │   └── simulation.py             # Latest & run 4-week simulation endpoints
│   │   ├── agent_engine.py               # Retrieval, suppression, generalization & learning loop
│   │   ├── config.py                     # Validated Pydantic settings & secret masking
│   │   ├── cost_engine.py                # Pure-Python deterministic FinOps math
│   │   ├── database.py                   # SQLite schema & writable-directory fallback
│   │   ├── llm_provider.py               # Groq/Grok/OpenAI extraction + demo fallback
│   │   ├── main.py                       # FastAPI app, CORS, lifespan seed, /api/health
│   │   ├── memory_adapter.py             # LocalMemoryAdapter & HindsightMemoryAdapter
│   │   ├── models.py                     # Pydantic request/response schemas
│   │   ├── seed.py                       # 16 synthetic resources & initial memories
│   │   └── simulation.py                 # 4-week Memory OFF vs ON engine & JSON loader
│   ├── scripts/
│   │   └── generate_simulation.py        # CLI to regenerate simulation_default.json
│   ├── tests/
│   │   ├── test_api.py                   # Core cost math, API & agent workflow tests
│   │   └── test_deploy_readiness.py      # Zero-env, CORS, Hindsight & Groq tests
│   ├── .dockerignore
│   ├── .env.example                      # Backend environment template
│   ├── Dockerfile                        # Python 3.12-slim non-root container fallback
│   ├── requirements.txt                  # Pinned production dependencies
│   └── requirements-dev.txt              # Development/test dependencies (pytest)
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ClarificationModal.jsx
│   │   │   ├── DecisionModal.jsx
│   │   │   ├── EmptyState.jsx
│   │   │   ├── ExplainDrawer.jsx         # "Why?" explainability drawer
│   │   │   ├── KpiCard.jsx
│   │   │   ├── Layout.jsx                # Sidebar navigation & runtime status badges
│   │   │   ├── OutcomeModal.jsx
│   │   │   └── StatusBadge.jsx
│   │   ├── pages/
│   │   │   ├── AnalyticsPage.jsx
│   │   │   ├── ConstraintsPage.jsx
│   │   │   ├── DecisionsPage.jsx
│   │   │   ├── MemoryPage.jsx
│   │   │   ├── OverviewPage.jsx
│   │   │   ├── RecommendationsPage.jsx
│   │   │   ├── ResourcesPage.jsx
│   │   │   └── SimulationPage.jsx
│   │   ├── api.js                        # Fetch wrapper using VITE_API_URL + JSON guard
│   │   ├── App.jsx                       # Root navigation, theme toggle & health polling
│   │   ├── index.css
│   │   └── main.jsx
│   ├── .env.example                      # Frontend environment template
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── postcss.config.js
│   ├── tailwind.config.js
│   ├── vercel.json                       # SPA rewrite excluding /api/*
│   └── vite.config.js                    # Dev server proxy (/api -> 127.0.0.1:8000)
├── .env.example                          # Combined root environment template
├── .gitignore
├── pytest.ini                            # Configures pytest from root or backend/
├── render.yaml                           # Render Blueprint (Python 3.12.11)
└── README.md
```

---

## Getting Started

No `.env` file or API keys are required to run locally in **Demo + Local** mode.

### Prerequisites

- **Python** 3.11+ (3.12 recommended to match Render; tested locally on Python 3.14.10)
- **Node.js** 18+ and **npm** (tested on Node v20.19.3)
- **Git**

### 1. Clone the Repository

```powershell
git clone https://github.com/Varsh2176/CloudMind-AI.git
cd "CloudMind-AI"
```

### 2. Backend Setup (Windows PowerShell)

```powershell
python -m venv backend\venv
.\backend\venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
# Optional: enable Groq/Grok/OpenAI or Hindsight Cloud
Copy-Item backend\.env.example backend\.env
python -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

*(On macOS/Linux, use `python3 -m venv backend/venv`, `source backend/venv/bin/activate`, and `cp backend/.env.example backend/.env`.)*

- Backend health check: `http://127.0.0.1:8000/api/health`
- Interactive Swagger UI: `http://127.0.0.1:8000/docs`
- SQLite database (`backend/cloudmind.db`) is created and seeded automatically on first startup.

### 3. Frontend Setup (Second Terminal)

```powershell
cd frontend
npm ci
npm run dev
```

- Open `http://localhost:5173` (Vite proxies `/api` requests to `http://127.0.0.1:8000`).

### 4. Regenerate Precomputed Simulation Snapshot (Optional)

```powershell
python backend\scripts\generate_simulation.py --seed 42
```

---

## Environment Variables

Templates are included at [`backend/.env.example`](backend/.env.example), [`frontend/.env.example`](frontend/.env.example), and [`.env.example`](.env.example).

All backend variables have safe defaults. Invalid values or missing optional API keys log a warning and fall back cleanly instead of crashing the server.

### Backend (`backend/.env` or Render Environment)

| Variable | Required | Default | Description |
|---|---|---|---|
| `APP_ENV` | Optional | `development` | Environment label (`development` / `production`). |
| `LOG_LEVEL` | Optional | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`. |
| `SIMULATION_SEED` | Optional | `42` | Integer seed metadata recorded in simulation snapshots. |
| `DATABASE_PATH` | Optional | `./cloudmind.db` | SQLite database path (relative paths resolve against `backend/`). Falls back to a temp dir if unwritable. |
| `CORS_ORIGINS` | Required in prod | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated explicit allowed origins (trailing slashes trimmed; wildcard `*` is ignored because `allow_credentials=True`). |
| `LLM_PROVIDER` | Optional | `demo` | `demo`, `groq`, `grok`, `openai`, or `openai-compatible`. Falls back to `demo` if invalid or key is missing. |
| `LLM_API_KEY` | Required for live LLM | *(empty)* | API key for the selected LLM provider. Never commit or log. |
| `LLM_MODEL` | Optional | `grok-3-mini` | Model ID (e.g., `openai/gpt-oss-120b` for Groq, `grok-3-mini` for Grok, `gpt-4o-mini` for OpenAI). |
| `LLM_BASE_URL` | Optional | `https://api.x.ai/v1` | OpenAI-compatible API base URL (e.g., `https://api.groq.com/openai/v1` for Groq). |
| `HINDSIGHT_ENABLED` | Optional | `false` | Set `true` to enable Hindsight Cloud integration. |
| `HINDSIGHT_BASE_URL` | Required if enabled | `https://api.hindsight.ai` | Hindsight Cloud (or self-hosted server) base URL. |
| `HINDSIGHT_API_KEY` | Required for Cloud | *(empty)* | Private Hindsight Bearer API key (`hsk_...`). Never expose in code or frontend. |
| `HINDSIGHT_BANK_ID` | Optional | `cloudmind-finops-prod` | Memory bank ID used by both `seed.py` and `memory_adapter.py`. |

### Frontend (`frontend/.env` or Vercel Environment)

| Variable | Required | Default | Description |
|---|---|---|---|
| `VITE_API_URL` | Required on Vercel | *(empty — Vite proxy in dev)* | Full Render backend URL with no trailing slash (e.g., `https://cloudmind-ai-mycd.onrender.com`). |

---

## API Documentation

Interactive OpenAPI / Swagger documentation is available at:

- **Production:** `https://cloudmind-ai-mycd.onrender.com/docs`
- **Local:** `http://127.0.0.1:8000/docs`

### System

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Returns `status`, active `llm_mode`, `llm_model`, `memory_mode`, `hindsight_bank_id`, `simulated_data`, and diagnostic details (`hindsight_auth_error`, `llm_fallback_reason`). |
| `POST` | `/api/reset-demo` | Resets SQLite back to the clean initial synthetic seed dataset and re-evaluates recommendations. |

### Dashboard & Resources

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/dashboard/overview` | Returns KPIs, cost/service/status/utilization charts, learning curve, recent decisions, and outcomes. |
| `GET` | `/api/dashboard/analytics` | Returns memory confidence distribution, memory type counts, team caution index, constraint types, and savings by status. |
| `GET` | `/api/resources` | Lists seeded cloud resources (supports `?team=`, `?resource_type=`, `?search=`). |
| `GET` | `/api/resources/{resource_id}` | Returns a single resource with composite utilization and computed opportunity. |

### Recommendations & Decisions

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/recommendations` | Lists recommendations joined with resource metadata (supports `?status=`, `?team=`). |
| `GET` | `/api/recommendations/{recommendation_id}` | Returns a single recommendation. |
| `POST` | `/api/recommendations/reevaluate` | Re-runs the evaluation pipeline (optional `{ "evaluation_date": "YYYY-MM-DD" }`). |
| `POST` | `/api/recommendations/{recommendation_id}/decide` | Records `accept`, `reject`, or `postpone` with natural-language explanation; extracts constraints and updates memory. |
| `POST` | `/api/recommendations/{recommendation_id}/clarify` | Resolves a sibling-resource clarification (`applies: true/false`, optional `explanation`). |
| `POST` | `/api/recommendations/{recommendation_id}/outcome` | Logs a post-decision outcome (`successful_downsize`, `savings_achieved`, `latency_alert`, `rollback`, `failed_deployment`) and updates beliefs. |
| `GET` | `/api/decisions` | Lists decision history and recorded outcomes. |

### Constraints & Simulation

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/constraints` | Lists constraints (supports `?status=active` or `expired`). |
| `POST` | `/api/constraints` | Creates a manual constraint and retains an experience memory. |
| `DELETE` | `/api/constraints/{constraint_id}` | Deletes a constraint and re-evaluates recommendations. |
| `POST` | `/api/constraints/simulate-date` | Time-travels `evaluation_date` (`YYYY-MM-DD`) to test temporary freeze expiration and reactivation. |
| `GET` | `/api/simulation/latest` | Serves the latest persisted simulation run or the precomputed `simulation_default.json` without writing to SQLite. |
| `POST` | `/api/simulation/run` | Runs and persists a new 4-week Memory OFF vs. Memory ON simulation snapshot. |

### Memory

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/memory` | Lists local SQLite memories for the configured bank (supports `?memory_type=`, `?team=`). |
| `POST` | `/api/memory/recall` | Queries Hindsight Cloud (with SQLite fallback) for relevant memories. |
| `POST` | `/api/memory/reflect` | Synthesizes historical context via Hindsight Cloud (with SQLite fallback). |

### Example Request Schemas (from `backend/app/models.py`)

`POST /api/recommendations/{recommendation_id}/decide`:
```json
{
  "decision": "reject",
  "explanation": "Do not downsize this database. It handles month-end settlement processing.",
  "expires_at_override": null
}
```

`POST /api/memory/recall`:
```json
{
  "query": "payments month-end settlement",
  "memory_types": null,
  "limit": 5
}
```

---

## Hindsight Cloud Integration

`backend/app/memory_adapter.py` wraps Vectorize / Hindsight AI's official Python SDK (`hindsight-client==1.3.3`) alongside `LocalMemoryAdapter`.

### How It Works

1. **Authenticated Verification** — When `HINDSIGHT_ENABLED=true`, `HindsightMemoryAdapter` verifies both connectivity and API-key authentication by calling `client.get_bank_config(bank_id=self.bank_id)`. It does not report `hindsight_live` merely because an HTTP server responds. Verified adapters are cached with a short TTL (`300s` live, `30s` fallback).
2. **Async-Safe Execution** — `hindsight-client==1.3.3` sync wrappers call `loop.run_until_complete()`, which conflicts with FastAPI's async lifespan and `async def` routes. `_call_sdk()` automatically runs remote calls inside a short-lived worker thread with a closed-after-use client whenever an asyncio event loop is already running.
3. **Operations**:
   - **`retain()`** — Writes the memory to local SQLite first, then calls `client.retain(bank_id=..., content=..., tags=...)`. Marks `adapter_source="hindsight"` on success; keeps the local copy on failure.
   - **`recall()`** — Calls `client.recall(bank_id=..., query=..., budget="mid")`, maps SDK `RecallResult` types (`world` → `fact`, `experience` → `experience`, `observation` → `belief`), tags, `proof_count`, `scores.final`, and metadata into CloudMind's memory format.
   - **`reflect()`** — Calls `client.reflect(bank_id=..., query=..., budget="mid")` and combines the remote synthesis text with local supporting memories.
4. **SQLite Fallback** — If `HINDSIGHT_ENABLED=false`, mode is reported as `local`. If Hindsight is enabled but unreachable, returns `401`/`403`/`404`, or raises an error, mode is reported as `local_fallback` (with a masked warning log and `hindsight_auth_error` in `/api/health`). When `recall()` succeeds on an empty remote bank (`0` results), it falls back safely to SQLite memories so existing recommendations and UI views stay populated.

### Secure Configuration

- Use `HINDSIGHT_BASE_URL=https://api.hindsight.ai` (Hindsight AI's Cloud endpoint; legacy `api.hindsight.vectorize.io` is also reachable).
- Store `HINDSIGHT_API_KEY` only in `backend/.env` locally (gitignored) or in Render's **Environment** panel (`sync: false` in `render.yaml`). Never place it in frontend `VITE_*` variables or commit it to Git.

---

## Deployment

### Backend on Render

`render.yaml` defines a native Python web service Blueprint:

- **Root Directory:** `backend`
- **Python Version:** `PYTHON_VERSION=3.12.11` (Render reads `PYTHON_VERSION` or `.python-version`, not `runtime.txt`)
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path:** `/api/health`
- **Environment Variables:** Configure `APP_ENV=production`, `CORS_ORIGINS=<exact Vercel URL>`, `LLM_PROVIDER`, `LLM_API_KEY` (secret), `LLM_MODEL`, `LLM_BASE_URL`, `HINDSIGHT_ENABLED`, `HINDSIGHT_BASE_URL=https://api.hindsight.ai`, `HINDSIGHT_API_KEY` (secret), and `HINDSIGHT_BANK_ID=cloudmind-finops-prod`.

### Frontend on Vercel

- **Root Directory:** `frontend` (uses `frontend/vercel.json`, which rewrites SPA routes while excluding `/api/*` so misconfigured API calls return 404 rather than HTML)
- **Framework Preset:** Vite
- **Build Command:** `npm run build` (output directory: `dist`)
- **Environment Variable:** Set `VITE_API_URL=https://cloudmind-ai-mycd.onrender.com` (no trailing slash) for Production, then **redeploy** so Vite bakes the value into the bundle.

### Recommended Deployment Order & Verification

1. Deploy backend on Render and confirm `GET https://<render-url>/api/health` returns JSON with `"status": "ok"`.
2. Deploy frontend on Vercel with **Root Directory** = `frontend` and `VITE_API_URL` set to the Render URL.
3. Update `CORS_ORIGINS` on Render to the exact Vercel URL (no trailing slash) and redeploy.
4. Open the Vercel URL in an incognito window and verify Dashboard Overview loads JSON KPIs and the sidebar displays the active Memory and LLM modes.

### Docker Fallback (Backend)

`backend/Dockerfile` provides a `python:3.12-slim` non-root container bound to `0.0.0.0:${PORT:-8000}`:

```bash
docker build -t cloudmind-backend ./backend
docker run -p 8000:8000 -e PORT=8000 -e CORS_ORIGINS=http://localhost:5173 cloudmind-backend
```

*(Note: Docker build/run has not been verified locally in this environment because Docker is not installed.)*

---

## Testing

Install development dependencies (includes `backend/requirements.txt` and `pytest==9.2.0`):

```powershell
pip install -r backend\requirements-dev.txt
python -m pytest -q
```

`pytest.ini` configures `testpaths = backend/tests` and `pythonpath = backend`, so `pytest` works from both the repository root and `backend/`.

- `backend/tests/test_api.py` (8 tests) — Deterministic cost math, health/overview, generalization and suppression on seeded data, clarification persistence, decision extraction and constraint expiry, outcome caution updates, memory recall/reflect, and 4-week simulation comparison.
- `backend/tests/test_deploy_readiness.py` (11 tests) — Zero-env defaults, Hindsight unreachable fallback, missing-key LLM fallback, invalid env validation, CORS wildcard stripping, startup re-seeding with matching `HINDSIGHT_BANK_ID`, simulation determinism and corrupt-JSON recovery, secret masking, Hindsight 401 auth rejection, mocked `retain`/`recall`/`reflect` mapping and fallbacks, and Groq provider validation.

**Verified test result (Python 3.14.10):** `19 passed, 1 warning` (`StarletteDeprecationWarning` from FastAPI's `TestClient` using `httpx`).

**Frontend production build check:**

```powershell
cd frontend
npm ci
npm run build
```

Verified clean build outputting `dist/index.html`, CSS, and JS bundles via Vite `5.4.21`.

**Verified precomputed 4-week simulation totals (synthetic data, seed `42`):**

| Metric | Memory OFF | Memory ON |
|---|---|---|
| Repeated Recommendations | 8 | 0 |
| Repeated Rejections | 6 | 0 |
| Accepted Recommendations | 2 | 4 |
| Estimated Monthly Savings (Synthetic) | \$384 | \$1,658 |
| Constraints Identified | 0 | 4 |
| Targeted Questions Asked | 0 | 2 |

---

## Security Considerations

- **Secrets Management:** Real API keys belong exclusively in gitignored `.env` files locally or platform secret managers (Render Environment). `backend/app/config.py` masks secret values in logs via `mask_secret()`.
- **No Frontend Secrets:** Only `VITE_API_URL` is exposed to the browser bundle. LLM and Hindsight keys stay strictly server-side.
- **CORS Hardening:** `allow_credentials=True` is never paired with wildcard `*`. `config.py` strips `*`, trims whitespace and trailing slashes, and falls back to explicit localhost origins when empty.
- **Git Hygiene:** `.gitignore` excludes `.env`, `.env.*` (except `!.env.example`), `backend/venv/`, `venv/`, `node_modules/`, `frontend/dist/`, `*.db`, `*.sqlite`, `*.sqlite3`, `*.log`, and Python caches.
- **Safe Database Path Handling:** `database.py` validates write access before opening SQLite and falls back to the OS temp directory if the target directory is read-only.
- **No User Authentication Yet:** Public endpoints (including `POST /api/reset-demo`, `DELETE /api/constraints/{id}`, and decision mutations) currently have no auth layer — suitable for demonstration, not unauthenticated production multi-tenant use.

---

## Limitations and Future Enhancements

### Current Limitations

- **Synthetic cloud data:** Resources, utilization metrics, costs, and simulation curves are seeded synthetic data — not live AWS/GCP/Azure billing or CloudWatch telemetry.
- **Ephemeral SQLite on free hosting:** Render free tier sleeps after inactivity (cold start latency) and resets local disk on redeploy/restart; user-entered data is re-seeded cleanly on boot but not persisted across restarts.
- **No authentication or RBAC:** All API endpoints are open without user accounts or team-level access control.
- **Hindsight Cloud empty-bank startup:** While the remote bank has no retained memories yet, `recall()` falls back to local SQLite seeded memories; `reflect()` queries Hindsight Cloud directly.
- **Single-page state / no automated frontend E2E tests:** Frontend verification currently covers `npm ci` + `npm run build` and API smoke tests, not headless browser E2E tests.

### Planned Enhancements (Not Yet Implemented)

- Live read-only cloud provider connectors (AWS Cost Explorer / CloudWatch, GCP Billing, Azure Cost Management).
- Persistent managed database (PostgreSQL) instead of local SQLite for multi-instance production deployments.
- User authentication, team workspaces, and role-based access control.
- Automated syncing of initial operational facts/decisions into Hindsight Cloud on bank initialization.
- Code splitting for the Vite bundle (currently triggers a >500 kB chunk warning from Recharts) and Playwright/Vitest UI tests.
- Notification integrations (Slack / Jira approval flows) and scheduled background scans.

---

## Contributing

1. Fork the repository and create a feature branch from `main` (e.g., `git checkout -b feat/your-feature`).
2. Keep changes focused, preserve existing behavior, and avoid committing `.env`, `*.db`, `node_modules/`, or virtual environments.
3. Add or update tests in `backend/tests/` for backend changes and run:
   ```powershell
   python -m pytest -q
   ```
   For frontend changes, run `npm run build` inside `frontend/`.
4. Open a pull request describing the problem, solution, and verification steps performed.

---

## License

No `LICENSE` file is currently present in this repository. All rights remain reserved by the repository owner until a license is explicitly added.

---

## Author

**Varsh2176**  
GitHub: [github.com/Varsh2176/CloudMind-AI](https://github.com/Varsh2176/CloudMind-AI)
