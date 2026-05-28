from __future__ import annotations

from pathlib import Path

from app.core.config import settings


def list_pdf_files() -> list[Path]:
    if not settings.papers_dir.exists():
        return []
    return sorted(
        path for path in settings.papers_dir.iterdir()
        if path.is_file() and path.suffix.lower() == ".pdf"
    )


def document_inventory() -> dict[str, object]:
    files = list_pdf_files()
    return {
        "papers_dir": str(settings.papers_dir),
        "paper_count": len(files),
        "papers": [
            {
                "file_name": path.name,
                "size_bytes": path.stat().st_size,
            }
            for path in files
        ],
    }
