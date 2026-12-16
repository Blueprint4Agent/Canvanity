from dataclasses import dataclass, field

from app.common.domain.community.board_policy import BoardJoinPolicy, BoardVisibility
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.board.interface import BoardModule, BoardSummary
from app.modules.community.common.interface import BoardCreateCommand


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    name: str
    slug: str
    description: str = ""
    interest_ids: list[str] = field(default_factory=list)
    visibility: BoardVisibility = "public"
    join_policy: BoardJoinPolicy = "open"


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: BoardSummary


class CreateBoard(BaseUseCase[Input, Output]):
    def __init__(self, module: BoardModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = BoardCreateCommand(
            name=data.name,
            slug=data.slug,
            description=data.description,
            interest_ids=data.interest_ids,
            visibility=data.visibility,
            join_policy=data.join_policy,
        )
        return Output(await self._module.create(data.user_id, command))
