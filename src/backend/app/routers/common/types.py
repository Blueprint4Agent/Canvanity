from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.common.domain.community import board_policy
from app.routers.common.requests import RequestModel


class UserRole(StrEnum):
    USER = "user"
    ADMIN = "admin"
    MANAGER = "manager"


ShortcutKey = Annotated[str, Field(min_length=1, max_length=32)]
ShortcutKeys = Annotated[list[ShortcutKey], Field(min_length=1, max_length=5)]


class KeyboardShortcuts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    toggleSidebar: ShortcutKeys
    openSettings: ShortcutKeys
    openProfile: ShortcutKeys | None = None


class ActionPolicy(RequestModel):
    model_config = ConfigDict(from_attributes=True)
    audience: Literal["public", "members"]
    min_grade_id: UUID | None = None
    staff_only: bool = Field(default=False, strict=True)
    staff_bypass: bool = Field(default=True, strict=True)

    @model_validator(mode="after")
    def valid_shape(self):
        if self.audience == "public":
            valid = self.min_grade_id is None and not self.staff_only
        else:
            valid = (self.min_grade_id is None) == self.staff_only
        if not valid:
            raise ValueError("Use public reading, a minimum member grade, or staff-only access.")
        return self

    def to_domain(self) -> board_policy.ActionPolicy:
        return board_policy.ActionPolicy(
            audience=self.audience,
            min_grade_id=self.min_grade_id,
            staff_only=self.staff_only,
            staff_bypass=self.staff_bypass,
        )


class BoardPolicyActions(RequestModel):
    model_config = ConfigDict(from_attributes=True)
    read_canvas: ActionPolicy
    create_canvas: ActionPolicy
    create_comment: ActionPolicy
    react: ActionPolicy

    @model_validator(mode="after")
    def public_read_only(self):
        for action in ("create_canvas", "create_comment", "react"):
            value = getattr(self, action)
            if value is not None and value.audience == "public":
                raise ValueError("Only read_canvas may allow public access.")
        return self

    def to_domain(self) -> board_policy.BoardPolicyActions:
        return board_policy.BoardPolicyActions(
            read_canvas=self.read_canvas.to_domain(),
            create_canvas=self.create_canvas.to_domain(),
            create_comment=self.create_comment.to_domain(),
            react=self.react.to_domain(),
        )


class ShelfPolicyActions(BoardPolicyActions):
    read_canvas: ActionPolicy | None
    create_canvas: ActionPolicy | None
    create_comment: ActionPolicy | None
    react: ActionPolicy | None

    def to_domain(self) -> board_policy.ShelfPolicyActions:
        return board_policy.ShelfPolicyActions(
            read_canvas=self.read_canvas.to_domain() if self.read_canvas is not None else None,
            create_canvas=self.create_canvas.to_domain()
            if self.create_canvas is not None
            else None,
            create_comment=self.create_comment.to_domain()
            if self.create_comment is not None
            else None,
            react=self.react.to_domain() if self.react is not None else None,
        )


class LayoutModel(RequestModel):
    model_config = ConfigDict(allow_inf_nan=False)
