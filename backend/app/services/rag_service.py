from __future__ import annotations

import json
import math
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from app.core.config import settings


VECTORSTORE_WRITE_BATCH_SIZE = 64
DOCUMENTS_FILE = "documents.json"
EMBEDDINGS_FILE = "embeddings.npy"
KEYWORD_WEIGHT = 0.06
MAX_KEYWORD_BOOST = 0.35
DENSE_CANDIDATE_COUNT = 40
SPARSE_CANDIDATE_COUNT = 40
DOMAIN_CANDIDATE_COUNT = 20
RRF_K = 60
MAX_CHUNKS_PER_SOURCE = 2

COMMON_QUERY_TERMS = {
    "what",
    "which",
    "where",
    "when",
    "why",
    "how",
    "are",
    "the",
    "for",
    "and",
    "with",
    "from",
    "that",
    "this",
    "these",
    "those",
    "mention",
    "mentioned",
    "retrieved",
    "papers",
    "paper",
    "literature",
    "answer",
    "english",
    "chinese",
    "citations",
}

DOMAIN_SYNONYMS = {
    "dendrite": {"dendrite", "dendrites", "dendritic"},
    "inhibition": {"inhibit", "inhibition", "inhibiting", "suppress", "suppression", "suppressing", "prevent"},
    "elimination": {"eliminate", "elimination", "eliminating", "remove", "consume", "consuming"},
    "safety": {"safety", "safe", "short circuit", "short-circuit"},
    "sei": {"sei", "solid electrolyte interphase", "interphase"},
    "lithium plating": {"lithium plating", "plating", "deposition", "lithium deposition"},
    "lithium metal anode": {"lithium metal anode", "lithium anode", "li metal", "lithium metal"},
    "electrolyte": {"electrolyte", "electrolytes", "solvent", "solvents", "salt", "salts"},
    "solvation": {"solvation", "solvated", "solvate", "coordination", "solvation structure"},
    "coulombic efficiency": {"coulombic efficiency", "ce", "reversibility", "irreversible capacity"},
    "cycle life": {"cycle life", "cycling stability", "cycle stability", "lifetime", "capacity retention"},
    "solid electrolyte": {"solid electrolyte", "solid-state electrolyte", "solid state electrolyte", "ceramic electrolyte"},
    "high concentration electrolyte": {
        "high concentration electrolyte",
        "high-concentration electrolyte",
        "concentrated electrolyte",
        "localized high concentration electrolyte",
        "localized high-concentration electrolyte",
        "lhce",
    },
    "interface": {"interface", "interfacial", "interphase", "passivation layer"},
}

CHINESE_QUERY_SYNONYMS = {
    "枝晶": "dendrite",
    "锂枝晶": "dendrite",
    "抑制": "inhibition",
    "消除": "elimination",
    "安全": "safety",
    "短路": "safety",
    "sei": "sei",
    "SEI": "sei",
    "界面": "interface",
    "界面膜": "sei",
    "固态电解质界面": "sei",
    "析锂": "lithium plating",
    "镀锂": "lithium plating",
    "锂沉积": "lithium plating",
    "锂金属负极": "lithium metal anode",
    "锂负极": "lithium metal anode",
    "锂金属": "lithium metal anode",
    "电解液": "electrolyte",
    "溶剂": "electrolyte",
    "锂盐": "electrolyte",
    "溶剂化": "solvation",
    "配位": "solvation",
    "库伦效率": "coulombic efficiency",
    "库仑效率": "coulombic efficiency",
    "循环寿命": "cycle life",
    "寿命": "cycle life",
    "容量保持": "cycle life",
    "固态电解质": "solid electrolyte",
    "固体电解质": "solid electrolyte",
    "高浓度电解液": "high concentration electrolyte",
    "局部高浓度电解液": "high concentration electrolyte",
}


class RagConfigurationError(RuntimeError):
    pass


