from dataclasses import dataclass

from app.common.domain.community.canvas_fields import (
    normalize_canvas_summary,
    normalize_canvas_title,
)


@dataclass(frozen=True, slots=True)
class CanvasTitle:
    value: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", normalize_canvas_title(self.value))


@dataclass(frozen=True, slots=True)
class CanvasSummary:
    value: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", normalize_canvas_summary(self.value))
