from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

MAX_ASSETS_PER_CANVAS = 200
PENDING_UPLOAD_SECONDS = 3600
UNUSED_ASSET_SECONDS = 86400
CLEANUP_LEASE_SECONDS = 600
CLEANUP_SETTLE_SECONDS = 60
MAX_CLEANUP_ATTEMPTS = 5
JOB_STATES = "'pending','processing','protected','blocked','dead','done'"


@dataclass(frozen=True, slots=True, kw_only=True)
class AssetResponse:
    id: UUID
    canvas_id: UUID
    content_type: Literal["image/webp"]
    byte_size: int
    width: int
    height: int
    frame_count: int
    state: Literal["ready"]
    expires_at: datetime | None
    created_at: datetime
    url: str


@dataclass(frozen=True)
class CleanupClaim:
    id: UUID
    asset_id: UUID
    token: UUID
    object_key: str
    fingerprint: str
