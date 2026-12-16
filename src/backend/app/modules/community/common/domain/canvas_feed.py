from dataclasses import dataclass

from app.modules.community.common.interface import CanvasFeedItem


@dataclass(frozen=True, slots=True)
class CanvasFeedRows:
    account_active: bool
    scope_readable: bool
    items: list[CanvasFeedItem]
