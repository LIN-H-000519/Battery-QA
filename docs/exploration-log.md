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

## 2026-05-28 11:18

- Started full 10-PDF ingestion after user confirmation.
- First attempt failed with provider error:
  - `input数组最大不得超过64条`
- Root cause: `GLM-Embedding-3` limits one embedding request to at most 64 input texts, while the default LangChain embedding batch was larger.
- Updated `OpenAIEmbeddings` with `chunk_size=64`.
- Second attempt embedded all chunks, but Chroma persisted an incomplete HNSW index and failed on readback:
  - `Error loading hnsw index`
- Updated vectorstore writes to add documents in batches of 64 instead of one large Chroma write.
- Planned rebuild: clear generated files under `storage/vectorstore/` while preserving `.gitkeep`, then run ingestion again.

## 2026-05-28 11:53

- Replaced Chroma persistence with a direct local vector store:
  - `storage/vectorstore/documents.json`
  - `storage/vectorstore/embeddings.npy`
- Rebuilt the vector store through `POST /api/documents/ingest`.
- Result:
  - `paper_count=10`
  - `ingested_chunks=1952`
  - `embedding_dimensions=2048`
  - elapsed time about 111 seconds
- Verified RAG query through `POST /api/chat`; the response returned 5 citations with source PDF names, pages, snippets, and similarity scores.
- Final health check after restart:
  - `vectorstore_chunk_count=1952`
  - `embedding_dimensions=2048`
- Demo query used for validation:
  - `What strategies do the retrieved papers mention for lithium dendrite inhibition or elimination? Answer in English with citations.`
  - Returned 5 citations across multiple local PDF files.

## 2026-05-28 12:10

- Investigated poor RAG answer quality for dendrite inhibition/elimination.
- Root cause: pure embedding retrieval returned high-scoring but irrelevant chunks; top results did not contain `dendrite`, `inhibit`, or `eliminate`.
- Added a failing ranking test first, then implemented hybrid retrieval:
  - embedding cosine score
  - keyword/domain synonym boost for terms such as dendrite, inhibition, elimination, suppression, SEI, and safety
- Repaired mojibake Chinese prompt literals in `rag_service.py`.
- Re-tested the dendrite query. Retrieval now surfaces directly relevant chunks, and `/api/chat` answers with concrete strategies and citations.

## Next

- Fill `.env` with a real OpenAI-compatible chat model and embedding model.
- Run document ingestion after embedding configuration is available.
- Replace in-memory logs with MySQL persistence after schema decisions are finalized.
