from __future__ import annotations

import asyncio
import json
import threading
from collections import deque
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.db.base import utc_now
from app.db.models import RunLog
from app.utils.redaction import redact_text


class EventBroadcaster:
    """In-memory bounded ring buffer + pub/sub hub for WebSocket clients."""

    def __init__(self, maxlen: int = 1000) -> None:
        self._buffer: deque[dict[str, Any]] = deque(maxlen=maxlen)
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self._lock = threading.Lock()
        self._next_id = 1
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def publish(self, event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            event = {
                "event_id": self._next_id,
                "type": event_type,
                "timestamp": utc_now().isoformat(),
                "payload": payload,
            }
            self._next_id += 1
            self._buffer.append(event)
            subscribers = list(self._subscribers)
            loop = self._loop

        for queue in subscribers:
            if loop is not None and not loop.is_closed():
                loop.call_soon_threadsafe(self._enqueue_drop_oldest, queue, event)
            else:
                self._enqueue_drop_oldest(queue, event)
        return event

    @staticmethod
    def _enqueue_drop_oldest(
        queue: asyncio.Queue[dict[str, Any]], event: dict[str, Any]
    ) -> None:
        if queue.full():
            try:
                queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            pass

    def subscribe(self, after_id: int | None = None) -> tuple[list[dict[str, Any]], asyncio.Queue[dict[str, Any]]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=500)
        with self._lock:
            if after_id is None:
                replay = list(self._buffer)[-200:]
            else:
                replay = [e for e in self._buffer if e["event_id"] > after_id]
            self._subscribers.add(queue)
        return replay, queue

    def unsubscribe(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        with self._lock:
            self._subscribers.discard(queue)


broadcaster = EventBroadcaster()


class LogService:
    """Queries, prunes, exports, and persists redacted run logs."""

    @staticmethod
    def write_log(
        session: Session,
        *,
        message: str,
        level: str = "INFO",
        logger_name: str = "app",
        node_name: str | None = None,
        bot_run_id: int | None = None,
        application_id: int | None = None,
        extra_json: dict[str, Any] | None = None,
        timestamp: datetime | None = None,
    ) -> RunLog:
        entry = RunLog(
            bot_run_id=bot_run_id,
            application_id=application_id,
            timestamp=timestamp or utc_now(),
            level=level.upper(),
            logger_name=logger_name[:120],
            node_name=node_name[:80] if node_name else None,
            message=redact_text(message),
            extra_json=extra_json,
        )
        session.add(entry)
        session.commit()
        session.refresh(entry)
        return entry

    @staticmethod
    def list_logs(
        session: Session,
        *,
        run_id: int | None = None,
        level: str | None = None,
        node_name: str | None = None,
        q: str | None = None,
        before_id: int | None = None,
        limit: int = 200,
    ) -> list[RunLog]:
        stmt = select(RunLog)
        if run_id is not None:
            stmt = stmt.where(RunLog.bot_run_id == run_id)
        if level:
            stmt = stmt.where(RunLog.level == level.upper())
        if node_name:
            stmt = stmt.where(RunLog.node_name == node_name)
        if q and q.strip():
            like = f"%{q.strip()}%"
            stmt = stmt.where(
                or_(
                    RunLog.message.ilike(like),
                    RunLog.logger_name.ilike(like),
                    RunLog.node_name.ilike(like),
                )
            )
        if before_id is not None:
            stmt = stmt.where(RunLog.id < before_id)

        stmt = stmt.order_by(RunLog.id.desc()).limit(min(max(limit, 1), 1000))
        rows = list(session.scalars(stmt).all())
        rows.reverse()
        return rows

    @classmethod
    def export_jsonl(
        cls,
        session: Session,
        *,
        run_id: int | None = None,
        level: str | None = None,
    ) -> str:
        rows = cls.list_logs(session, run_id=run_id, level=level, limit=1000)
        lines = [
            json.dumps(
                {
                    "id": r.id,
                    "bot_run_id": r.bot_run_id,
                    "timestamp": r.timestamp.isoformat(),
                    "level": r.level,
                    "logger": r.logger_name,
                    "node": r.node_name,
                    "message": r.message,
                },
                ensure_ascii=False,
            )
            for r in rows
        ]
        return "\n".join(lines) + ("\n" if lines else "")

    @staticmethod
    def prune_logs(session: Session, *, retention_days: int = 30) -> int:
        cutoff = utc_now() - timedelta(days=max(retention_days, 1))
        result = session.execute(delete(RunLog).where(RunLog.timestamp < cutoff))
        session.commit()
        return int(result.rowcount or 0)
