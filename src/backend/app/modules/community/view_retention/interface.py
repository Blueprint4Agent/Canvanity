from datetime import datetime
from typing import Protocol


class ViewRetentionModule(Protocol):
    async def prune(self, *, at: datetime | None, limit: int) -> int: ...
