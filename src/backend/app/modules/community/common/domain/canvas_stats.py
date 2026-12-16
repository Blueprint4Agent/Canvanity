from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CanvasActivityCounts:
    likes: int
    comments: int
    views: int
    recent_likes: int
    recent_comments: int
