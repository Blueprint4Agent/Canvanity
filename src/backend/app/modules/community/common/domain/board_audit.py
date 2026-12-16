from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.common.domain.community.board_policy import (
    BoardJoinPolicy,
    BoardMediaSlot,
    BoardMemberRole,
    BoardMemberStatus,
    BoardVisibility,
    ShelfPolicyActions,
)
from app.modules.community.common.interface import GradeSummary


class BoardOwnershipMemberState(BaseModel):
    user_id: int
    role: BoardMemberRole
    status: BoardMemberStatus
    grade_id: UUID


class BoardOwnershipState(BaseModel):
    owner_id: int
    members: list[BoardOwnershipMemberState]


class BoardOwnershipAuditChange(BaseModel):
    before: BoardOwnershipState
    after: BoardOwnershipState


class ShelfState(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    slug: str
    description: str
    icon: str
    purpose: Literal["general", "notice"]
    classification: Literal["manual"]
    is_visible: bool
    is_default: bool
    sort_order: int


class ShelfAuditChange(BaseModel):
    before: list[ShelfState]
    after: list[ShelfState]
    policies_before: ShelfPolicyActions | None = None
    policies_after: ShelfPolicyActions | None = None


class PolicyAuditChange(BaseModel):
    shelf_id: UUID | None
    before: ShelfPolicyActions
    after: ShelfPolicyActions


class BoardSettingsState(BaseModel):
    name: str
    description: str
    rules: str
    interest_ids: list[str]
    visibility: BoardVisibility
    join_policy: BoardJoinPolicy
    status: Literal["active", "archived", "suspended"]


class BoardSettingsAuditChange(BaseModel):
    before: BoardSettingsState
    after: BoardSettingsState


class BoardGradeAuditChange(BaseModel):
    before: list[GradeSummary]
    after: list[GradeSummary]
    replacement_grade_id: UUID | None = None
    reassigned_members: int = 0
    reassigned_board_policies: int = 0
    reassigned_shelf_policies: int = 0


class BoardAuditState(BaseModel):
    role: BoardMemberRole | None = None
    status: BoardMemberStatus | None = None
    grade_id: UUID | None = None


class BoardMediaAuditChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slot: BoardMediaSlot
    before_asset_id: UUID | None
    after_asset_id: UUID | None
    before_revision: int
    after_revision: int


class BoardLayoutAuditChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    before_revision: int
    after_revision: int
    before_hash: str
    after_hash: str
    widget_count: int
