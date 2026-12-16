from collections.abc import Sequence
from dataclasses import dataclass

from app.common.community_errors import BoardErrorCode
from app.common.domain.community.board_fields import normalize_interest_ids
from app.modules.community.common.exceptions import BoardException


@dataclass(frozen=True, slots=True, init=False)
class InterestSelection:
    value: tuple[str, ...]

    def __init__(self, value: Sequence[str]) -> None:
        try:
            normalized = tuple(normalize_interest_ids(value))
        except ValueError as error:
            raise BoardException(BoardErrorCode.INVALID_INTEREST) from error
        object.__setattr__(self, "value", normalized)
