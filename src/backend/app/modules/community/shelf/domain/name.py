from dataclasses import dataclass

from app.common.community_errors import BoardErrorCode
from app.common.domain.community.board_fields import MAX_BOARD_NAME_LENGTH, normalize_name
from app.modules.community.common.exceptions import BoardException


@dataclass(frozen=True, slots=True)
class ShelfName:
    value: str

    def __post_init__(self) -> None:
        try:
            normalized = normalize_name(self.value, MAX_BOARD_NAME_LENGTH)
        except ValueError as error:
            raise BoardException(BoardErrorCode.INVALID_SETTINGS) from error
        object.__setattr__(self, "value", normalized)
