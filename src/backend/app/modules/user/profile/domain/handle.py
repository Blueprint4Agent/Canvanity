import re
from dataclasses import dataclass

from ..exceptions import InvalidHandle


@dataclass(frozen=True, slots=True)
class Handle:
    value: str

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-z0-9가-힣_]{2,24}", self.value):
            raise InvalidHandle("Use 2-24 Latin/Korean letters, digits or underscores.")

    @classmethod
    def optional(cls, value: str | None) -> "Handle | None":
        if value is None:
            return None
        if not isinstance(value, str):
            raise InvalidHandle("Expected a handle.")
        normalized = value.strip().removeprefix("@").lower()
        return cls(normalized) if normalized else None
