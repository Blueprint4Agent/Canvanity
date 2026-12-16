from dataclasses import dataclass

from app.common.community_errors import BoardErrorCode
from app.common.domain.community.board_fields import normalize_slug
from app.modules.community.common.exceptions import BoardException


@dataclass(frozen=True, slots=True)
class ShelfSlug:
    value: str

    def __post_init__(self) -> None:
        try:
            normalized = normalize_slug(self.value, board=False)
        except ValueError as error:
            raise BoardException(BoardErrorCode.INVALID_SETTINGS) from error
        object.__setattr__(self, "value", normalized)
