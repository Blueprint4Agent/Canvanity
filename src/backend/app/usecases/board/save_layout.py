from dataclasses import dataclass
from uuid import UUID

from app.common.domain.community.board_layout_document import BoardLayoutDocument
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board_layout.interface import BoardLayoutModule, BoardLayoutResult
from app.modules.community.common.interface import BoardLayoutSaveCommand


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    expected_revision: int
    document: BoardLayoutDocument
    reason: str


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardLayoutResult


class SaveLayout(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardLayoutModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = BoardLayoutSaveCommand(
            expected_revision=data.expected_revision,
            document=data.document,
            reason=data.reason,
        )
        return Output(await self._module.save(data.user_id, data.board_id, command))
