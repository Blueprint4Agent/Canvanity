from dataclasses import dataclass
from uuid import UUID

from app.common.community.board import (
    BoardAuditPageResponse,
    BoardAuditQuery,
    BoardCreateForm,
    BoardDeleteForm,
    BoardGradeCreateForm,
    BoardGradeDeleteForm,
    BoardGradeOrderForm,
    BoardGradePatchForm,
    BoardGradeResponse,
    BoardGradesResponse,
    BoardMemberInviteForm,
    BoardMemberListResponse,
    BoardMemberPatchForm,
    BoardMembersQuery,
    BoardMemberUpdateResponse,
    BoardOwnershipTransferForm,
    BoardOwnershipTransferResponse,
    BoardPageResponse,
    BoardSettingsPatchForm,
    BoardSubscriptionResponse,
    BoardSummary,
    BoardUpdateResponse,
    MembershipSummary,
)
from app.common.community.board_home import (
    BoardHomeResponse,
)
from app.common.community.board_layout import (
    BoardLayoutResponse,
    BoardLayoutSaveForm,
)
from app.common.usecase import BaseInput, BaseUseCase
from app.modules.community.board.interface import (
    BoardGradeModule,
    BoardLayoutModule,
    BoardMembershipModule,
    BoardModule,
    BoardSubscriptionModule,
)

from .result import Result


@dataclass(frozen=True, slots=True)
class GetBoardSubscriptionInput(BaseInput):
    user_id: int
    board_id: UUID


class GetBoardSubscription(
    BaseUseCase[GetBoardSubscriptionInput, Result[BoardSubscriptionResponse]]
):
    def __init__(self, module: BoardSubscriptionModule):
        self._module = module

    async def execute(self, data: GetBoardSubscriptionInput) -> Result[BoardSubscriptionResponse]:
        return Result(await self._module.get(data.user_id, data.board_id))


@dataclass(frozen=True, slots=True)
class SetBoardSubscriptionInput(BaseInput):
    user_id: int
    board_id: UUID
    subscribed: bool


class SetBoardSubscription(
    BaseUseCase[SetBoardSubscriptionInput, Result[BoardSubscriptionResponse]]
):
    def __init__(self, module: BoardSubscriptionModule):
        self._module = module

    async def execute(self, data: SetBoardSubscriptionInput) -> Result[BoardSubscriptionResponse]:
        return Result(
            await self._module.set(data.user_id, data.board_id, subscribed=data.subscribed)
        )


@dataclass(frozen=True, slots=True)
class ListBoardsInput(BaseInput):
    user_id: int | None
    limit: int
    cursor: str | None
    q: str
    interest_id: str | None
    mine: bool


class ListBoards(BaseUseCase[ListBoardsInput, Result[BoardPageResponse]]):
    def __init__(self, module: BoardModule):
        self._module = module

    async def execute(self, data: ListBoardsInput) -> Result[BoardPageResponse]:
        return Result(
            await self._module.list(
                data.user_id,
                limit=data.limit,
                cursor=data.cursor,
                q=data.q,
                interest_id=data.interest_id,
                mine=data.mine,
            )
        )


@dataclass(frozen=True, slots=True)
class CreateBoardInput(BaseInput):
    user_id: int
    form: BoardCreateForm


class CreateBoard(BaseUseCase[CreateBoardInput, Result[BoardSummary]]):
    def __init__(self, module: BoardModule):
        self._module = module

    async def execute(self, data: CreateBoardInput) -> Result[BoardSummary]:
        return Result(await self._module.create(data.user_id, data.form))


@dataclass(frozen=True, slots=True)
class GetBoardHomeInput(BaseInput):
    user_id: int | None
    board_id: UUID | None = None
    slug: str | None = None


class GetBoardHome(BaseUseCase[GetBoardHomeInput, Result[BoardHomeResponse]]):
    def __init__(self, module: BoardModule):
        self._module = module

    async def execute(self, data: GetBoardHomeInput) -> Result[BoardHomeResponse]:
        return Result(await self._module.home(data.user_id, board_id=data.board_id, slug=data.slug))


