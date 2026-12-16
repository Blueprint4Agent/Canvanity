from dataclasses import dataclass
from enum import StrEnum
from typing import Literal
from uuid import UUID

BoardVisibility = Literal["public", "private"]
BoardJoinPolicy = Literal["open", "invite"]
BoardAction = Literal["read_canvas", "create_canvas", "create_comment", "react"]
BoardMemberRole = Literal["owner", "admin", "moderator", "member"]
BoardMemberStatus = Literal["active", "pending", "suspended", "banned"]


class BoardMediaSlot(StrEnum):
    AVATAR = "avatar"
    COVER = "cover"


@dataclass(frozen=True, slots=True, kw_only=True)
class GradeSummary:
    id: UUID
    name: str
    rank: int
    is_default: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class ActionPolicy:
    audience: Literal["public", "members"]
    min_grade_id: UUID | None = None
    staff_only: bool = False
    staff_bypass: bool = True


@dataclass(frozen=True, slots=True, kw_only=True)
class BoardPolicyActions:
    read_canvas: ActionPolicy
    create_canvas: ActionPolicy
    create_comment: ActionPolicy
    react: ActionPolicy


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfPolicyActions:
    read_canvas: ActionPolicy | None
    create_canvas: ActionPolicy | None
    create_comment: ActionPolicy | None
    react: ActionPolicy | None
