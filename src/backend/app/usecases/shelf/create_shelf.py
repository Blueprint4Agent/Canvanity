from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.modules.community.common.interface import ShelfCreateCommand
from app.modules.community.shelf.interface import ShelfModule, ShelfResult


@dataclass(frozen=True, slots=True)
class Input(BaseInput):
    user_id: int
    board_id: UUID
    expected_revision: int
    reason: str
    name: str
    slug: str
    description: str = ""
    icon: str = "messages-square"
    purpose: Literal["general", "notice"] = "general"
    classification: Literal["manual"] = "manual"
    is_visible: bool = True


@dataclass(frozen=True, slots=True)
class Output(BaseOutput):
    value: ShelfResult


class CreateShelf(BaseUseCase[Input, Output]):
    def __init__(self, module: ShelfModule):
        self._module = module

    async def execute(self, data: Input) -> Output:
        command = ShelfCreateCommand(
            expected_revision=data.expected_revision,
            reason=data.reason,
            name=data.name,
            slug=data.slug,
            description=data.description,
            icon=data.icon,
            purpose=data.purpose,
            classification=data.classification,
            is_visible=data.is_visible,
        )
        return Output(await self._module.create(data.user_id, data.board_id, command))
