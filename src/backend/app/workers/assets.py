"""Beat recovers due uploads, deletions and expired cleanup leases."""

import asyncio
from uuid import UUID

from app.common.logging import get_logger
from app.infrastructure.database.provider import dispose_db
from app.infrastructure.object_storage.provider import worker_storage
from app.workers.app import celery_app

logger = get_logger(__name__)


async def run_asset_cleanup(*, limit: int = 20, retry_id: UUID | None = None) -> dict:
    from app.usecases.community_cleanup.cleanup_assets import cleanup_assets as drain

    try:
        async with worker_storage():
            return await drain(limit=limit, retry_id=retry_id)
    finally:
        await dispose_db()


@celery_app.task(name="canvanity.assets.cleanup")
def cleanup_assets() -> None:
    result = asyncio.run(run_asset_cleanup())
    log = logger.warning if result["attention"] else logger.info
    log(
        "Asset cleanup batch completed (done=%s, failed=%s, attention=%s).",
        result["done"],
        result["failed"],
        len(result["attention"]),
    )
