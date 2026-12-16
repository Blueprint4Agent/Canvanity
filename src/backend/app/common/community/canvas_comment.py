from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

CommentStatus = Literal["visible", "hidden", "deleted"]
CommentText = Annotated[
    str,
    BeforeValidator(lambda value: value.strip() if isinstance(value, str) else value),
    Field(min_length=1, max_length=5000),
]


class CommentCreateForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: CommentText


class CommentRevisionForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=0, le=2**63 - 1, strict=True)


class CommentPatchForm(CommentRevisionForm):
    body: CommentText | None = None
    status: Literal["visible", "hidden"] | None = None
    reason: str | None = Field(default=None, min_length=1, max_length=500)

    @model_validator(mode="after")
    def one_operation(self):
        if self.model_fields_set == {"expected_revision", "body"} and self.body is not None:
            return self
        if (
            self.model_fields_set == {"expected_revision", "status", "reason"}
            and self.status
            and self.reason
            and self.reason.strip()
        ):
            self.reason = self.reason.strip()
            return self
        raise ValueError("Change body, or moderate status with a reason.")


class CommentQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["visible", "all"] = "visible"
    limit: int = Field(default=20, ge=1, le=100)
    cursor: str | None = Field(default=None, min_length=1, max_length=2048)


class CommentCapabilities(BaseModel):
    edit: bool
    delete: bool
    moderate: bool


class CommentResponse(BaseModel):
    id: UUID
    canvas_id: UUID
    author_id: int | None
    body: str | None
    status: CommentStatus
    revision: int
    created_at: datetime
    updated_at: datetime
    capabilities: CommentCapabilities


class CommentPage(BaseModel):
    items: list[CommentResponse]
    next_cursor: str | None = None
    can_create: bool