@dataclass(frozen=True)
class RetrievedChunk:
    page_content: str
    metadata: dict[str, Any]
    score: float
    dense_score: float = 0.0
    sparse_score: float = 0.0
    domain_score: float = 0.0
    rrf_score: float = 0.0
    routes: tuple[str, ...] = ()


def _require_embedding_config() -> None:
    if not settings.embedding_ready:
        raise RagConfigurationError(
            "Embedding is not configured. Fill EMBEDDING_API_KEY, EMBEDDING_BASE_URL, and EMBEDDING_MODEL in .env."
        )


def _require_llm_config() -> None:
    if not settings.llm_ready:
        raise RagConfigurationError(
            "Chat LLM is not configured. Fill OPENAI_API_KEY, OPENAI_BASE_URL, and CHAT_MODEL in .env."
        )


def _documents_path() -> Path:
    return settings.vectorstore_dir / DOCUMENTS_FILE


def _embeddings_path() -> Path:
    return settings.vectorstore_dir / EMBEDDINGS_FILE


def _embeddings():
    import httpx
    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(
        api_key=settings.embedding_api_key,
        base_url=settings.embedding_base_url,
        model=settings.embedding_model,
        chunk_size=64,
        http_client=httpx.Client(trust_env=False, timeout=60),
    )


