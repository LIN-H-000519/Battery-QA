# Architecture

## Overview

The system is split into a React frontend and a FastAPI backend. The backend owns document ingestion, retrieval, LLM calls, CSV parsing, prediction, and MySQL persistence. The frontend only renders data returned by backend APIs, so the interview demo can show real interface activity instead of static mock data.

The RAG flow uses LangChain components: `PyPDFLoader`, `RecursiveCharacterTextSplitter`, `OpenAIEmbeddings`, and `ChatOpenAI`. It does not use LangGraph yet; this MVP is a direct RAG pipeline rather than a multi-step LangGraph agent.

## Backend Flow

1. `GET /api/health` scans local PDF count, vectorstore stats, model configuration, and optional MySQL availability.
2. `GET /api/documents/status` reports PDF inventory and local vectorstore files.
3. `POST /api/documents/ingest` loads PDFs from `data/papers/`, splits pages into chunks, embeds chunks, and persists them as `documents.json` plus `embeddings.npy`.
4. `POST /api/documents/search` embeds the question and returns Top-K chunks, expanded query terms, route scores, file names, page numbers, and snippets without calling the LLM.
5. `POST /api/chat` embeds the question, retrieves relevant chunks through Dense cosine, local BM25, and domain keyword routes, fuses them with reciprocal rank fusion, builds a grounded prompt, and calls an OpenAI-compatible chat model.
6. `POST /api/predict` accepts a CSV with cycle and SOH columns, normalizes SOH ratio inputs, applies the Task 1 SOH algorithm (Hampel filtering, Savitzky-Golay smoothing, and a constrained semi-empirical degradation model), and returns future SOH points plus MAE/RMSE/R² and an 80% SOH EOL estimate.
7. `GET /api/logs/recent` exposes recent backend actions for the interview demo.
8. `GET /api/database/summary` exposes MySQL status, table counts, recent chat records, and recent prediction records for the right-side demo panel.

## Configuration

Real secrets are not committed. Copy `.env.example` to `.env` and fill the OpenAI-compatible and MySQL settings when ready. Chat and embedding providers can be different by setting `OPENAI_*` for chat and `EMBEDDING_*` for retrieval.

## Persistence

The MVP stores vector data in `storage/vectorstore/`. When MySQL is configured, it creates minimal tables for system events, chat records, prediction records, and ingest runs. When MySQL is blank or unavailable, the backend keeps working with in-memory logs so the demo remains runnable.

Chroma was initially tested, but its local HNSW index failed to read back reliably in this Windows/synced-folder environment. The MVP now uses a direct local NumPy store so the interview demo can depend on transparent, inspectable files.

## Retrieval Quality

The current retrieval layer is a lightweight hybrid system rather than pure vector search. Dense retrieval uses the configured embedding model, sparse retrieval uses a local BM25 implementation over chunk text, and a domain route boosts bilingual battery terms such as dendrite, SEI, electrolyte, solvation, lithium plating, and Coulombic efficiency. The three candidate lists are fused with reciprocal rank fusion and then packed with a per-source cap so one PDF cannot dominate all final citations.

`data/examples/retrieval_eval_questions.json` provides 30 abstract-aligned question/document pairs, with 3 questions for each local PDF. These cases are used for regression testing and interview explanation before any serious weight tuning or embedding model comparison.
