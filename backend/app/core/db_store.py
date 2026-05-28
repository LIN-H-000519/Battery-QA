from __future__ import annotations

import json
from contextlib import contextmanager
from typing import Any, Iterator, Optional

from app.core.config import settings


def mysql_configured() -> bool:
    return bool(settings.mysql_host and settings.mysql_user and settings.mysql_database)


def mysql_status() -> dict[str, object]:
    if not mysql_configured():
        return {"configured": False, "available": False, "message": "MySQL is not configured."}

    try:
        with _connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return {"configured": True, "available": True, "message": "MySQL connection is available."}
    except Exception as exc:
        return {"configured": True, "available": False, "message": str(exc)}


def database_summary(limit: int = 5) -> dict[str, object]:
    status = mysql_status()
    if not status["available"]:
        return {
            "status": status,
            "counts": {},
            "recent_events": [],
            "recent_chats": [],
            "recent_predictions": [],
        }

    init_mysql_schema()
    with _connection() as conn:
        cursor = conn.cursor(dictionary=True)
        counts = {}
        for table in ["system_events", "chat_records", "prediction_records", "ingest_runs"]:
            cursor.execute(f"SELECT COUNT(*) AS count FROM {table}")
            counts[table] = int(cursor.fetchone()["count"])

        cursor.execute(
            """
            SELECT event_type, message, created_at
            FROM system_events
            ORDER BY created_at DESC
            LIMIT %s
            """,
            (limit,),
        )
        recent_events = cursor.fetchall()

        cursor.execute(
            """
            SELECT id, created_at, LEFT(question, 120) AS question, citation_count
            FROM chat_records
            ORDER BY id DESC
            LIMIT %s
            """,
            (limit,),
        )
        recent_chats = cursor.fetchall()

        cursor.execute(
            """
            SELECT id, created_at, file_name, method, observed_count, predicted_count
            FROM prediction_records
            ORDER BY id DESC
            LIMIT %s
            """,
            (limit,),
        )
        recent_predictions = cursor.fetchall()

    return {
        "status": status,
        "counts": counts,
        "recent_events": recent_events,
        "recent_chats": recent_chats,
        "recent_predictions": recent_predictions,
    }


@contextmanager
def _connection() -> Iterator[Any]:
    if not mysql_configured():
        raise RuntimeError("MySQL is not configured.")

    try:
        import mysql.connector
    except ImportError as exc:
        raise RuntimeError("mysql-connector-python is not installed.") from exc

    conn = mysql.connector.connect(
        host=settings.mysql_host,
        port=int(settings.mysql_port),
        user=settings.mysql_user,
        password=settings.mysql_password,
        database=settings.mysql_database,
        autocommit=True,
    )
    try:
        yield conn
    finally:
        conn.close()


def init_mysql_schema() -> None:
    if not mysql_configured():
        return

    statements = [
        """
        CREATE TABLE IF NOT EXISTS system_events (
            id VARCHAR(64) PRIMARY KEY,
            created_at VARCHAR(64) NOT NULL,
            event_type VARCHAR(80) NOT NULL,
            message TEXT NOT NULL,
            payload JSON NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS chat_records (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            question TEXT NOT NULL,
            answer MEDIUMTEXT NOT NULL,
            citation_count INT NOT NULL,
            payload JSON NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS prediction_records (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            file_name VARCHAR(255) NOT NULL,
            method VARCHAR(80) NOT NULL,
            observed_count INT NOT NULL,
            predicted_count INT NOT NULL,
            metrics JSON NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS ingest_runs (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            paper_count INT NOT NULL,
            ingested_chunks INT NOT NULL,
            vectorstore_dir TEXT NULL,
            payload JSON NULL
        )
        """,
    ]

    with _connection() as conn:
        cursor = conn.cursor()
        for statement in statements:
            cursor.execute(statement)


def persist_event(event: dict[str, Any]) -> None:
    if not mysql_configured():
        return

    try:
        init_mysql_schema()
        with _connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO system_events (id, created_at, event_type, message, payload)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    event["id"],
                    event["timestamp"],
                    event["type"],
                    event["message"],
                    json.dumps(event.get("payload", {}), ensure_ascii=False),
                ),
            )
    except Exception:
        return


def record_chat(question: str, answer: str, citations: list[dict[str, Any]]) -> None:
    _execute_optional(
        """
        INSERT INTO chat_records (question, answer, citation_count, payload)
        VALUES (%s, %s, %s, %s)
        """,
        (question, answer, len(citations), json.dumps({"citations": citations}, ensure_ascii=False)),
    )


def record_prediction(result: dict[str, Any]) -> None:
    _execute_optional(
        """
        INSERT INTO prediction_records (file_name, method, observed_count, predicted_count, metrics)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (
            result["file_name"],
            result["method"],
            len(result.get("observed_points", [])),
            len(result.get("predicted_points", [])),
            json.dumps(result.get("metrics", {}), ensure_ascii=False),
        ),
    )


def record_ingest(result: dict[str, Any]) -> None:
    _execute_optional(
        """
        INSERT INTO ingest_runs (paper_count, ingested_chunks, vectorstore_dir, payload)
        VALUES (%s, %s, %s, %s)
        """,
        (
            result.get("paper_count", 0),
            result.get("ingested_chunks", 0),
            result.get("vectorstore_dir", ""),
            json.dumps(result, ensure_ascii=False),
        ),
    )


def _execute_optional(statement: str, values: tuple[object, ...]) -> None:
    if not mysql_configured():
        return

    try:
        init_mysql_schema()
        with _connection() as conn:
            cursor = conn.cursor()
            cursor.execute(statement, values)
    except Exception:
        return
