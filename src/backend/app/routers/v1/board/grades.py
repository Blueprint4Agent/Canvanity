from uuid import UUID

from fastapi import APIRouter, Response, status

from app.common.community_errors import BoardErrorCode
from app.http.dependencies.authentication import OptionalTokenUser, SessionUser
from app.http.openapi import error_responses
from app.injection import inject
from app.routers.common.board import (
    BoardGradeCreateForm,
    BoardGradeDeleteForm,
    BoardGradeOrderForm,
    BoardGradePatchForm,
    BoardGradeResponse,
    BoardGradesResponse,
)
from app.usecases.board.change_grade import ChangeGrade, Input as ChangeGradeInput
from app.usecases.board.create_grade import CreateGrade, Input as CreateGradeInput
from app.usecases.board.delete_grade import DeleteGrade, Input as DeleteGradeInput
from app.usecases.board.grades import Grades, Input as GradesInput
from app.usecases.board.reorder_grades import Input as ReorderGradesInput, ReorderGrades

from .responses import READ_ERRORS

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
    result = (await operation.execute(CreateGradeInput(user.id, board_id, form.to_domain()))).value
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
    return (await operation.execute(ReorderGradesInput(user.id, board_id, form.to_domain()))).value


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
        await operation.execute(ChangeGradeInput(user.id, board_id, grade_id, form.to_domain()))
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
        await operation.execute(DeleteGradeInput(user.id, board_id, grade_id, form.to_domain()))
    ).value
