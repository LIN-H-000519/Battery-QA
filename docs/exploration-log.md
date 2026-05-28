# Exploration Log

## 2026-05-28 09:22

- Read task file: `LLM Algorithm Engineer.md`.
- Confirmed project target: AI battery intelligent QA system with local PDF RAG and CSV battery life prediction.
- Confirmed preferred stack:
  - React / TypeScript frontend
  - Python FastAPI backend
  - MySQL for structured storage later
  - LangChain / Chroma for RAG
  - OpenAI-compatible chat and embedding APIs

## 2026-05-28 09:30

- Confirmed `data/papers/` contains 10 PDF files.
- Repository was not initialized before implementation.
- Initialized git repository in the current project directory.
- Decided to keep API keys, MySQL credentials, uploads, and vector database files out of git.

## 2026-05-28 09:35

- Created the initial MVP scaffold:
  - FastAPI backend with health, ingest, chat, prediction, and recent-log endpoints.
  - React/TypeScript frontend with backend status, chat, CSV upload, prediction chart, and log panel.
  - `.env.example` with blank OpenAI-compatible and MySQL settings.
  - `.gitignore` for local secrets, caches, uploads, and vectorstore files.

## 2026-05-28 09:45

- Created `.venv` with the user-specified Python executable:
  - `C:\Users\10919\AppData\Local\Programs\Python\Python311\python.exe`
  - Verified runtime: Python 3.11.5.
- Installed backend dependencies from `backend/requirements.txt` inside `.venv`.

## 2026-05-28 10:40

- Downloaded and extracted portable Node.js 22 from the official Node.js release directory:
  - Version: `v22.22.3`
  - Location: `.tools/node-v22.22.3-win-x64/`
- Added `.tools/` to `.gitignore` so the local runtime is not committed.
- Installed frontend dependencies with Node 22 and generated `frontend/package-lock.json`.
- Fixed Vite TypeScript env typing with `frontend/src/vite-env.d.ts`.
- Ran `npm run build` successfully.
- Ran backend tests with `.venv`: `4 passed`.
- Started FastAPI on `http://127.0.0.1:8000` and verified `/api/health`.
- Started Vite on `http://127.0.0.1:5173` and verified the page returns HTTP 200.
- Tested `/api/predict` with a temporary CSV. Adjusted the default prediction horizon so the demo curve extrapolates to nearby future cycles instead of an unrealistic long range.

## 2026-05-28 10:55

- Added separate chat and embedding provider settings:
  - `OPENAI_*` for the DeepSeek chat model.
  - `EMBEDDING_*` for the GLM embedding endpoint.
- Created local `.env` with user-provided credentials. This file is ignored by git.
- Updated tests so they do not call external LLM or embedding APIs even when `.env` exists.
- Verified local config loading:
  - `llm_ready=True`
  - `embedding_ready=True`
- Direct `curl` checks showed both provider endpoints are reachable without Clash proxy.
- Clash proxy on the detected local port caused TLS handshake failure for these API endpoints, so the backend now creates OpenAI-compatible clients with `httpx.Client(trust_env=False)`.
- Verified LangChain embedding call with a short input. Returned embedding dimension: 2048.
- Verified LangChain chat call with a short prompt. Returned: `OK`.
- Restarted FastAPI and confirmed `/api/health` reports both LLM and embedding configured.
- Did not run full 10-PDF ingestion yet to avoid consuming embedding quota without explicit confirmation.

## Next

- Fill `.env` with a real OpenAI-compatible chat model and embedding model.
- Run document ingestion after embedding configuration is available.
- Replace in-memory logs with MySQL persistence after schema decisions are finalized.
