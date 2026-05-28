from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Optional
from uuid import uuid4


_events: deque[dict[str, Any]] = deque(maxlen=100)
_lock = Lock()


def add_event(event_type: str, message: str, payload: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    event = {
        "id": str(uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "type": event_type,
        "message": message,
        "payload": payload or {},
    }
    with _lock:
        _events.appendleft(event)
    return event


def recent_events(limit: int = 20) -> list[dict[str, Any]]:
    with _lock:
        return list(_events)[:limit]