def _normalize_matrix(values: list[list[float]]) -> np.ndarray:
    matrix = np.asarray(values, dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1
    return matrix / norms


def _write_vectorstore(documents: list[dict[str, Any]], embeddings: np.ndarray) -> None:
    settings.vectorstore_dir.mkdir(parents=True, exist_ok=True)
    documents_tmp = _documents_path().with_suffix(".json.tmp")
    embeddings_tmp = _embeddings_path().with_suffix(".npy.tmp")

    documents_tmp.write_text(json.dumps(documents, ensure_ascii=False, indent=2), encoding="utf-8")
    with embeddings_tmp.open("wb") as handle:
        np.save(handle, embeddings)

    os.replace(documents_tmp, _documents_path())
    os.replace(embeddings_tmp, _embeddings_path())


def _read_vectorstore() -> tuple[list[dict[str, Any]], np.ndarray]:
    if not _documents_path().exists() or not _embeddings_path().exists():
        return [], np.empty((0, 0), dtype=np.float32)

    documents = json.loads(_documents_path().read_text(encoding="utf-8"))
    embeddings = np.load(_embeddings_path())
    if len(documents) != embeddings.shape[0]:
        raise RuntimeError("Vectorstore documents and embeddings are out of sync.")
    return documents, embeddings


def _expanded_query_terms(question: str) -> set[str]:
    terms = {
        token
        for token in re.findall(r"[a-zA-Z][a-zA-Z0-9+-]*", question.lower())
        if len(token) >= 3 and token not in COMMON_QUERY_TERMS
    }

    for chinese_term, synonym_key in CHINESE_QUERY_SYNONYMS.items():
        if chinese_term in question and synonym_key in DOMAIN_SYNONYMS:
            terms.add(synonym_key)
            terms.update(DOMAIN_SYNONYMS[synonym_key])

    for key, synonyms in DOMAIN_SYNONYMS.items():
        if key in terms or terms.intersection(synonyms):
            terms.update(synonyms)
    return terms


def _tokenize(text: str) -> list[str]:
    normalized = text.lower().replace("-", " ")
    return [
        token
        for token in re.findall(r"[a-zA-Z][a-zA-Z0-9+]*|\d+", normalized)
        if len(token) >= 2 and token not in COMMON_QUERY_TERMS
    ]


def _query_tokens(question: str) -> list[str]:
    expanded = " ".join(sorted(_expanded_query_terms(question)))
    return _tokenize(f"{question} {expanded}")


def _keyword_score(question: str, text: str) -> float:
    terms = _expanded_query_terms(question)
    if not terms:
        return 0.0

    lowered = text.lower()
    score = 0.0
    for term in terms:
        count = lowered.count(term)
        if count:
            score += 1.0 + min(count - 1, 3) * 0.25
    return score


def _bm25_scores(documents: list[dict[str, Any]], question: str) -> np.ndarray:
    query_tokens = _query_tokens(question)
    if not query_tokens or not documents:
        return np.zeros(len(documents), dtype=np.float32)

    tokenized_documents = [_tokenize(document["page_content"]) for document in documents]
    document_lengths = np.asarray([len(tokens) for tokens in tokenized_documents], dtype=np.float32)
    avgdl = float(document_lengths.mean()) if document_lengths.size else 0.0
    if avgdl == 0.0:
        return np.zeros(len(documents), dtype=np.float32)

    query_terms = sorted(set(query_tokens))
    doc_freqs: dict[str, int] = {term: 0 for term in query_terms}
    term_counts_by_doc = []
    for tokens in tokenized_documents:
        counts: dict[str, int] = {}
        token_set = set(tokens)
        for term in query_terms:
            if term in token_set:
                doc_freqs[term] += 1
        for token in tokens:
            if token in doc_freqs:
                counts[token] = counts.get(token, 0) + 1
        term_counts_by_doc.append(counts)

    scores = np.zeros(len(documents), dtype=np.float32)
    total_docs = len(documents)
    k1 = 1.5
    b = 0.75
    for index, counts in enumerate(term_counts_by_doc):
        doc_length = float(document_lengths[index])
        for term, tf in counts.items():
            df = doc_freqs.get(term, 0)
            if not df:
                continue
            idf = math.log(1 + (total_docs - df + 0.5) / (df + 0.5))
            denominator = tf + k1 * (1 - b + b * doc_length / avgdl)
            scores[index] += idf * (tf * (k1 + 1)) / denominator
    return scores


def _route_ranks(scores: np.ndarray, limit: int, minimum_score: float = 0.0) -> dict[int, int]:
    if scores.size == 0:
        return {}
    ordered = np.argsort(scores)[::-1]
    ranks: dict[int, int] = {}
    for rank, index in enumerate(ordered[:limit], start=1):
        if float(scores[index]) <= minimum_score:
            continue
        ranks[int(index)] = rank
    return ranks


def _balance_by_source(ranked: list[RetrievedChunk], k: int) -> list[RetrievedChunk]:
    selected: list[RetrievedChunk] = []
    source_counts: dict[str, int] = {}
    deferred: list[RetrievedChunk] = []
    for chunk in ranked:
        source = chunk.metadata.get("file_name") or chunk.metadata.get("source_file") or chunk.metadata.get("source") or "unknown"
        if source_counts.get(source, 0) < MAX_CHUNKS_PER_SOURCE:
            selected.append(chunk)
            source_counts[source] = source_counts.get(source, 0) + 1
        else:
            deferred.append(chunk)
        if len(selected) == k:
            return selected

    for chunk in deferred:
        if len(selected) == k:
            break
        selected.append(chunk)
    return selected


def _rank_documents(
    documents: list[dict[str, Any]],
    vector_scores: np.ndarray,
    question: str,
    k: int,
) -> list[RetrievedChunk]:
    if not documents:
        return []

    dense_ranks = _route_ranks(vector_scores, DENSE_CANDIDATE_COUNT)
    sparse_scores = _bm25_scores(documents, question)
    sparse_ranks = _route_ranks(sparse_scores, SPARSE_CANDIDATE_COUNT, minimum_score=0.0)
    domain_scores = np.asarray([_keyword_score(question, document["page_content"]) for document in documents], dtype=np.float32)
    domain_ranks = _route_ranks(domain_scores, DOMAIN_CANDIDATE_COUNT, minimum_score=0.0)

    candidates = set(dense_ranks) | set(sparse_ranks) | set(domain_ranks)
    ranked: list[RetrievedChunk] = []
    for index, document in enumerate(documents):
        if index not in candidates:
            continue
        routes = []
        rrf_score = 0.0
        if index in dense_ranks:
            routes.append("Dense")
            rrf_score += 1 / (RRF_K + dense_ranks[index])
        if index in sparse_ranks:
            routes.append("BM25")
            rrf_score += 1 / (RRF_K + sparse_ranks[index])
        if index in domain_ranks:
            routes.append("Domain")
            rrf_score += 1 / (RRF_K + domain_ranks[index])
        domain_boost = min(float(domain_scores[index]) * KEYWORD_WEIGHT, MAX_KEYWORD_BOOST)
        final_score = rrf_score + domain_boost
        ranked.append(
            RetrievedChunk(
                page_content=document["page_content"],
                metadata={**document["metadata"], "chunk_id": document.get("id")},
                score=float(final_score),
                dense_score=float(vector_scores[index]),
                sparse_score=float(sparse_scores[index]),
                domain_score=float(domain_scores[index]),
                rrf_score=float(rrf_score),
                routes=tuple(routes),
            )
        )
    ranked.sort(key=lambda item: item.score, reverse=True)
    return _balance_by_source(ranked, k)


def _clean_page_text(text: str) -> str:
    lines = []
    for line in text.splitlines():
        stripped = re.sub(r"\s+", " ", line).strip()
        if not stripped:
            continue
        if re.fullmatch(r"\d+", stripped):
            continue
        if stripped.lower().startswith(("copyright", "journal of", "available online")):
            continue
        lines.append(stripped)
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n\s*references\s*\n.*", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    return cleaned.strip()


def ingest_documents() -> dict[str, Any]:
    _require_embedding_config()

    from langchain_community.document_loaders import PyPDFLoader
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    from app.services.document_service import list_pdf_files

    pdf_files = list_pdf_files()
    if not pdf_files:
        return {"ingested_chunks": 0, "paper_count": 0, "message": "No PDF files found."}

    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=180)
    chunks = []
    for pdf_path in pdf_files:
        loader = PyPDFLoader(str(pdf_path))
        pages = loader.load()
        for page in pages:
            page.page_content = _clean_page_text(page.page_content)
            page.metadata["paper_id"] = pdf_path.stem
            page.metadata["paper_title"] = pdf_path.stem.replace("_", " ").replace("-", " ")
            page.metadata["file_name"] = pdf_path.name
            page.metadata["source_file"] = pdf_path.name
        chunks.extend(splitter.split_documents(pages))

    documents = []
    texts = []
    for index, chunk in enumerate(chunks):
        if len(chunk.page_content.strip()) < 180:
            continue
        chunk_id = f"{chunk.metadata.get('paper_id', 'paper')}:p{chunk.metadata.get('page', 0)}:c{index}"
        metadata = {
            **chunk.metadata,
            "chunk_index": index,
            "source_file": chunk.metadata.get("source_file") or chunk.metadata.get("file_name"),
        }
        documents.append(
            {
                "id": chunk_id,
                "page_content": chunk.page_content,
                "metadata": metadata,
            }
        )
        texts.append(chunk.page_content)

    embedding_client = _embeddings()
    embedding_values: list[list[float]] = []
    for start in range(0, len(texts), VECTORSTORE_WRITE_BATCH_SIZE):
        end = start + VECTORSTORE_WRITE_BATCH_SIZE
        embedding_values.extend(embedding_client.embed_documents(texts[start:end]))

    matrix = _normalize_matrix(embedding_values)
    _write_vectorstore(documents, matrix)

    return {
        "ingested_chunks": len(chunks),
        "paper_count": len(pdf_files),
        "vectorstore_dir": str(settings.vectorstore_dir),
        "vectorstore_files": [DOCUMENTS_FILE, EMBEDDINGS_FILE],
    }


