from __future__ import annotations

from typing import Any

from app.core.config import settings


COLLECTION_NAME = "battery_papers"


class RagConfigurationError(RuntimeError):
    pass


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


def _embeddings():
    import httpx
    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(
        api_key=settings.embedding_api_key,
        base_url=settings.embedding_base_url,
        model=settings.embedding_model,
        http_client=httpx.Client(trust_env=False, timeout=60),
    )


def _vectorstore():
    from langchain_chroma import Chroma

    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=_embeddings(),
        persist_directory=str(settings.vectorstore_dir),
    )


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
            page.metadata["paper_id"] = pdf_path.stem
            page.metadata["file_name"] = pdf_path.name
        chunks.extend(splitter.split_documents(pages))

    store = _vectorstore()
    ids = [
        f"{chunk.metadata.get('paper_id', 'paper')}:p{chunk.metadata.get('page', 0)}:c{index}"
        for index, chunk in enumerate(chunks)
    ]
    store.add_documents(chunks, ids=ids)

    return {
        "ingested_chunks": len(chunks),
        "paper_count": len(pdf_files),
        "vectorstore_dir": str(settings.vectorstore_dir),
    }


def answer_question(question: str, k: int = 5) -> dict[str, Any]:
    _require_embedding_config()
    _require_llm_config()

    import httpx
    from langchain_openai import ChatOpenAI

    store = _vectorstore()
    docs = store.similarity_search(question, k=k)
    if not docs:
        return {
            "answer": "没有检索到足够相关的本地文献片段。请先导入 PDF 文献后再提问。",
            "citations": [],
            "retrieved_chunks": [],
        }

    context_blocks = []
    citations = []
    for index, doc in enumerate(docs, start=1):
        source = doc.metadata.get("file_name") or doc.metadata.get("source") or "unknown"
        page = doc.metadata.get("page")
        citation_id = f"[{index}]"
        context_blocks.append(f"{citation_id} Source: {source}, page: {page}\n{doc.page_content}")
        citations.append(
            {
                "id": citation_id,
                "file_name": source,
                "page": page,
                "snippet": doc.page_content[:320],
            }
        )

    prompt = (
        "你是电池领域文献问答助手。只允许基于给定文献片段回答。"
        "如果文献不足以支持结论，请明确说明。回答中必须用 [1]、[2] 这样的编号引用来源。\n\n"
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
