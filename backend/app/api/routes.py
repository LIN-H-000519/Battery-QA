from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.db_store import database_summary, mysql_status, record_chat, record_ingest, record_prediction
from app.core.log_store import add_event, recent_events
from app.services.document_service import document_inventory
from app.services.prediction_service import PredictionInputError, predict_soh
from app.services.rag_service import (
    RagConfigurationError,
    answer_question,
    ingest_documents,
    search_documents,
    vectorstore_stats,
)


router = APIRouter()


class ChatRequest(BaseModel):
    question: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=10)


class SearchRequest(BaseModel):
    question: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)


@router.get("/health")
def health() -> dict[str, object]:
    inventory = document_inventory()
    stats = vectorstore_stats()
    db_status = mysql_status()
    payload = {
        "status": "ok",
        "paper_count": inventory["paper_count"],
        "papers_dir": inventory["papers_dir"],
        "vectorstore_chunk_count": stats["chunk_count"],
        "embedding_dimensions": stats["embedding_dimensions"],
        "llm_configured": settings.llm_ready,
        "embedding_configured": settings.embedding_ready,
        "mysql_configured": db_status["configured"],
        "mysql_available": db_status["available"],
        "mysql_message": db_status["message"],
    }
    add_event("health", "Health check completed.", payload)
    return payload


@router.get("/documents/status")
def documents_status() -> dict[str, object]:
    inventory = document_inventory()
    stats = vectorstore_stats()
    return {
        "paper_count": inventory["paper_count"],
        "papers": inventory["papers"],
        "vectorstore_chunk_count": stats["chunk_count"],
        "embedding_dimensions": stats["embedding_dimensions"],
        "documents_file": stats["documents_file"],
        "embeddings_file": stats["embeddings_file"],
    }


@router.post("/documents/ingest")
def ingest() -> dict[str, object]:
    try:
        result = ingest_documents()
    except RagConfigurationError as exc:
        add_event("ingest_config_missing", str(exc))
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    add_event("documents_ingested", "Document ingestion completed.", result)
    record_ingest(result)
    return result


@router.post("/documents/search")
def documents_search(request: SearchRequest) -> dict[str, object]:
    try:
        result = search_documents(request.question, k=request.top_k)
    except RagConfigurationError as exc:
        add_event("search_config_missing", str(exc), {"question": request.question})
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    add_event(
        "documents_searched",
        "Retrieved document chunks without LLM generation.",
        {"question": request.question, "result_count": len(result.get("results", []))},
    )
    return result


@router.post("/chat")
def chat(request: ChatRequest) -> dict[str, object]:
    try:
        result = answer_question(request.question, k=request.top_k)
    except RagConfigurationError as exc:
        add_event("chat_config_missing", str(exc), {"question": request.question})
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    add_event(
        "chat_answered",
        "Question answered from retrieved documents.",
        {"question": request.question, "citation_count": len(result.get("citations", []))},
    )
    record_chat(request.question, str(result.get("answer", "")), list(result.get("citations", [])))
    return result


@router.post("/predict")
async def predict(file: UploadFile = File(...)) -> dict[str, object]:
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a CSV file.")

    content = await file.read()
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    upload_path = settings.uploads_dir / file.filename
    upload_path.write_bytes(content)

    try:
        result = predict_soh(content, file.filename)
    except PredictionInputError as exc:
        add_event("prediction_input_error", str(exc), {"file_name": file.filename})
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    add_event(
        "prediction_completed",
        "SOH prediction completed from uploaded CSV.",
        {"file_name": file.filename, "method": result["method"], "points": len(result["predicted_points"])},
    )
    record_prediction(result)
    return result


@router.get("/logs/recent")
def logs_recent(limit: int = Query(default=20, ge=1, le=100)) -> dict[str, object]:
    return {"events": recent_events(limit)}


@router.get("/database/summary")
def database_recent(limit: int = Query(default=5, ge=1, le=20)) -> dict[str, object]:
    return database_summary(limit)