def _similarity_search(question: str, k: int) -> list[RetrievedChunk]:
    documents, matrix = _read_vectorstore()
    if not documents:
        return []

    query_embedding = _normalize_matrix([_embeddings().embed_query(question)])[0]
    scores = matrix @ query_embedding
    return _rank_documents(documents, scores, question, k)


def _citation_payload(docs: list[RetrievedChunk], question: str = "") -> list[dict[str, Any]]:
    expanded_terms = _expanded_query_terms(question) if question else set()
    citations = []
    for index, doc in enumerate(docs, start=1):
        source = doc.metadata.get("file_name") or doc.metadata.get("source") or "unknown"
        page = doc.metadata.get("page")
        snippet = doc.page_content[:520]
        matched_terms = sorted(
            term
            for term in expanded_terms
            if len(term) >= 3 and term.lower() in snippet.lower()
        )
        citations.append(
            {
                "id": f"[{index}]",
                "chunk_id": doc.metadata.get("chunk_id"),
                "file_name": source,
                "page": page,
                "score": round(doc.score, 6),
                "dense_score": round(doc.dense_score, 6),
                "sparse_score": round(doc.sparse_score, 6),
                "domain_score": round(doc.domain_score, 6),
                "rrf_score": round(doc.rrf_score, 6),
                "routes": list(doc.routes),
                "matched_terms": matched_terms[:12],
                "snippet": snippet,
            }
        )
    return citations