@dataclass(frozen=True, slots=True)
class UpdateBoardInput(BaseInput):
    user_id: int
    board_id: UUID
    form: BoardSettingsPatchForm


class UpdateBoard(BaseUseCase[UpdateBoardInput, Result[BoardUpdateResponse]]):
    def __init__(self, module: BoardModule):
        self._module = module

    async def execute(self, data: UpdateBoardInput) -> Result[BoardUpdateResponse]:
        return Result(await self._module.update(data.user_id, data.board_id, data.form))


@dataclass(frozen=True, slots=True)
class DeleteEmptyBoardInput(BaseInput):
    user_id: int
    board_id: UUID
    form: BoardDeleteForm


class DeleteEmptyBoard(BaseUseCase[DeleteEmptyBoardInput, Result[None]]):
    def __init__(self, module: BoardModule):
        self._module = module

    async def execute(self, data: DeleteEmptyBoardInput) -> Result[None]:
        return Result(await self._module.delete_board(data.user_id, data.board_id, data.form))


@dataclass(frozen=True, slots=True)
class TransferBoardOwnershipInput(BaseInput):
    user_id: int
    board_id: UUID
    form: BoardOwnershipTransferForm


class TransferBoardOwnership(
    BaseUseCase[TransferBoardOwnershipInput, Result[BoardOwnershipTransferResponse]]
):
    def __init__(self, module: BoardModule):
        self._module = module

    async def execute(
        self, data: TransferBoardOwnershipInput
    ) -> Result[BoardOwnershipTransferResponse]:
        return Result(await self._module.transfer_ownership(data.user_id, data.board_id, data.form))


@dataclass(frozen=True, slots=True)
class JoinBoardInput(BaseInput):
    user_id: int
    board_id: UUID


class JoinBoard(BaseUseCase[JoinBoardInput, Result[MembershipSummary]]):
    def __init__(self, module: BoardMembershipModule):
        self._module = module

    async def execute(self, data: JoinBoardInput) -> Result[MembershipSummary]:
        return Result(await self._module.join(data.user_id, data.board_id))


@dataclass(frozen=True, slots=True)
class LeaveBoardInput(BaseInput):
    user_id: int
    board_id: UUID


class LeaveBoard(BaseUseCase[LeaveBoardInput, Result[None]]):
    def __init__(self, module: BoardMembershipModule):
        self._module = module

    async def execute(self, data: LeaveBoardInput) -> Result[None]:
        return Result(await self._module.leave(data.user_id, data.board_id))


@dataclass(frozen=True, slots=True)
class GradesInput(BaseInput):
    user_id: int | None
    board_id: UUID


class Grades(BaseUseCase[GradesInput, Result[BoardGradesResponse]]):
    def __init__(self, module: BoardGradeModule):
        self._module = module

    async def execute(self, data: GradesInput) -> Result[BoardGradesResponse]:
        return Result(await self._module.list(data.user_id, data.board_id))


@dataclass(frozen=True, slots=True)
class CreateGradeInput(BaseInput):
    user_id: int
    board_id: UUID
    form: BoardGradeCreateForm


class CreateGrade(BaseUseCase[CreateGradeInput, Result[BoardGradeResponse]]):
    def __init__(self, module: BoardGradeModule):
        self._module = module

    async def execute(self, data: CreateGradeInput) -> Result[BoardGradeResponse]:
        return Result(await self._module.create(data.user_id, data.board_id, data.form))


@dataclass(frozen=True, slots=True)
class ReorderGradesInput(BaseInput):
    user_id: int
    board_id: UUID
    form: BoardGradeOrderForm


class ReorderGrades(BaseUseCase[ReorderGradesInput, Result[BoardGradesResponse]]):
    def __init__(self, module: BoardGradeModule):
        self._module = module

    async def execute(self, data: ReorderGradesInput) -> Result[BoardGradesResponse]:
        return Result(await self._module.reorder(data.user_id, data.board_id, data.form))


@dataclass(frozen=True, slots=True)
class ChangeGradeInput(BaseInput):
    user_id: int
    board_id: UUID
    grade_id: UUID
    form: BoardGradePatchForm


