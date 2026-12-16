"""Remove expired daily-view records without retaining account identifiers in logs."""

import asyncio

from app.common.logging import get_logger
from app.infrastructure.database.provider import dispose_db
from app.workers.app import celery_app

logger = get_logger(__name__)


async def _cleanup() -> int:
    from app.usecases.community_cleanup.prune_canvas_views import cleanup_canvas_views

    try:
        return await cleanup_canvas_views()
    finally:
        await dispose_db()


@celery_app.task(name="canvanity.canvas_stats.cleanup")
def cleanup_canvas_view_records() -> None:
    count = asyncio.run(_cleanup())
    logger.info("Canvas view retention batch completed (deleted=%s).", count)
