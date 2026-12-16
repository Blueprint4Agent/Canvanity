from datetime import UTC, datetime

from app.common.domain.community.values import MAX_INT32

MAX_BOARD_REVISION = MAX_INT32


MAX_BOARD_MEDIA_ASSETS = 200


MAX_PENDING_BOARD_MEDIA = 8


def now() -> datetime:
    return datetime.now(UTC)


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