class ChangeGrade(BaseUseCase[ChangeGradeInput, Result[BoardGradeResponse]]):
    def __init__(self, module: BoardGradeModule):
        self._module = module

    async def execute(self, data: ChangeGradeInput) -> Result[BoardGradeResponse]:
        return Result(
            await self._module.change(data.user_id, data.board_id, data.grade_id, data.form)
        )


@dataclass(frozen=True, slots=True)
class DeleteGradeInput(BaseInput):
    user_id: int
    board_id: UUID
    grade_id: UUID
    form: BoardGradeDeleteForm


class DeleteGrade(BaseUseCase[DeleteGradeInput, Result[BoardGradesResponse]]):
    def __init__(self, module: BoardGradeModule):
        self._module = module

    async def execute(self, data: DeleteGradeInput) -> Result[BoardGradesResponse]:
        return Result(
            await self._module.delete(data.user_id, data.board_id, data.grade_id, data.form)
        )


@dataclass(frozen=True, slots=True)
class InviteMemberInput(BaseInput):
    user_id: int
    board_id: UUID
    form: BoardMemberInviteForm


class InviteMember(BaseUseCase[InviteMemberInput, Result[BoardMemberUpdateResponse]]):
    def __init__(self, module: BoardMembershipModule):
        self._module = module

    async def execute(self, data: InviteMemberInput) -> Result[BoardMemberUpdateResponse]:
        return Result(await self._module.invite(data.user_id, data.board_id, data.form))


@dataclass(frozen=True, slots=True)
class MembersInput(BaseInput):
    user_id: int
    board_id: UUID
    query: BoardMembersQuery


class Members(BaseUseCase[MembersInput, Result[BoardMemberListResponse]]):
    def __init__(self, module: BoardMembershipModule):
        self._module = module

    async def execute(self, data: MembersInput) -> Result[BoardMemberListResponse]:
        return Result(await self._module.members(data.user_id, data.board_id, data.query))


@dataclass(frozen=True, slots=True)
class UpdateMemberInput(BaseInput):
    user_id: int
    board_id: UUID
    target_user_id: int
    form: BoardMemberPatchForm


class UpdateMember(BaseUseCase[UpdateMemberInput, Result[BoardMemberUpdateResponse]]):
    def __init__(self, module: BoardMembershipModule):
        self._module = module

    async def execute(self, data: UpdateMemberInput) -> Result[BoardMemberUpdateResponse]:
        return Result(
            await self._module.change_member(
                data.user_id, data.board_id, data.target_user_id, data.form
            )
        )


@dataclass(frozen=True, slots=True)
class MemberAuditInput(BaseInput):
    user_id: int
    board_id: UUID
    query: BoardAuditQuery


class MemberAudit(BaseUseCase[MemberAuditInput, Result[BoardAuditPageResponse]]):
    def __init__(self, module: BoardMembershipModule):
        self._module = module

    async def execute(self, data: MemberAuditInput) -> Result[BoardAuditPageResponse]:
        return Result(await self._module.member_audit(data.user_id, data.board_id, data.query))


@dataclass(frozen=True, slots=True)
class GetLayoutInput(BaseInput):
    user_id: int
    board_id: UUID


class GetLayout(BaseUseCase[GetLayoutInput, Result[BoardLayoutResponse]]):
    def __init__(self, module: BoardLayoutModule):
        self._module = module

    async def execute(self, data: GetLayoutInput) -> Result[BoardLayoutResponse]:
        return Result(await self._module.get(data.user_id, data.board_id))


@dataclass(frozen=True, slots=True)
class SaveLayoutInput(BaseInput):
    user_id: int
    board_id: UUID
    form: BoardLayoutSaveForm


class SaveLayout(BaseUseCase[SaveLayoutInput, Result[BoardLayoutResponse]]):
    def __init__(self, module: BoardLayoutModule):
        self._module = module

    async def execute(self, data: SaveLayoutInput) -> Result[BoardLayoutResponse]:
        return Result(await self._module.save(data.user_id, data.board_id, data.form))