def search_documents(question: str, k: int = 5) -> dict[str, Any]:
    _require_embedding_config()
    docs = _similarity_search(question, k=k)
    return {
        "question": question,
        "expanded_terms": sorted(_expanded_query_terms(question)),
        "search_strategy": {
            "dense_top_k": DENSE_CANDIDATE_COUNT,
            "sparse_top_k": SPARSE_CANDIDATE_COUNT,
            "domain_top_k": DOMAIN_CANDIDATE_COUNT,
            "fusion": "reciprocal_rank_fusion",
            "context_max_chunks_per_source": MAX_CHUNKS_PER_SOURCE,
        },
        "results": _citation_payload(docs, question),
    }


def answer_question(question: str, k: int = 5) -> dict[str, Any]:
    _require_embedding_config()
    _require_llm_config()

    import httpx
    from langchain_openai import ChatOpenAI

    docs = _similarity_search(question, k=k)
    if not docs:
        return {
            "answer": "没有检索到足够相关的本地文献片段。请先导入 PDF 文献后再提问。",
            "citations": [],
            "retrieved_chunks": [],
        }

    context_blocks = []
    for index, doc in enumerate(docs, start=1):
        source = doc.metadata.get("file_name") or doc.metadata.get("source") or "unknown"
        page = doc.metadata.get("page")
        citation_id = f"[{index}]"
        context_blocks.append(f"{citation_id} Source: {source}, page: {page}\n{doc.page_content}")
    citations = _citation_payload(docs, question)

    prompt = (
        "你是电池领域文献问答助手。只允许基于给定文献片段回答。"
        "如果文献不足以支持结论，请明确说明。回答中必须用 [1]、[2] 这样的编号引用来源。"
        "优先提炼与用户问题直接相关的机制、材料、结构或实验条件；不要因为片段包含背景内容就忽略其中的直接证据。\n\n"
        f"用户问题：{question}\n\n"
        "本地文献片段：\n"
        + "\n\n".join(context_blocks)
    )
    llm = ChatOpenAI(
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        model=settings.chat_model,
        temperature=0.2,
        http_client=httpx.Client(trust_env=False, timeout=60),
    )
    response = llm.invoke(prompt)

    return {
        "answer": response.content,
        "citations": citations,
        "retrieved_chunks": citations,
    }


def vectorstore_stats() -> dict[str, Any]:
    documents, matrix = _read_vectorstore()
    return {
        "chunk_count": len(documents),
        "embedding_dimensions": int(matrix.shape[1]) if matrix.size else 0,
        "documents_file": str(_documents_path()),
        "embeddings_file": str(_embeddings_path()),
    }
