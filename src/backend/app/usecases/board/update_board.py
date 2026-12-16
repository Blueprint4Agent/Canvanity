from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.common.domain.community.board_policy import BoardJoinPolicy, BoardVisibility
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board.interface import BoardModule, BoardUpdateResult
from app.modules.community.common.interface import BoardSettingsPatchCommand


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    expected_revision: int
    reason: str
    name: str | None = None
    description: str | None = None
    rules: str | None = None
    interest_ids: list[str] | None = None
    visibility: BoardVisibility | None = None
    join_policy: BoardJoinPolicy | None = None
    status: Literal["active", "archived"] | None = None


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardUpdateResult


class UpdateBoard(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = BoardSettingsPatchCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
            name=data.name,
            description=data.description,
            rules=data.rules,
            interest_ids=data.interest_ids,
            visibility=data.visibility,
            join_policy=data.join_policy,
            status=data.status,
        )
        return Output(await self._module.update(data.user_id, data.board_id, command))
