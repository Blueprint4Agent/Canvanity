from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Response, status
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.json_schema import SkipJsonSchema

from app.common.community_errors import BoardErrorCode
from app.common.domain.community.board_fields import (
    MAX_BOARD_GRADES,
    MAX_GRADE_NAME_LENGTH,
    MAX_GRADE_RANK,
    normalize_name,
)
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.requests import AuditReason, BoardRevision, BoardTextForm, patch_schema
from app.routers.common.responses import GradeSummary
from app.usecases.board.change_grade import ChangeGrade, Input as ChangeGradeInput
from app.usecases.board.create_grade import CreateGrade, Input as CreateGradeInput
from app.usecases.board.delete_grade import DeleteGrade, Input as DeleteGradeInput
from app.usecases.board.grades import Grades, Input as GradesInput
from app.usecases.board.reorder_grades import Input as ReorderGradesInput, ReorderGrades

from .responses import READ_ERRORS

GradeName = Annotated[
    str,
    Field(min_length=1, max_length=MAX_GRADE_NAME_LENGTH),
    AfterValidator(lambda value: normalize_name(value, MAX_GRADE_NAME_LENGTH)),
]


def _grade_patch_schema(schema: dict) -> None:
    patch_schema(schema, ("name", "is_default"))


class BoardGradeChangeForm(BoardTextForm):
    expected_revision: BoardRevision
    reason: AuditReason


class BoardGradeCreateForm(BoardGradeChangeForm):
    name: GradeName
    rank: int = Field(ge=0, le=MAX_GRADE_RANK, strict=True)


class BoardGradePatchForm(BoardGradeChangeForm):
    model_config = ConfigDict(json_schema_extra=_grade_patch_schema)
    name: GradeName | SkipJsonSchema[None] = None
    is_default: Literal[True] | SkipJsonSchema[None] = None

    @model_validator(mode="after")
    def validate_changes(self):
        fields = self.model_fields_set & {"name", "is_default"}
        if not fields or any(getattr(self, field) is None for field in fields):
            raise ValueError("Provide a name or select this grade as the default.")
        return self


class BoardGradeOrderForm(BoardGradeChangeForm):
    grade_ids: list[UUID] = Field(min_length=1, max_length=MAX_BOARD_GRADES)

    @field_validator("grade_ids")
    @classmethod
    def unique_grades(cls, value: list[UUID]) -> list[UUID]:
        if len(set(value)) != len(value):
            raise ValueError("Grade IDs must be unique.")
        return value


class BoardGradeDeleteForm(BoardGradeChangeForm):
    replacement_grade_id: UUID


class BoardGradesResponse(BaseModel):
    items: list[GradeSummary]
    board_revision: int


class BoardGradeResponse(BaseModel):
    grade: GradeSummary
    board_revision: int


router = APIRouter()

GRADE_WRITE_CODES = (
    BoardErrorCode.NOT_FOUND,
    BoardErrorCode.FORBIDDEN,
    BoardErrorCode.CONFLICT,
    BoardErrorCode.UNAVAILABLE,
)


@router.get(
    "/{board_id}/grades",
    openapi_extra={"security": [{}]},
    response_model=BoardGradesResponse,
    responses=READ_ERRORS,
)
@inject
async def grades(
    board_id: UUID,
    response: Response,
    *,
    user: OptionalTokenUser,
    operation: Grades,
) -> BoardGradesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (await operation.execute(GradesInput(user.id if user else None, board_id))).value


@router.post(
    "/{board_id}/grades",
    status_code=status.HTTP_201_CREATED,
    response_model=BoardGradeResponse,
    responses=error_responses(
        *GRADE_WRITE_CODES,
        BoardErrorCode.GRADE_LIMIT_REACHED,
        BoardErrorCode.GRADE_NAME_TAKEN,
        BoardErrorCode.GRADE_RANK_TAKEN,
    ),
)
@inject
async def create_grade(
    board_id: UUID,
    form: BoardGradeCreateForm,
    response: Response,
    *,
    user: SessionUser,
    operation: CreateGrade,
) -> BoardGradeResponse:
    result = (
        await operation.execute(
            CreateGradeInput(
                user.id,
                board_id,
                expected_revision=form.expected_revision,
                reason=form.reason,
                name=form.name,
                rank=form.rank,
            )
        )
    ).value
    response.headers["Location"] = f"/api/v1/boards/{board_id}/grades/{result.grade.id}"
    response.headers["Cache-Control"] = "private, no-store"
    return result


@router.patch(
    "/{board_id}/grades/order",
    response_model=BoardGradesResponse,
    responses=error_responses(*GRADE_WRITE_CODES, BoardErrorCode.INVALID_GRADE_ORDER),
)
@inject
async def reorder_grades(
    board_id: UUID,
    form: BoardGradeOrderForm,
    response: Response,
    *,
    user: SessionUser,
    operation: ReorderGrades,
) -> BoardGradesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ReorderGradesInput(
                user.id,
                board_id,
                expected_revision=form.expected_revision,
                reason=form.reason,
                grade_ids=form.grade_ids,
            )
        )
    ).value


@router.patch(
    "/{board_id}/grades/{grade_id}",
    response_model=BoardGradeResponse,
    responses=error_responses(
        *GRADE_WRITE_CODES, BoardErrorCode.GRADE_NOT_FOUND, BoardErrorCode.GRADE_NAME_TAKEN
    ),
)
@inject
async def change_grade(
    board_id: UUID,
    grade_id: UUID,
    form: BoardGradePatchForm,
    response: Response,
    *,
    user: SessionUser,
    operation: ChangeGrade,
) -> BoardGradeResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            ChangeGradeInput(
                user.id,
                board_id,
                grade_id,
                expected_revision=form.expected_revision,
                reason=form.reason,
                name=form.name,
                is_default=form.is_default,
            )
        )
    ).value


@router.delete(
    "/{board_id}/grades/{grade_id}",
    response_model=BoardGradesResponse,
    responses=error_responses(
        *GRADE_WRITE_CODES,
        BoardErrorCode.GRADE_NOT_FOUND,
        BoardErrorCode.INVALID_GRADE,
        BoardErrorCode.LAST_GRADE,
    ),
)
@inject
async def delete_grade(
    board_id: UUID,
    grade_id: UUID,
    form: BoardGradeDeleteForm,
    response: Response,
    *,
    user: SessionUser,
    operation: DeleteGrade,
) -> BoardGradesResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return (
        await operation.execute(
            DeleteGradeInput(
                user.id,
                board_id,
                grade_id,
                expected_revision=form.expected_revision,
                reason=form.reason,
                replacement_grade_id=form.replacement_grade_id,
            )
        )
    ).value
