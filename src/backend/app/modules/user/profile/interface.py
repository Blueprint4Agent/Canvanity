from datetime import datetime
from typing import Protocol, TypedDict


class ProfileChanges(TypedDict, total=False):
    handle: str | None
    interests: list[str]
    name: str
    bio: str | None
    location: str | None
    keyboard_shortcuts: dict[str, list[str]] | None


class ProfileInfo(TypedDict):
    handle: str | None
    email: str
    name: str
    id: int
    role: str
    created_at: datetime
    is_verified: bool
    profile_image_url: str | None
    keyboard_shortcuts: dict[str, list[str]] | None
    bio: str | None
    location: str | None


class ProfileModule(Protocol):
    async def find_profile(self, user_id: int) -> ProfileInfo | None: ...
    async def profile(self, user_id: int) -> ProfileInfo: ...
    async def update_profile(self, user_id: int, changes: ProfileChanges) -> ProfileInfo: ...
