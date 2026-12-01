"""Small database-backed polling worker; PostgreSQL row locks coordinate app workers."""
from __future__ import annotations

import asyncio
import logging

from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.services.notifications import process_batch

LOGGER = logging.getLogger(__name__)


async def run_notification_worker(stop: asyncio.Event) -> None:
    settings = get_settings()
    if not settings.notification_worker_enabled or settings.efm_demo_mode:
        return
    while not stop.is_set():
        try:
            # One SMTP operation per iteration bounds graceful shutdown by the
            # configured connection timeout and keeps worker concurrency modest.
            await asyncio.to_thread(process_batch, SessionLocal, limit=1)
        except SQLAlchemyError as exc:
            # Includes a not-yet-applied outbox migration. Do not expose DSNs or SQL.
            LOGGER.warning("Notification worker could not access its queue (type=%s)", type(exc).__name__)
            try:
                await asyncio.wait_for(stop.wait(), timeout=30)
            except TimeoutError:
                pass
            continue
        except Exception as exc:
            LOGGER.error("Notification worker iteration failed (type=%s)", type(exc).__name__)
        try:
            await asyncio.wait_for(stop.wait(), timeout=settings.notification_poll_seconds)
        except TimeoutError:
            pass
