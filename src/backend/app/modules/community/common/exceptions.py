from enum import StrEnum
from typing import Generic, TypeVar

from app.common.community_errors import (
    AssetErrorCode,
    AuthErrorCode,
    BoardErrorCode,
    CanvasErrorCode,
    ShelfErrorCode,
    TagErrorCode,
)
from app.common.exceptions import DomainError

_Code = TypeVar("_Code", bound=StrEnum)


class _CommunityError(DomainError, Generic[_Code]):
    code: _Code

    def __init__(self, code: _Code, details: dict[str, int | str | list[str]] | None = None):
        self.code = code
        super().__init__(**(details or {}))


class BoardException(_CommunityError[BoardErrorCode]):
    pass


class ShelfException(_CommunityError[ShelfErrorCode]):
    pass


class CanvasException(_CommunityError[CanvasErrorCode]):
    pass


class AssetException(_CommunityError[AssetErrorCode]):
    pass


class TagException(_CommunityError[TagErrorCode]):
    pass


class AuthException(_CommunityError[AuthErrorCode]):
    pass
