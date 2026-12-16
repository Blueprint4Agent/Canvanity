from dataclasses import dataclass

from app.common.domain.community.canvas_fields import normalize_comment_body


@dataclass(frozen=True, slots=True)
class CommentBody:
    value: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", normalize_comment_body(self.value))
