# BYTEFORGE

**Disaster Relief Shelter Coordination & Flood-Safe Route Navigator**

BYTEFORGE is a decoupled web application designed to coordinate emergency shelter capacity and compute flood-safe evacuation routes using graph search algorithms.

## Planned Technology Stack

| Layer | Technology | Purpose |
| --- | --- | --- |
| Frontend | React + Vite | Operator and responder UI |
| Backend | Python + FastAPI | REST API and routing engine |
| Mapping *(upcoming)* | Leaflet + OpenStreetMap | Interactive shelter and hazard map |
| Routing *(upcoming)* | Dijkstra & A\* | Flood-aware shortest/safest path computation |
| Database | SQLite | Initial persistent storage for shelters, road graphs, and alerts |
| Offline Support *(upcoming)* | IndexedDB | Client-side caching for low-connectivity conditions |

> **Current Milestone Status:** Base project architecture, decoupled frontend/backend setup, SQLite connectivity check (`GET /api/health`), and test scaffolding are implemented. Map rendering, offline IndexedDB sync, and Dijkstra/A\* routing endpoints are intentionally not implemented yet.

## Project Structure

```text
BYTEFORGE-/
├── .gitignore
├── README.md
├── backend/
│   ├── .env.example
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py              # FastAPI app factory, CORS, SQLite startup init
│   │   ├── api/
│   │   │   └── routes/
│   │   │       └── health.py    # GET /api/health (verifies SQLite via SELECT 1)
│   │   ├── core/
│   │   │   └── config.py        # Environment-backed configuration
│   │   ├── db/
│   │   │   └── database.py      # SQLite connection management & health check
│   │   ├── models/              # Database models (upcoming)
│   │   ├── schemas/             # Pydantic request/response schemas (upcoming)
│   │   └── services/            # Routing (Dijkstra/A*) & shelter logic (upcoming)
│   └── tests/
│       └── test_health.py       # Pytest suite for /api/health
└── frontend/
    ├── .env.example
    ├── index.html
    ├── package.json
    ├── vite.config.js           # Dev proxy (/api -> http://127.0.0.1:8000)
    └── src/
        ├── App.jsx              # Application shell with live /api/health check
        ├── api/
        │   └── client.js        # Fetch client for backend endpoints
        ├── components/          # Reusable UI components (upcoming)
        ├── pages/               # Route views (upcoming)
        ├── services/            # Offline IndexedDB & sync services (upcoming)
        └── utils/               # Shared frontend helpers (upcoming)
```

## Architecture & Integration

- **Frontend (`http://localhost:5173`)**: Built with React and Vite. During local development, `vite.config.js` proxies `/api/*` requests to `http://127.0.0.1:8000`. You can override this by copying `frontend/.env.example` to `frontend/.env` and setting `VITE_API_BASE_URL`.
- **Backend (`http://127.0.0.1:8000`)**: Built with FastAPI. On startup, `init_database()` initializes the SQLite database file (`backend/data/byteforge.db` by default, configurable via `DATABASE_PATH`). CORS is configured via `CORS_ORIGINS`.
- **Health Verification**: `GET /api/health` runs `SELECT 1` against SQLite and returns `200 OK` when connected or `503 Service Unavailable` on database errors.

## Local Setup

### Prerequisites

- Node.js 20+ and npm
- Python 3.11+

### 1. Backend Setup (FastAPI)

From the repository root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Interactive API docs will be available at `http://127.0.0.1:8000/docs` and the health endpoint at `http://127.0.0.1:8000/api/health`.

### 2. Frontend Setup (React + Vite)

In a separate terminal from the repository root:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. The UI queries `/api/health` and displays the live status returned by the FastAPI backend and SQLite database.

## Testing & Quality Checks

### Backend Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

### Frontend Lint & Production Build

```powershell
cd frontend
npm run lint
npm run build
```
