# Architecture

## Overview

The system is split into a React frontend and a FastAPI backend. The backend owns document ingestion, retrieval, LLM calls, CSV parsing, and prediction. The frontend only renders data returned by backend APIs, so the interview demo can show real interface activity instead of static mock data.

## Backend Flow

1. `GET /api/health` scans local PDF count and reports configuration status.
2. `POST /api/documents/ingest` loads PDFs from `data/papers/`, splits pages into chunks, embeds chunks, and persists them as `documents.json` plus `embeddings.npy`.
3. `POST /api/chat` embeds the question, retrieves relevant chunks with local cosine similarity, builds a grounded prompt, and calls an OpenAI-compatible chat model.
4. `POST /api/predict` accepts a CSV with cycle and SOH columns, fits a simple deterministic degradation baseline, and returns future SOH points.
5. `GET /api/logs/recent` exposes recent backend actions for the interview demo.

## Configuration

Real secrets are not committed. Copy `.env.example` to `.env` and fill the OpenAI-compatible and MySQL settings when ready. Chat and embedding providers can be different by setting `OPENAI_*` for chat and `EMBEDDING_*` for retrieval.

## Persistence

The MVP stores vector data in `storage/vectorstore/` and keeps demo logs in memory. MySQL configuration is reserved for the next stage, where document metadata, chunk metadata, question logs, and prediction records can be persisted.

Chroma was initially tested, but its local HNSW index failed to read back reliably in this Windows/synced-folder environment. The MVP now uses a direct local NumPy store so the interview demo can depend on transparent, inspectable files.
