# Battery QA

Battery QA is a full-stack demo application for battery literature question answering and SOH prediction.

The backend indexes local battery PDF papers, retrieves relevant evidence with a hybrid RAG pipeline, and generates citation-grounded answers with an OpenAI-compatible chat model. The frontend provides a React interface for asking questions, inspecting retrieval evidence, uploading CSV battery health data, and viewing backend status.

## Features

- Local PDF ingestion with LangChain PDF loading and text splitting.
- Hybrid retrieval with Dense embedding similarity, BM25 keyword retrieval, battery-domain term matching, and RRF fusion.
- Citation-grounded answers with source file names, pages, snippets, route labels, and retrieval scores.
- CSV-based battery SOH prediction using smoothing and a semi-empirical degradation model.
- Optional MySQL persistence for system events, chat records, prediction records, and ingest runs.
- React + TypeScript frontend with live backend status and prediction charts.

## Repository Layout

```text
backend/                 FastAPI backend
backend/app/services/    RAG, document, and prediction services
backend/tests/           API and retrieval tests
frontend/                React + TypeScript + Vite frontend
data/papers/             Local battery PDF corpus
data/examples/           Example retrieval questions and SOH CSV files
data/uploads/            Runtime upload directory, ignored except .gitkeep
docs/architecture.md     System architecture notes
docs/mysql-setup.md      Optional MySQL setup guide
scripts/setup_mysql.ps1  Helper script for local MySQL initialization
storage/vectorstore/     Runtime vector store directory, ignored except .gitkeep
```

## Requirements

- Python 3.11 recommended
- Node.js 20 or newer
- Optional: MySQL Server 8.x
- OpenAI-compatible chat and embedding endpoints

## Backend Setup

Create and activate a virtual environment:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Copy the environment template and fill in model credentials:

```powershell
Copy-Item .env.example .env
```

Required model fields:

```env
OPENAI_API_KEY=
OPENAI_BASE_URL=
CHAT_MODEL=
EMBEDDING_API_KEY=
EMBEDDING_BASE_URL=
EMBEDDING_MODEL=
```

Start the backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

Check health:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

## Frontend Setup

Install dependencies and start Vite:

```powershell
cd frontend
npm install
npm run dev
```

Open:

```text
http://127.0.0.1:5173
```

By default the frontend calls the backend at `http://localhost:8000`. Set `VITE_API_BASE_URL` if your backend uses a different address.

## Ingest PDF Papers

Place PDF files in:

```text
data/papers/
```

Then call the ingest endpoint:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/documents/ingest
```

The generated vector store is written to `storage/vectorstore/` and is intentionally not committed.

## SOH Prediction CSV

Upload a CSV with these columns:

```text
cycle,soh
```

Example files are available in `data/examples/`.

## Optional MySQL

The app runs without MySQL. When MySQL is configured, records are persisted in database tables instead of only being shown in memory.

Initialize a local database:

```powershell
.\scripts\setup_mysql.ps1 -WriteEnv
```

Then restart the backend and check `/api/health`. More details are in `docs/mysql-setup.md`.

## Tests

Run backend tests:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Build the frontend:

```powershell
cd frontend
npm run build
```

## Notes

- Do not commit `.env`; it is ignored by default.
- Runtime uploads, logs, frontend build output, dependencies, and vector store files are ignored.
- The PDF corpus in `data/papers/` is included so the demo can be reproduced locally.
